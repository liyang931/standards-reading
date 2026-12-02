#!/usr/bin/env python3
"""Plan and verify an independently evidenced information audit."""

import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from arithmetic import CalculationError, calculate, decimal_text
from profiles import needs_official_channel, routes_for
from records import read_json, validate_record


def safe_url(value, live):
    try:
        url = urlsplit(value)
        host = url.hostname or ""
        if url.scheme != "https" or "." not in host or url.username is not None or re.search(r"[\s\\]", value):
            return False
        if live and (host.endswith((".invalid", ".test", ".example")) or
                     host in {"example.com", "example.org", "example.net"}):
            return False
        return True
    except ValueError:
        return False


class Audit:
    def __init__(self, case, ledger, live):
        self.case = case
        self.ledger = ledger
        self.live = live
        self.issues = []
        self.results = {}
        self.values = {}
        self.active = set()

    def issue(self, code, detail, item=None):
        issue = {"code": code, "detail": detail}
        if item is not None:
            issue["claim_id"] = item
        self.issues.append(issue)

    def index(self, rows, key, name):
        result = {}
        for row in rows:
            identifier = key(row)
            if identifier in result:
                self.issue("DUPLICATE", f"{name} 重复 {identifier}")
                continue
            result[identifier] = row
        return result

    def run(self):
        self.claims = self.index(self.case["claims"], lambda row: row["id"], "待核事项")
        self.sources = self.index(self.ledger["sources"], lambda row: row["id"], "来源")
        self.reviews = self.index(self.ledger["reviews"], lambda row: row["claim_id"], "复核")
        searches = self.index(self.ledger["searches"], lambda row: (row["claim_id"], row["kind"]), "检索记录")
        self.searches = {}
        for (identifier, kind), search in searches.items():
            if identifier not in self.claims:
                self.issue("UNPLANNED_SEARCH", f"冻结范围不包含 {identifier}")
            elif kind not in routes_for(self.claims[identifier]):
                self.issue("UNPLANNED_SEARCH", f"新增检索 {kind} 需纳入核查计划", identifier)
            self.searches.setdefault(identifier, {})[kind] = search
        for key in self.reviews:
            if key not in self.claims:
                self.issue("UNPLANNED_REVIEW", f"未预期的独立复核 {key}")
        for identifier in self.claims:
            self.evaluate(identifier)
        passed = not self.issues and all(row["status"] == "confirmed" for row in self.results.values())
        result = {
            "case_id": self.case["case_id"], "as_of": self.case["as_of"],
            "checked_on": self.ledger["checked_on"], "mode": self.ledger["mode"],
            "gate_pass": passed, "release_ready": self.live and passed,
            "coverage": {"planned": len(self.claims), "evaluated": len(self.results)},
            "claims": [self.results[key] for key in self.claims],
            "issues": self.issues,
        }
        if result["release_ready"]:
            result["publishable"] = [
                {"id": row["id"], "statement": row["draft_statement"], "scope": row["scope"],
                 "evidence": row.get("evidence", []), "calculation": row.get("calculation")}
                for row in result["claims"]
            ]
        return result

    def evaluate(self, identifier):
        if identifier in self.results:
            return self.results[identifier]
        if identifier in self.active:
            self.issue("DEPENDENCY_CYCLE", "发现循环依赖", identifier)
            return {"status": "insufficient"}
        claim = self.claims[identifier]
        self.active.add(identifier)
        start = len(self.issues)
        if claim["anchor"] not in self.case["brief"]:
            self.issue("ANCHOR_MISSING", "断言未绑定原始材料中的原句", identifier)
        if len(set(claim["depends_on"])) != len(claim["depends_on"]):
            self.issue("DUPLICATE", "依赖编号重复", identifier)
        dependencies = []
        for dependency in claim["depends_on"]:
            if dependency not in self.claims:
                self.issue("DEPENDENCY_MISSING", f"未知依赖 {dependency}", identifier)
                dependencies.append(dependency)
            elif self.evaluate(dependency)["status"] != "confirmed":
                dependencies.append(dependency)
        row = {
            "id": identifier, "risk": claim["risk"], "draft_statement": claim["statement"],
            "target": claim["target"], "scope": claim["scope"],
            "blocked_by": dependencies,
        }
        if claim["kind"] == "calculation":
            status = self.calculation(claim, row)
        else:
            if claim["expression"] is not None or claim["expected"] is not None:
                self.issue("CALC_SPEC", "资料项不能携带未经复算的表达式", identifier)
            status = self.document(claim, row)
        if dependencies:
            self.issue("DEPENDENCY_BLOCKED", "前提未确认，阻断派生结论", identifier)
            if status == "confirmed":
                status = "insufficient"
        if status == "confirmed" and len(self.issues) > start:
            status = "insufficient"
        row["status"] = status
        self.results[identifier] = row
        self.active.remove(identifier)
        return row

    def calculation(self, claim, row):
        identifier = claim["id"]
        refs = {key: self.values[key] for key in claim["depends_on"] if key in self.values}
        try:
            number, unit, matches = calculate(claim["expression"], claim["expected"], refs)
        except CalculationError as error:
            self.issue(error.code, str(error), identifier)
            return "insufficient"
        self.values[identifier] = (number, unit)
        row["calculation"] = {"amount": decimal_text(number), "unit": unit, "matches": matches}
        if not matches:
            self.issue("CALC_MISMATCH", "复算不等于待审结果", identifier)
            return "conflict"
        if claim["risk"] == "high" and not row["blocked_by"]:
            review = self.reviews.get(identifier)
            if review is None or review["verdict"] != "confirmed":
                self.issue("CALC_REVIEW_MISSING", "高风险测算须由独立复核者校准输入与待发布句子", identifier)
                return "insufficient"
            primary, _, _ = self.review_evidence(review, row)
            if "original" not in primary:
                self.issue("PRIMARY_MISSING", "缺少证明测算原始输入的第一手材料", identifier)
                return "insufficient"
        return "confirmed"

    def valid_source(self, source_id, identifier):
        source = self.sources.get(source_id)
        if source is None:
            self.issue("UNKNOWN_SOURCE", f"未知证据来源 {source_id}", identifier)
        elif source["opened_on"] != self.ledger["checked_on"]:
            self.issue("STALE_SOURCE", f"{source_id} 不是本次重新打开的资料", identifier)
        elif not safe_url(source["url"], self.live):
            self.issue("SOURCE_URL", f"{source_id} 缺少可用 HTTPS 地址", identifier)
        else:
            return source
        return None

    def review_evidence(self, review, row):
        primary = set()
        accepted = set()
        authoritative_events = set()
        references = []
        for entry in review["evidence"]:
            identifier = review["claim_id"]
            source_id = entry["source_id"]
            source = self.valid_source(source_id, identifier)
            if source is None:
                continue
            if entry["quote"] not in source["text"]:
                self.issue("QUOTE_MISMATCH", f"{source_id} 与原文摘录不一致", identifier)
                continue
            accepted.add(source_id)
            references.append({**entry, "url": source["url"], "publisher": source["publisher"]})
            role = entry["role"]
            if source["authority"] == "primary" and (
                source["kind"] == "document" or (source["kind"] == "index" and role == "support")
            ):
                primary.add(role)
                if role == "event":
                    authoritative_events.add(source_id)
        row["evidence"] = references
        return primary, accepted, authoritative_events

    def check_searches(self, claim, evidence):
        identifier = claim["id"]
        failed = False
        for kind in routes_for(claim):
            search = self.searches.get(identifier, {}).get(kind)
            if search is None:
                self.issue("SEARCH_MISSING", f"未记录 {kind} 检索", identifier)
                failed = True
                continue
            if search["outcome"] == "failed" or search["on"] != self.ledger["checked_on"]:
                self.issue("SEARCH_FAILED", f"{kind}: {search['note']}", identifier)
                failed = True
                continue
            observed = [self.valid_source(key, identifier) for key in set(search["sources"])]
            if not observed or not all(observed) or (needs_official_channel(claim) and not any(
                item and item["authority"] == "primary" and item["kind"] in {"document", "index"}
                for item in observed
            )):
                self.issue("SEARCH_TRACE", f"{kind} 缺少可回访的官方或原始检索结果", identifier)
                failed = True
            if set(search["candidates"]) - evidence:
                self.issue("CANDIDATE_OMITTED", f"{kind} 找到相关候选却未完成逐项证据核对", identifier)
        return failed

    def lifecycle(self, claim, review, row, authoritative):
        applicable = []
        for event in review["events"]:
            if event["target"] != claim["target"] or event["source_id"] not in authoritative:
                self.issue("EVENT_UNBOUND", "变更事件缺少与本目标的官方原文绑定", claim["id"])
                continue
            if event["kind"] == "amend" and event["coverage"] != "claim":
                self.issue("EVENT_UNBOUND", "局部修订须对应待核条款，不能扩大为整件失效", claim["id"])
                continue
            applicable.append(event)
        row["events"] = applicable
        as_of = self.case["as_of"]
        if any(event["kind"] != "start" and event["on"] <= as_of for event in applicable):
            return "expired"
        if any(event["kind"] == "start" and event["on"] > as_of for event in applicable):
            self.issue("FUTURE_START", "取得明确生效日期，判断日尚未生效", claim["id"])
            return "insufficient"
        return None

    def document(self, claim, row):
        identifier = claim["id"]
        review = self.reviews.get(identifier)
        if review is None:
            self.issue("REVIEW_MISSING", "缺少独立复核记录", identifier)
            self.check_searches(claim, set())
            return "insufficient"
        row["rationale"] = review["rationale"]
        primary, evidence, authorities = self.review_evidence(review, row)
        failed = self.check_searches(claim, evidence)
        period = self.lifecycle(claim, review, row, authorities)
        verdict = review["verdict"]
        if verdict == "conflict":
            if not {"original", "counter"} <= primary:
                self.issue("PRIMARY_MISSING", "冲突需保全两方权威材料", identifier)
                return "insufficient"
            return "conflict"
        if failed or verdict == "search_failed":
            return "search_failed"
        if verdict == "insufficient":
            return "insufficient"
        required = {"original"}
        if verdict == "not_applicable":
            required.add("scope")
        elif period != "expired" and (claim["kind"] == "policy" or claim["risk"] == "high"):
            required.add("support")
        if required - primary:
            self.issue("PRIMARY_MISSING", f"缺少第一手证据 {', '.join(sorted(required - primary))}", identifier)
            return "insufficient"
        if verdict == "not_applicable":
            return "not_applicable"
        return period or "confirmed"


