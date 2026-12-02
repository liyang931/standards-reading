"""Adversarial tests for the host-side trust boundary, with synthetic artifacts."""
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))
from strict_gate import check_bundle, BundleError

DAY = "2026-12-02"
TODAY = date.fromisoformat(DAY)
SKILL = "information-verification"
fixture = ROOT / "skills" / SKILL / "tests" / "fixtures"
case = json.loads((fixture / "case.json").read_text(encoding="utf-8-sig"))
ledger = json.loads((fixture / "ledger.json").read_text(encoding="utf-8-sig"))

def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True).encode("utf-8")

def digest(x):
    return sha256(x).hexdigest()

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    def artifact(name, obj):
        raw = encode(obj)
        (root / name).write_bytes(raw)
        return {"name": name, "sha256": digest(raw)}
    sources = {s["id"]:artifact("source-"+s["id"]+".json",
                  {**{k:s[k] for k in ("url","publisher","opened_on")},"body":s["text"]})
               for s in ledger["sources"]}
    traces = {s["trace"]:artifact("search-"+s["trace"]+".json",
                 {"query":s["query"],"channel":s["channel"],"route":s["channel"],
                  "checked_on":s["on"],"source_ids":s["sources"],"candidate_ids":s["candidates"],
                  "state":s["outcome"]}) for s in ledger["searches"]}
    discovery = {"discoverer":"independent-scope-fixture","checked_on":DAY,
                 "items":[{k:c[k] for k in ("id","target","scope")} for c in case["claims"]],
                 "candidates":[{"item_id":"policy","source_id":"law"}]}
    manifest = {"version":"0.2","skill":SKILL,"mode":"fixture","checked_on":DAY,
                "files":{"case":artifact("case.json",case),"ledger":artifact("ledger.json",ledger)},
                "sources":sources,"searches":traces,"discovery":artifact("scope.json",discovery)}
    def verify(m, expect=None, pin=None, today=TODAY):
        raw=encode(m)
        try:
            check_bundle(SKILL,root,raw,pin or digest(raw),production=False,today=today)
        except BundleError as e:
            assert expect and str(e).startswith(expect), (expect,str(e))
        else:
            assert expect is None, ("unexpected pass",expect)
    verify(manifest)
    print("PASS intact fixture")
    verify(manifest,"UNTRUSTED_BUNDLE_PIN",pin="0"*64)
    verify(manifest,"STALE_BUNDLE",today=date(2026,12,3))
    m=deepcopy(manifest);del m["sources"]["law"];verify(m,"SOURCE_SNAPSHOT_COVERAGE")
    m=deepcopy(manifest);del m["searches"]["query-original"];verify(m,"SEARCH_TRACE_COVERAGE")
    m=deepcopy(manifest);m["sources"]["law"]["name"]="../secret";verify(m,"UNSAFE_ARTIFACT_PATH")
    m=deepcopy(manifest);m["sources"]["law"]["sha256"]="0"*64;verify(m,"ARTIFACT_HASH_MISMATCH")
    m=deepcopy(manifest);m["sources"]["law"]=artifact("forged.json",{"url":ledger["sources"][0]["url"],
        "publisher":ledger["sources"][0]["publisher"],"opened_on":DAY,"body":"unrelated"});verify(m,"SOURCE_TEXT_NOT_IN_SNAPSHOT")
    d=deepcopy(discovery);d["items"].append({"id":"omitted-replacement","target":"replacement policy","scope":"new applications"})
    m=deepcopy(manifest);m["discovery"]=artifact("scope-missing.json",d);verify(m,"DISCOVERED_ITEM_OMITTED")
    d=deepcopy(discovery);d["candidates"].append({"item_id":"policy","source_id":"counter"})
    m=deepcopy(manifest);m["discovery"]=artifact("scope-counter.json",d);verify(m,"DISCOVERY_CANDIDATE_OMITTED")
    d=deepcopy(discovery);d["discoverer"]=ledger["reviewer"]
    m=deepcopy(manifest);m["discovery"]=artifact("scope-self.json",d);verify(m,"DISCOVERY_NOT_INDEPENDENT")
    m=deepcopy(manifest);m["mode"]="live";verify(m,"BUNDLE_MODE")
    print("12/12 host bundle structural checks passed")
