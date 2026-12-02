#!/usr/bin/env python3
"""Exercise the real gate with frozen synthetic scenarios and report errors."""

from argparse import Namespace
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit import check

FIXTURES = ROOT / "tests" / "fixtures"


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def write(path, data):
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def exercise(scenario, baseline, workspace):
    data = deepcopy(baseline)
    paths = {name: workspace / f"{name}.json" for name in data}
    write(paths["case"], data["case"])
    old_pin = digest(paths["case"])
    for edit in scenario["patch"]:
        item = data
        for key in edit["path"][:-1]:
            item = item[key]
        item[edit["path"][-1]] = edit["value"]
    write(paths["case"], data["case"])
    ledger = data["ledger"]
    ledger["case_sha256"] = old_pin if scenario.get("tamperCase") else digest(paths["case"])
    mode = scenario.get("live")
    if mode:
        ledger["mode"] = "live"
        for source in ledger["sources"]:
            source["url"] = source["url"].replace(".invalid", ".local")
    write(paths["ledger"], ledger)
    pinned = mode in {"pinned", "tampered"}
    args = Namespace(
        **paths, live=bool(mode), replay=False, case_sha256=digest(paths["case"]) if pinned else None,
        ledger_sha256=digest(paths["ledger"]) if pinned else None, checked_on=ledger["checked_on"],
    )
    if mode == "tampered":
        with paths["ledger"].open("ab") as stream:
            stream.write(b"\n")
    result, code = check(args, today=date.fromisoformat(scenario.get("today", ledger["checked_on"])))
    by_id = {row["id"]: row for row in result["claims"]}
    states = {key: value["status"] for key, value in by_id.items()}
    codes = {row["code"] for row in result["issues"]}
    blocked = not result["gate_pass"]
    release_expected = scenario.get("releaseReady", False)
    ok = (
        code == int(scenario["block"])
        and states == scenario["states"]
        and set(scenario["codes"]) <= codes
        and result["release_ready"] is release_expected
        and ("publishable" in result) is release_expected
    )
    if "amount" in scenario:
        ok = ok and by_id["math"]["calculation"]["amount"] == scenario["amount"]
    if "blockedBy" in scenario:
        ok = ok and by_id["math"]["blocked_by"] == scenario["blockedBy"]
    return ok, blocked, states, codes


def main():
    cases = load("scenarios")
    baseline = {name: load(name) for name in ("case", "ledger")}
    correct = tp = fp = tn = fn = 0
    with tempfile.TemporaryDirectory(prefix="iv-tests-") as directory:
        for scenario in cases:
            ok, blocked, states, codes = exercise(scenario, baseline, Path(directory))
            want_block = scenario["block"]
            tp += int(blocked and want_block)
            fp += int(blocked and not want_block)
            tn += int(not blocked and not want_block)
            fn += int(not blocked and want_block)
            correct += int(ok)
            print(f"{'PASS' if ok else 'FAIL'} {scenario['name']}")
            if not ok:
                print(f"  states={states} codes={sorted(codes)} expected={scenario['states'], scenario['codes']}")
    print(f"Exact scenario checks {correct}/{len(cases)}")
    print(f"Gate accuracy {tp + tn}/{len(cases)}; TP={tp} TN={tn} FP={fp} FN={fn}")
    return int(correct != len(cases))


if __name__ == "__main__":
    sys.exit(main())

