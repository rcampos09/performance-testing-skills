# Locust — Non-HTTP Protocols

Locust supports HTTP/HTTPS natively via `HttpUser`. For other protocols, you must
wrap the client library, capture metrics manually, and fire `environment.events.request`.

## Table of Contents
- [WebSocket](#websocket)
- [gRPC](#grpc)
- [Custom metrics via events.request.fire()](#custom-metrics-via-eventsrequestfire)
- [Protocol library compatibility](#protocol-library-compatibility)

---

## WebSocket

Use the `websocket-client` library (gevent-compatible):

```bash
pip install websocket-client locust
```

```python
import time

import websocket
from locust import User, between, task


class WebSocketClient:
    """Thin wrapper that reports every send/receive round trip to Locust."""

    def __init__(self, host, environment):
        self.env = environment
        self.ws = websocket.create_connection(host, timeout=10)

    def send(self, name, payload):
        start = time.perf_counter()          # monotonic: immune to system clock changes
        result = None                        # defined before the try, so a failed call can still return
        exception = None
        try:
            self.ws.send(payload)
            result = self.ws.recv()
        except Exception as e:
            exception = e
        self.env.events.request.fire(
            request_type="WS",
            name=name,
            response_time=(time.perf_counter() - start) * 1000,
            response_length=len(result) if result else 0,
            exception=exception,
        )
        return result

    def close(self):
        self.ws.close()


class WsUser(User):
    abstract = True  # prevents Locust from spawning this class directly

    def on_start(self):
        self.client = WebSocketClient(self.host, self.environment)

    def on_stop(self):
        self.client.close()


class ChatUser(WsUser):
    host = "wss://chat.example.com/ws"
    wait_time = between(1, 3)

    @task
    def send_message(self):
        self.client.send("send_message", '{"text": "hello"}')

    @task
    def ping(self):
        self.client.send("ping", '{"type": "ping"}')
```

**Key rules for WebSocket:**
- Always close the connection in `on_stop()` — leaked connections exhaust server resources.
- Use `abstract = True` on the base user class to prevent accidental direct spawning.
- Record the round trip with `time.perf_counter()` before the send and after the receive.
- Initialize the result variable before the `try`. Otherwise a failed call raises `UnboundLocalError` on `return result` and adds a second, misleading error on top of the failure you already reported.
- Report each operation once with `events.request.fire()`; the `exception` argument is what turns it into a failure in the stats.

---

## gRPC

Use `grpcio` with its built-in gevent support (`grpc.experimental.gevent`, there is no separate `grpc-gevent` package) and the `grpc-interceptor` package:

```bash
pip install grpcio grpc-interceptor locust
pip install grpcio-tools   # only to generate the *_pb2 files from your .proto
```

```python
import time

import grpc
import grpc.experimental.gevent as grpc_gevent

grpc_gevent.init_gevent()  # makes gRPC cooperate with gevent; call it before creating any channel

from grpc_interceptor import ClientInterceptor
from locust import User, between, task

import your_service_pb2 as pb2
import your_service_pb2_grpc as pb2_grpc


class LocustGrpcInterceptor(ClientInterceptor):
    """Reports every unary gRPC call to Locust, including failures."""

    def __init__(self, environment):
        self.env = environment

    def intercept(self, method, request_or_iterator, call_details):
        start = time.perf_counter()
        call = method(request_or_iterator, call_details)   # a future: the RPC may still be running
        exception = call.exception()                        # waits for the RPC; None on success
        response_length = 0 if exception else call.result().ByteSize()
        self.env.events.request.fire(
            request_type="gRPC",
            name=call_details.method,
            response_time=(time.perf_counter() - start) * 1000,
            response_length=response_length,
            exception=exception,
        )
        return call


class GrpcUser(User):
    abstract = True

    def on_start(self):
        channel = grpc.intercept_channel(
            grpc.insecure_channel(self.host),
            LocustGrpcInterceptor(self.environment),
        )
        self.stub = pb2_grpc.YourServiceStub(channel)


class ApiGrpcUser(GrpcUser):
    host = "localhost:50051"
    wait_time = between(1, 2)

    @task
    def get_user(self):
        try:
            self.stub.GetUser(pb2.GetUserRequest(id=1))
        except grpc.RpcError:
            pass  # already reported by the interceptor; do not also raise inside the task
```

**Key rules for gRPC:**
- Call `grpc.experimental.gevent.init_gevent()` before creating any channel.
- Use an interceptor to capture metrics instead of instrumenting each stub call.
- **Wait for the call inside the interceptor** (`call.exception()`). `method(...)` returns a future and an RPC error only surfaces when the result is requested. A `try/except` around `method(...)` alone records every failed call as a success, and the error then escapes in the task instead.
- Catch `grpc.RpcError` in the task: the interceptor already reported it, so re-raising would log a second error.
- This interceptor covers unary calls. Streaming calls need their own handling.

---

## Custom metrics via `events.request.fire()`

Use this to report any custom operation (DB query, queue publish, cache hit) to Locust stats:

```python
import time
from locust import events

def timed_operation(env, name, fn):
    """Utility to wrap any callable and report to Locust."""
    start = time.perf_counter()
    exception = None
    result = None
    try:
        result = fn()
    except Exception as e:
        exception = e
        raise
    finally:
        env.events.request.fire(
            request_type="CUSTOM",
            name=name,
            response_time=(time.perf_counter() - start) * 1000,
            response_length=0,
            exception=exception,
        )
    return result
```

**`request.fire()` parameters:**

| Parameter | Type | Description |
|---|---|---|
| `request_type` | str | Label shown in stats table (e.g. `"HTTP"`, `"WS"`, `"gRPC"`) |
| `name` | str | Operation name — group dynamic names with `[id]` convention |
| `response_time` | float or int | Milliseconds |
| `response_length` | int | Bytes (use 0 if unknown) |
| `exception` | Exception or None | `None` = success; any exception = failure |

---

## Protocol library compatibility

| Library | gevent-compatible | Notes |
|---|---|---|
| `requests` | ✅ Yes | Used by `HttpUser` natively |
| `websocket-client` | ✅ Yes | Recommended for WebSocket |
| `grpcio` | ✅ With patch | Call `grpc.experimental.gevent.init_gevent()` before creating channels |
| `aiohttp` | ❌ No | asyncio-based — not compatible with gevent |
| `httpx` (async) | ❌ No | Use sync mode only |
| `boto3` | ✅ Yes | Works for AWS SDK load testing |
