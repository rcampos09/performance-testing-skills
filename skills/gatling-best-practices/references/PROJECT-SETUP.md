# Gatling Project Setup — Layouts, Build Files and Known Failures

Loaded on demand when creating a project by hand (instead of with `scripts/scaffold.sh`), or when a build or run fails before the first request is sent. Every layout and fix below was verified by running a generated project against a local HTTP server with Gatling 3.17.0, Java 21, Maven, Gradle 9.3 and Node 24.

## Table of Contents
- [Verified layouts](#verified-layouts)
- [Gradle (Java, Kotlin, Scala)](#gradle-java-kotlin-scala)
- [Maven with Kotlin](#maven-with-kotlin)
- [JavaScript and TypeScript](#javascript-and-typescript)
- [Failure lookup](#failure-lookup)

---

## Verified layouts

| Language and build tool | Simulation directory | Resources directory | Run command |
|---|---|---|---|
| Java, Kotlin, Scala + Maven | `src/test/<java\|kotlin\|scala>/<package path>/` | `src/test/resources/` | `mvn gatling:test -Dgatling.simulationClass=<package>.<Class>` |
| Java, Kotlin, Scala + Gradle | `src/gatling/<java\|kotlin\|scala>/<package path>/` | `src/gatling/resources/` | `gradle gatlingRun --simulation <package>.<Class>` |
| JavaScript, TypeScript + npm | `src/<Name>.gatling.js` or `.ts` (directly in `src/`) | `resources/` at the **project root** | `npm test` |

Feeder paths in the code are relative to the resources directory: `csv("data/users.csv")` reads `<resources>/data/users.csv`.

---

## Gradle (Java, Kotlin, Scala)

The plugin refuses to apply without a language plugin, and the language plugin must come **before** it. Pass system properties on the command line (`-DbaseUrl=... -Dusers=50`).

```groovy
plugins {
  id 'java'                       // Scala: id 'scala'
                                  // Kotlin: id 'org.jetbrains.kotlin.jvm' version '2.0.21'
  id 'io.gatling.gradle' version '3.17.0'
}

repositories {
  mavenCentral()                  // required, often forgotten
}

gatling {
  // add-opens: module restriction on Java 21+
  jvmArgs = ['-Xms512m', '-Xmx2g', '--add-opens=java.base/java.lang=ALL-UNNAMED']
}

dependencies {
  gatling 'io.gatling.highcharts:gatling-charts-highcharts:3.17.0'
}
```

Gradle 9 works with this plugin version; use the system `gradle` or a wrapper you generate yourself (`gradle wrapper`).

---

## Maven with Kotlin

`kotlin-maven-plugin` needs two things that are easy to miss:

```xml
<plugin>
  <groupId>org.jetbrains.kotlin</groupId>
  <artifactId>kotlin-maven-plugin</artifactId>
  <version>2.0.0</version>
  <executions>
    <execution>
      <id>test-compile</id>
      <goals><goal>test-compile</goal></goals>
      <configuration>
        <!-- Maven does not add src/test/kotlin as a test source root by itself -->
        <sourceDirs>
          <sourceDir>${project.basedir}/src/test/kotlin</sourceDir>
        </sourceDirs>
      </configuration>
    </execution>
  </executions>
</plugin>
```

and the standard library as a dependency:

```xml
<dependency>
  <groupId>org.jetbrains.kotlin</groupId>
  <artifactId>kotlin-stdlib</artifactId>
  <version>2.0.0</version>
  <scope>test</scope>
</dependency>
```

---

## JavaScript and TypeScript

- `package.json` needs `"type": "module"`, dev dependencies `@gatling.io/cli`, `@gatling.io/core`, `@gatling.io/http` (all at the same version), and a script such as `"test": "gatling run --simulation <Name>"`.
- The simulation file must be named `*.gatling.js` / `*.gatling.ts` and sit directly in `src/`. The CLI requires that suffix.
- TypeScript only: `tsconfig.json` is required by `esbuild-plugin-tsc`; without it the bundle step fails with `failed to open 'undefined'`.
- Simulations run on GraalVM JavaScript, not Node.js. **`process.env` does not exist there.** Read environment variables with `getEnvironmentVariable("NAME", "default")` and command-line parameters with `getParameter("key", "default")`, both imported from `@gatling.io/core`. Environment values are strings: wrap numbers in `parseInt(...)`.
- Run with environment variables: `BASE_URL=https://staging.example.com USERS=50 npm test`.

---

## Failure lookup

| Message or symptom | Cause | Fix |
|---|---|---|
| `You must configure the plugin for your language of choice: java, scala or kotlin` | Gradle: no language plugin before `io.gatling.gradle` | Add `id 'java'`, `id 'scala'` or the Kotlin JVM plugin first |
| Gradle finds no simulations | Sources under `src/test/` | Move them to `src/gatling/<lang>/` and resources to `src/gatling/resources/` |
| `Task 'gatlingRun-<class>' not found` | That task naming does not exist | `gradle gatlingRun --simulation <package>.<Class>` |
| `ClassNotFoundException: <package>.<Class>` with Kotlin + Maven | Kotlin sources not compiled | Add the `sourceDirs` configuration shown above |
| `Unresolved reference 'toInt'` with Kotlin + Maven | `kotlin-stdlib` missing | Add the dependency shown above |
| Kotlin: `The expression cannot be a selector` after `status().` | `is` is a Kotlin keyword | Write ``status().`is`(200)`` with backticks |
| Kotlin: `Argument type mismatch: actual type is 'Int', but 'Double'` | `percentile(95)` | `percentile(95.0)` |
| `ReferenceError: process is not defined` | `process.env` in a JS/TS simulation | Use `getEnvironmentVariable` / `getParameter` |
| `Could not locate feeder file: Resource data/users.csv not found` (JS/TS) | `resources/` placed inside `src/` | Put it at the project root: `resources/data/users.csv` |
| `failed to open 'undefined'` at bundle time | TypeScript project without `tsconfig.json` | Add `tsconfig.json` |
