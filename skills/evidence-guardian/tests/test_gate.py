#!/usr/bin/env python3
"""Run the shipped fixtures through the command-line entry point, with no network."""

from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
GATE = [sys.executable, "-B", str(ROOT / "scripts" / "gate.py")]


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8-sig"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_case(case, baseline, directory):
    data = deepcopy(baseline)
    for edit in case["changes"]:
        parent = data
        for segment in edit["path"][:-1]:
            parent = parent[segment]
        parent[edit["path"][-1]] = edit["value"]
    if case.get("simulate_live"):
        data["ledger"]["mode"] = "live"
        for source in data["ledger"]["sources"]:
            # Local synthetic addresses exercise the live contract only. No web requests are made.
            source["url"] = source["url"].replace("gov.evidence.invalid", "synthetic.evidence.local")

    if case.get("live") or case.get("replay"):
        day = date.today()
        if case.get("stale"):
            day -= timedelta(days=1)
        stamp = day.isoformat()
        data["plan"]["as_of"] = stamp
        data["ledger"]["checked_on"] = stamp
        for source in data["ledger"]["sources"]:
            source["opened_on"] = stamp
        for search in data["ledger"]["searches"]:
            search["searched_on"] = stamp
    paths = {name: directory / f"{name}.json" for name in data}
    write(paths["packet"], data["packet"])
    if not case.get("freeze_review") and "SCHEMA" not in case["errors"]:
        digests = subprocess.run(
            [*GATE, "claim-digests", str(paths["packet"])],
            capture_output=True, check=True, text=True, encoding="utf-8",
        )
        by_id = {row["item_id"]: row["claim_sha256"] for row in json.loads(digests.stdout)}
        for review in data["ledger"]["reviews"]:
            review["claim_sha256"] = by_id[review["item_id"]]
    write(paths["plan"], data["plan"])
    if not case.get("freeze_plan"):
        data["ledger"]["plan_sha256"] = sha256(paths["plan"].read_bytes()).hexdigest()
    write(paths["ledger"], data["ledger"])
    command = [*GATE, "check"]
    for name, path in paths.items():
        command.extend([f"--{name}", str(path)])
    if case.get("live"):
        command.append("--live")
    if case.get("replay"):
        command.append("--replay")
    if case.get("pins"):
        for name in ("plan", "ledger"):
            command.extend([f"--{name}-sha256", sha256(paths[name].read_bytes()).hexdigest()])
        command.extend(["--checked-on", data["ledger"]["checked_on"]])
    if case.get("tamper"):
        with paths["ledger"].open("a", encoding="utf-8") as file:
            file.write("\n")
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    try:
        body = json.loads(result.stdout)
    except ValueError as exc:
        raise ValueError(f"Gate exit={result.returncode}; stderr={result.stderr[-2000:]}") from exc
    actual = {error["code"] for error in body["errors"]}
    expected = set(case["errors"])
    expect_release = bool(case.get("live") and not expected)
    expected_exit = 2 if "SCHEMA" in expected else int(bool(expected))
    passed = (
        actual == expected
        and result.returncode == expected_exit
        and body["gate_pass"] is (not expected)
        and body["release_ready"] is expect_release
        and ("findings" in body) is expect_release
    )
    if expect_release:
        findings = body.get("findings", [])
        passed = (passed and len(findings) == 1 and findings[0]["use"] == "as_basis"
                  and all("url" in entry and "publisher" in entry for entry in findings[0]["evidence"]))
    return passed, actual, result.returncode


def main():
    cases = load("cases")
    baseline = {name: load(name) for name in ("plan", "packet", "ledger")}
    passed = 0
    with tempfile.TemporaryDirectory(prefix="evidence-guardian-") as workspace:
        for case in cases:
            try:
                ok, actual, exit_code = run_case(case, baseline, Path(workspace))
            except (ValueError, subprocess.SubprocessError) as error:
                print(f"FAIL {case['name']}: {error}")
                continue
            if ok:
                print(f"PASS {case['name']}")
                passed += 1
            else:
                print(f"FAIL {case['name']}: expected={case['errors']}, got={sorted(actual)}, exit={exit_code}")
    print(f"{passed}/{len(cases)} passed ({passed / len(cases):.1%})")
    return int(passed != len(cases))


if __name__ == "__main__":
    sys.exit(main())

