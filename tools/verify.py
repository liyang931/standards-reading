#!/usr/bin/env python3
"""Convenience CLI for the v0.2 preview. Demos are never live certifications."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = (
    "tests/test_core_sync.py",
    "skills/information-verification/tests/run_regressions.py",
    "skills/evidence-guardian/tests/test_gate.py",
    "tests/test_claims_gate.py",
    "tests/test_songjiang_public.py",
    "tests/test_strict_bundle.py",
    "tests/test_install.py",
)


def invoke(path, *args):
    return subprocess.run([sys.executable, "-B", str(ROOT / path), *args], cwd=ROOT).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("self-test", help="Run the entire offline regression suite")
    commands.add_parser("songjiang-demo", help="Run the public Songjiang policy regression (not live)")
    plan = commands.add_parser("plan", help="Print the frozen information-verification search plan")
    plan.add_argument("case", type=Path)
    args = parser.parse_args()
    if args.command == "self-test":
        failed = []
        for path in TESTS:
            print(f"=== {path} ===", flush=True)
            if invoke(path):
                failed.append(path)
        print(f"Suite files passed: {len(TESTS)-len(failed)}/{len(TESTS)}; offline only")
        return int(bool(failed))
    if args.command == "songjiang-demo":
        print("OFFLINE REGRESSION ONLY: release_ready=false; not a current policy certification.", flush=True)
        return invoke("tests/test_songjiang_public.py")
    return invoke("skills/information-verification/scripts/audit.py", "plan", str(args.case.resolve()))


if __name__ == "__main__":
    sys.exit(main())
