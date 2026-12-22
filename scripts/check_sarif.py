#!/usr/bin/env python3
"""
Fail if any SkillSpector SARIF report contains HIGH or CRITICAL findings.

SkillSpector exits non-zero only for CRITICAL findings; SARIF level "error"
covers HIGH and above. Rules listed in --ignore-rule are printed as notices
but do not fail the check.

Usage: python scripts/check_sarif.py <sarif-dir> [--ignore-rule RULE_ID ...]
"""

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("sarif_dir", type=Path)
    parser.add_argument("--ignore-rule", action="append", default=[], metavar="RULE_ID")
    args = parser.parse_args()

    files = sorted(args.sarif_dir.glob("*.sarif"))
    if not files:
        print(f"No .sarif files found in {args.sarif_dir} - did the scan step run?")
        return 1

    failures = 0
    for path in files:
        for run in json.loads(path.read_text(encoding="utf-8")).get("runs", []):
            for result in run.get("results", []):
                if result.get("level") != "error":
                    continue
                rule = result.get("ruleId", "?")
                loc = (result.get("locations") or [{}])[0].get("physicalLocation", {})
                where = f"{loc.get('artifactLocation', {}).get('uri', '?')}:{loc.get('region', {}).get('startLine', '?')}"
                text = result.get("message", {}).get("text", "")
                if rule in args.ignore_rule:
                    print(f"NOTICE  {path.stem} {rule} {where} - {text} (ignored)")
                else:
                    failures += 1
                    print(f"ERROR   {path.stem} {rule} {where} - {text}")

    print(f"\n{failures} blocking finding(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
