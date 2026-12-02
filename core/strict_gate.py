#!/usr/bin/env python3
"""Host-side gate: bind independently retained artifacts before invoking a skill.

The expected bundle digest must come from a trusted host, not the answer author.
Integrity checks do NOT authenticate publishers, prove real retrieval, or prove
that the independent discovery list is exhaustive. No network access here.
"""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from verification_core import read_json, source_url_ok, current_day_matches

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {
    "information-verification": ("audit.py", ("case", "ledger")),
    "evidence-guardian": ("gate.py", ("plan", "packet", "ledger")),
}


class BundleError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise BundleError(code)


def digest(raw):
    return sha256(raw).hexdigest()


def load_artifact(root, spec):
    require(isinstance(spec, dict) and set(spec) == {"name", "sha256"}, "BAD_DESCRIPTOR")
    name = spec["name"]
    require(isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z0-9_.-]+", name))
            and name not in {".", ".."}, "UNSAFE_ARTIFACT_PATH")
    path = root / name
    require(path.is_file() and not path.is_symlink(), "ARTIFACT_MISSING_OR_SYMLINK")
    raw = path.read_bytes()
    require(digest(raw) == spec["sha256"], "ARTIFACT_HASH_MISMATCH")
    return raw


def unique(rows, key):
    result = {}
    for row in rows:
        k = row[key]
        require(isinstance(k, str) and k and k not in result, "DUPLICATE_OR_EMPTY_ID")
        result[k] = row
    return result


def check_bundle(skill, root, raw_manifest, expected, *, production=True, today=None):
    require(skill in SKILLS, "UNKNOWN_SKILL")
    require(digest(raw_manifest) == expected, "UNTRUSTED_BUNDLE_PIN")
    manifest = read_json(raw_manifest)
    require(manifest["version"] == "0.2" and manifest["skill"] == skill, "BUNDLE_VERSION_OR_SKILL")
    require(manifest["mode"] == ("live" if production else "fixture"), "BUNDLE_MODE")
    day = manifest["checked_on"]
    require(current_day_matches(day, today), "STALE_BUNDLE")
    _, names = SKILLS[skill]
    require(set(manifest["files"]) == set(names), "BUNDLE_FILES")
    raw = {name: load_artifact(root, manifest["files"][name]) for name in names}
    docs = {name: read_json(content) for name, content in raw.items()}
    ledger = docs["ledger"]
    require(ledger["mode"] == manifest["mode"] and ledger["checked_on"] == day, "LEDGER_MODE_OR_DATE")
    iv = skill == "information-verification"
    plan = docs["case" if iv else "plan"]
    writer = docs["case" if iv else "packet"]["author"]
    reviewer = ledger["reviewer"]
    require(isinstance(writer,str) and isinstance(reviewer,str)
            and reviewer.casefold() != writer.casefold(), "REVIEWER_NOT_INDEPENDENT")
    sources = unique(ledger["sources"], "id")
    require(set(manifest["sources"]) == set(sources), "SOURCE_SNAPSHOT_COVERAGE")
    for key, source in sources.items():
        snap = read_json(load_artifact(root, manifest["sources"][key]))
        require(source_url_ok(source["url"], production), "SOURCE_URL")
        require(source["opened_on"] == day and all(snap[field] == source[field]
                for field in ("url", "publisher", "opened_on")), "SOURCE_METADATA_MISMATCH")
        require(isinstance(snap["body"], str) and bool(source["text"].strip())
                and source["text"] in snap["body"], "SOURCE_TEXT_NOT_IN_SNAPSHOT")
    searches = unique(ledger["searches"], "trace" if iv else "tool_ref")
    require(set(manifest["searches"]) == set(searches), "SEARCH_TRACE_COVERAGE")
    for key, search in searches.items():
        trace = read_json(load_artifact(root, manifest["searches"][key]))
        normalized = {
            "query": search["query"],
            "channel": search["channel"],
            "route": search["channel"] if iv else search["route"],
            "checked_on": search["on" if iv else "searched_on"],
            "source_ids": search["sources" if iv else "source_ids"],
            "candidate_ids": search["candidates" if iv else "candidate_ids"],
            "state": search["outcome" if iv else "state"],
        }
        require(all(trace[k] == v for k, v in normalized.items()), "SEARCH_TRACE_MISMATCH")
        require(normalized["checked_on"] == day, "STALE_TRACE")
        require(set(normalized["candidate_ids"]) <= set(normalized["source_ids"]) <= set(sources),
                "SEARCH_SOURCE_NOT_CAPTURED")
    discovery = read_json(load_artifact(root, manifest["discovery"]))
    require(discovery["checked_on"] == day, "STALE_DISCOVERY")
    discoverer = discovery["discoverer"]
    require(isinstance(discoverer, str) and discoverer.strip() and
            discoverer.casefold() not in {writer.casefold(), reviewer.casefold()},
            "DISCOVERY_NOT_INDEPENDENT")
    planned = unique(plan["claims" if iv else "items"], "id")
    discovered = unique(discovery["items"], "id")
    require(bool(discovered), "EMPTY_DISCOVERY")
    for key, item in discovered.items():
        require(key in planned, "DISCOVERED_ITEM_OMITTED:" + key)
        require(all(item[field] == planned[key][field] for field in ("target","scope")),
                "DISCOVERED_SCOPE_MISMATCH:" + key)
    evidence = {}
    for row in (ledger["reviews"] if iv else docs["packet"]["claims"]):
        evidence[row["claim_id" if iv else "item_id"]] = {x["source_id"] for x in row["evidence"]}
    for candidate in discovery["candidates"]:
        key, sid = candidate["item_id"], candidate["source_id"]
        require(key in discovered and sid in sources, "DISCOVERY_CANDIDATE_UNBOUND")
        require(sid in evidence.get(key, set()), "DISCOVERY_CANDIDATE_OMITTED:" + sid)
    return raw


def run(args):
    raw = check_bundle(args.skill, args.artifact_dir, args.bundle.read_bytes(), args.bundle_sha256)
    script, names = SKILLS[args.skill]
    with tempfile.TemporaryDirectory(prefix="verification-strict-") as directory:
        paths = {}
        for key in names:
            paths[key] = Path(directory) / (key + ".json")
            paths[key].write_bytes(raw[key])
        command = [sys.executable, "-B", str(ROOT / "skills" / args.skill / "scripts" / script), "check", "--live"]
        for name in names:
            command += ["--" + name, str(paths[name])]
        for name in ("case" if args.skill == "information-verification" else "plan", "ledger"):
            command += ["--" + name + "-sha256", digest(raw[name])]
        command += ["--checked-on", read_json(raw["ledger"])["checked_on"]]
        proc = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=120)
        result = json.loads(proc.stdout)
    passed = proc.returncode == 0 and result.get("release_ready") is True
    return {"bundle_pass": True, "release_ready": passed, "skill_result": result}, 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", choices=SKILLS, required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--bundle-sha256", required=True)
    try:
        result, code = run(parser.parse_args())
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        result, code = {"bundle_pass": False, "release_ready": False, "error": str(exc)}, 1
    print(json.dumps(result, ensure_ascii=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