def read_case(path):
    raw = path.read_bytes()
    return raw, validate_record(read_json(raw), "case")


def check(args, today=None):
    raw_case, case = read_case(args.case)
    raw_ledger = args.ledger.read_bytes()
    ledger = validate_record(read_json(raw_ledger), "ledger")
    audit = Audit(case, ledger, args.live)
    case_sha = sha256(raw_case).hexdigest()
    ledger_sha = sha256(raw_ledger).hexdigest()
    if ledger["case_id"] != case["case_id"] or ledger["case_sha256"] != case_sha:
        audit.issue("CASE_PIN", "独立复核记录未绑定此冻结 case 文件")
    if case["author"].casefold() == ledger["reviewer"].casefold():
        audit.issue("NOT_INDEPENDENT", "撰写人与复核人为同一身份")
    if case["as_of"] > ledger["checked_on"]:
        audit.issue("DATE_SCOPE", "判断日晚于实际核验日期")
    if args.live or args.replay:
        if ledger["mode"] != "live":
            audit.issue("FIXTURE", "合成账本只能用于离线测试")
        if (args.case_sha256 != case_sha or args.ledger_sha256 != ledger_sha
                or args.checked_on != ledger["checked_on"]):
            audit.issue("TRUST_PIN", "生产验收需要独立提供两个文件摘要和核验日")
        if args.live and ledger["checked_on"] != (today or date.today()).isoformat():
            audit.issue("STALE_RUN", "生产验收要求在本地当前日重新核验，历史记录可用 replay")
    elif ledger["mode"] != "fixture":
        audit.issue("MODE", "真实记录应在 live 模式下经独立验收")
    result = audit.run()
    if args.replay:
        result["mode"] = "replay"
    result["case_sha256"] = case_sha
    result["ledger_sha256"] = ledger_sha
    return result, 0 if result["gate_pass"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="输出冻结待核事项和所需检索路径")
    plan.add_argument("case", type=Path)
    verify = commands.add_parser("check", help="检查冻结计划和独立证据")
    verify.add_argument("--case", type=Path, required=True)
    verify.add_argument("--ledger", type=Path, required=True)
    mode = verify.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--replay", action="store_true", help="回放带摘要的历史账本，始终禁止发布")
    verify.add_argument("--case-sha256")
    verify.add_argument("--ledger-sha256")
    verify.add_argument("--checked-on")
    args = parser.parse_args()
    try:
        if args.command == "check":
            result, code = check(args)
        else:
            raw, case = read_case(args.case)
            result = {
                "case_id": case["case_id"], "as_of": case["as_of"],
                "case_sha256": sha256(raw).hexdigest(),
                "tasks": [
                    {"id": claim["id"], "target": claim["target"], "scope": claim["scope"],
                     "statement": claim["statement"], "queries": routes_for(claim)}
                    for claim in case["claims"]
                ],
            }
            code = 0
    except (OSError, ValueError, RecursionError) as error:
        result, code = {"gate_pass": False, "release_ready": False,
                        "issues": [{"code": "INPUT", "detail": str(error)}]}, 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())

