"""Replay a public-policy regression, not a live or independently blinded audit.

Public official documents were examined on 2026-12-02. The ledger below is
a reconstructed fixture and may not be used to certify a real project.
"""
from argparse import Namespace
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/information-verification/scripts"))
from audit import check

CASE = ROOT / "skills/information-verification/tests/inputs/songjiang.json"
case = json.loads(CASE.read_text(encoding="utf-8"))
day = case["as_of"]
old = "https://www.songjiang.gov.cn/shsj_main/33bd96f5-1210-4644-bd7e-fb822c404c58/ddd507f1-15ab-4786-9b14-1a40675bfe44/%E6%94%BF%E5%BA%9C%E5%85%AC%E6%8A%A52023%E7%AC%AC%E5%9B%9B%E6%9C%9F%E7%BB%88%E7%A8%BF.pdf#page=6"
new = "https://www.songjiang.gov.cn/govxxgk/SHSJ43/2025-11-07/a88ef851-c775-4862-bbf8-ff08a00e2d47.html"
disclosure = "https://www.songjiang.gov.cn/govxxgk/SHSJ2/2026-05-29/ce3353f1-9fbf-452e-a799-02572710b724.html"
texts = {"old": "基建投资按不高于核定固定资产总投资的30%计入；按照其工业固定资产投资总额的10%给予补贴",
         "new": "自本意见发布之日起同时废止",
         "disclosure": "2025年区级财政专项资金使用情况联动公开项目"}
# Short original excerpts, not full documents; note PDF image retrieval failed.
sources = [dict(id=key,url=url,publisher="松江区政府" if key!="disclosure" else "松江区经委",
                authority="primary",kind="document",opened_on=day,trace="public-fixture-"+key,text=texts[key])
           for key,url in [("old",old),("new",new),("disclosure",disclosure)]]
ledger = dict(record="ledger",version="0.1",case_id=case["case_id"],mode="fixture",
              reviewer="public-regression-fixture",case_sha256=sha256(CASE.read_bytes()).hexdigest(),
              checked_on=day,sources=sources,searches=[],reviews=[])
for claim in case["claims"]:
    if claim["kind"] != "policy":
        continue
    cid = claim["id"]
    for kind in ("original","counter","cleanup","revision","replacement"):
        ids = ["old"] if kind=="original" else (["new","disclosure"] if kind=="counter" else ["new"])
        ledger["searches"].append(dict(claim_id=cid,kind=kind,query="fixture replay "+kind,
            channel="public source fixture",trace=cid+"-"+kind,on=day,outcome="checked",
            sources=ids,candidates=ids,note="Reconstructed test, not a live search"))
    ledger["reviews"].append(dict(claim_id=cid,verdict="confirmed",rationale="Replay: subsequent repeal controls; later historical payment disclosure is not revival.",
      evidence=[dict(source_id="old",role="original",location="政府公报印刷页2",quote="基建投资按不高于核定固定资产总投资的30%计入"),
                dict(source_id="new",role="event",location="正文末段",quote=texts["new"]),
                dict(source_id="disclosure",role="counter",location="表头",quote=texts["disclosure"])],
      events=[dict(kind="repeal",target=claim["target"],on="2025-11-07",coverage="whole",source_id="new")]))
with tempfile.TemporaryDirectory() as d:
    path = Path(d)/"ledger.json"
    path.write_text(json.dumps(ledger,ensure_ascii=False),encoding="utf-8")
    args = Namespace(case=CASE,ledger=path,live=False,replay=False,case_sha256=None,ledger_sha256=None,checked_on=None)
    result,code=check(args)
    by_id={row["id"]:row for row in result["claims"]}
    assert code==1 and not result["release_ready"]
    for cid in ("document","infra-rule","subsidy-rule"):
        assert by_id[cid]["status"]=="expired",(cid,by_id[cid])
    for cid in ("infra-amount","subsidy-amount"):
        assert by_id[cid]["status"]=="insufficient" and by_id[cid]["blocked_by"],(cid,by_id[cid])
    print("PASS public Songjiang replay: 3 expired claims, 2 blocked derived calculations; release_ready=false")
