#!/usr/bin/env python3
"""Deterministic evidence gate. Uses only the Python standard library."""

import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from profiles import profile_for

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema" / "evidence.schema.json"
STATUS_ROLES = {
    "verified": {"status"},
    "revoked": {"notice"},
    "superseded": {"notice", "replacement"},
    "partially_invalid": {"notice"},
    "future": {"notice"},
}
USE_BY_STATUS = {
    "verified": {"as_basis", "status_only"},
    "revoked": {"status_only"},
    "superseded": {"status_only"},
    "partially_invalid": {"status_only"},
    "future": {"status_only"},
    "unconfirmed": {"none"},
}
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复的 JSON 字段 {key!r}")
        result[key] = value
    return result


def read_json(raw):
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_json_object)


def validate(value, rule, definitions, path="$"):
    """Validate the keywords used by the bundled schema."""
    if "$ref" in rule:
        return validate(value, definitions[rule["$ref"].split("/")[-1]], definitions, path)
    if "anyOf" in rule:
        variants = (validate(value, option, definitions, path) for option in rule["anyOf"])
        return [] if any(not errors for errors in variants) else [f"{path} 格式无效"]
    if type(value) is not TYPES[rule["type"]]:
        return [f"{path} 应为 {rule['type']}"]
    errors = []
    if type(value) is dict:
        properties = rule["properties"]
        errors.extend(f"{path}.{key} 缺失" for key in rule["required"] if key not in value)
        if not rule.get("additionalProperties", True):
            errors.extend(f"{path}.{key} 未定义" for key in value if key not in properties)
        for key in value.keys() & properties.keys():
            errors.extend(validate(value[key], properties[key], definitions, f"{path}.{key}"))
    elif type(value) is list:
        if len(value) < rule.get("minItems", 0):
            errors.append(f"{path} 条目不足")
        for index, entry in enumerate(value):
            errors.extend(validate(entry, rule["items"], definitions, f"{path}[{index}]"))
    elif type(value) is str:
        if "enum" in rule and value not in rule["enum"]:
            errors.append(f"{path} 取值无效")
        if len(value) < rule.get("minLength", 0) or (
            "pattern" in rule and not re.search(rule["pattern"], value)
        ):
            errors.append(f"{path} 字符串格式无效")
        if rule.get("format") == "date":
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                errors.append(f"{path} 日期无效")
    return sorted(errors)


def claim_sha(claim):
    canonical = json.dumps(claim, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


def valid_url(url, live):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        if parts.scheme != "https" or "." not in host or parts.username is not None:
            return False
        if re.search(r"[\s\\]", url):
            return False
        if live and (host.split(".")[-1] in {"invalid", "test", "example", "localhost"}
                     or host in {"example.com", "example.org", "example.net"}):
            return False
        return True
    except ValueError:
        return False


class Gate:
    def __init__(self, plan, packet, ledger, live):
        self.plan = plan
        self.packet = packet
        self.ledger = ledger
        self.live = live
        self.errors = []

    def flag(self, code, detail, item=None):
        error = {"code": code, "detail": detail}
        if item is not None:
            error["item_id"] = item
        self.errors.append(error)

    def index(self, rows, key, label):
        indexed = {}
        for row in rows:
            value = key(row)
            if value in indexed:
                self.flag("DUPLICATE", f"{label} 重复 {value}")
            else:
                indexed[value] = row
        return indexed

    def inspect(self):
        if len({self.plan["run_id"], self.packet["run_id"], self.ledger["run_id"]}) != 1:
            self.flag("RUN_MISMATCH", "plan、packet 和 ledger 须属于同一次核验")
        if self.packet["author"].casefold() == self.ledger["reviewer"].casefold():
            self.flag("NOT_INDEPENDENT", "撰写人和独立复核者相同")
        checked_on = self.ledger["checked_on"]
        if self.plan["as_of"] > checked_on:
            self.flag("AS_OF_UNOBSERVABLE", "判断日期晚于实际检索日期")
        items = self.index(self.plan["items"], lambda row: row["id"], "计划事项")
        claims = self.index(self.packet["claims"], lambda row: row["item_id"], "结论")
        reviews = self.index(self.ledger["reviews"], lambda row: row["item_id"], "独立复核")
        self.sources = self.index(self.ledger["sources"], lambda row: row["id"], "来源")
        searches = self.index(
            self.ledger["searches"], lambda row: (row["item_id"], row["kind"], row["channel"]),
            "检索记录",
        )
        self.index(self.ledger["searches"], lambda row: row["tool_ref"], "检索工具结果定位")
        for identifier in sorted((claims.keys() | reviews.keys()
                                  | {key[0] for key in searches}) - items.keys()):
            self.flag("UNPLANNED_ITEM", "核验证据超出冻结范围", identifier)
        for source in self.sources.values():
            if not valid_url(source["url"], self.live):
                self.flag("BAD_SOURCE_URL", f"来源 {source['id']} 缺少有效 HTTPS 地址")
            if source["opened_on"] != checked_on:
                self.flag("STALE_SOURCE", f"来源 {source['id']} 并非本次重新打开")
        for item_id, item in items.items():
            claim = claims.get(item_id)
            related = {key[1:]: row for key, row in searches.items() if key[0] == item_id}
            self.check_searches(item, related, claim)
            if claim is None:
                self.flag("COVERAGE_MISSING", "计划事项缺少结论", item_id)
                continue
            self.check_claim(item, claim, reviews.get(item_id))
        return items, claims

    def check_searches(self, item, searches, claim):
        item_id = item["id"]
        profile = profile_for(item)
        requirements = self.index(
            item["requirements"], lambda row: (row["kind"], row["channel"]),
            f"{item_id} 的检索计划",
        )
        for key in sorted(searches.keys() - requirements.keys()):
            self.flag("SEARCH_UNPLANNED", f"新增渠道 {'/'.join(key)} 须纳入计划并复核", item_id)
        for kind in sorted(profile.required_searches - {key[0] for key in requirements}):
            self.flag("PLAN_GAP", f"缺少必需的检索类别 {kind}", item_id)
        evidence_ids = {entry["source_id"] for entry in claim["evidence"]} if claim else set()
        original_ids = {
            entry["source_id"] for entry in claim["evidence"] if entry["role"] == "original"
        } if claim else set()
        for key, requirement in requirements.items():
            search = searches.get(key)
            label = "/".join(key)
            if search is None:
                self.flag("SEARCH_MISSING", f"缺少检索 {label}", item_id)
                continue
            if search["state"] == "unavailable":
                self.flag("SEARCH_UNAVAILABLE", f"{label}，{search['notes']}", item_id)
                continue
            if search["route"] != requirement["route"]:
                self.flag("ROUTE_MISMATCH", f"{label} 的实际渠道与计划不符", item_id)
            if search["searched_on"] != self.ledger["checked_on"]:
                self.flag("STALE_SEARCH", f"{label} 并非本次重新运行", item_id)
            observed = set(search["source_ids"])
            candidates = set(search["candidate_ids"])
            if not observed or (observed | candidates) - self.sources.keys():
                self.flag("SEARCH_NO_TRACE", f"{label} 的原始结果缺失", item_id)
            if profile.require_official_routes and not any(
                self.sources[source_id]["authority"] == "primary"
                and self.sources[source_id]["kind"] in {"official_index", "document"}
                for source_id in observed & self.sources.keys()
            ):
                self.flag("OFFICIAL_ROUTE_MISSING", f"{label} 缺少打开的官方资料或索引", item_id)
            if candidates - evidence_ids:
                self.flag("CANDIDATE_UNRESOLVED", f"{label} 有相关候选未进入逐项证据", item_id)
            if key[0] == "original" and not (original_ids & candidates):
                self.flag("ORIGINAL_NOT_RETRIEVED", f"{label} 未联结本次找到的正式原文", item_id)

    def check_claim(self, item, claim, review):
        item_id = item["id"]
        if review is None or review["decision"] != "accept":
            self.flag("REVIEW_MISSING", "独立复核未通过或缺失", item_id)
        elif review["claim_sha256"] != claim_sha(claim):
            self.flag("REVIEW_MISMATCH", "交付结论或证据在复核后发生变化", item_id)
        status = claim["status"]
        if claim["use"] not in USE_BY_STATUS[status]:
            self.flag("UNSAFE_USE", f"{status} 不支持用途 {claim['use']}", item_id)
        if status == "unconfirmed":
            self.flag("UNCONFIRMED", claim["basis"], item_id)
        if (status == "partially_invalid") != (claim["affected_scope"] is not None):
            self.flag("AFFECTED_SCOPE", "仅部分失效状态须明确列出受影响的范围", item_id)
        primary_roles = set()
        for entry in claim["evidence"]:
            source = self.sources.get(entry["source_id"])
            if source is None:
                self.flag("UNKNOWN_SOURCE", f"缺少来源 {entry['source_id']}", item_id)
                continue
            if entry["quote"] not in source["text"]:
                self.flag("QUOTE_MISMATCH", f"{source['id']} 中找不到逐字摘录", item_id)
                continue
            if source["authority"] != "primary":
                continue
            if source["kind"] == "document" or (
                source["kind"] == "official_index" and entry["role"] == "status"
            ):
                primary_roles.add(entry["role"])
        if status == "unconfirmed":
            return
        required = {"original"}
        if profile_for(item).require_positive_status or status != "verified":
            required |= STATUS_ROLES[status]
        for role in sorted(required - primary_roles):
            self.flag("PRIMARY_EVIDENCE_MISSING", f"缺少合格的第一手证据 {role}", item_id)
        day = claim["effective_on"]
        if status == "future":
            if day is None or day <= self.plan["as_of"]:
                self.flag("STATUS_DATE_MISMATCH", "未来施行须有晚于判断日的施行日期", item_id)
        elif status != "verified" and day is None:
            self.flag("STATUS_DATE_MISMATCH", "失效、替代或部分失效须有实际生效日期", item_id)
        elif day is not None and day > self.plan["as_of"]:
            self.flag("STATUS_DATE_MISMATCH", "该状态的生效日期晚于判断日", item_id)

    def result(self, items, claims):
        gate_pass = not self.errors
        result = {
            "gate_pass": gate_pass,
            "release_ready": self.live and gate_pass,
            "mode": "live" if self.live else "offline",
            "as_of": self.plan["as_of"],
            "checked_on": self.ledger["checked_on"],
            "coverage": {"planned": len(items), "with_claim": len(items.keys() & claims.keys())},
            "errors": self.errors,
        }
        if result["release_ready"]:
            result["findings"] = []
            for item_id, item in items.items():
                claim = claims[item_id]
                result["findings"].append({
                    **claim, "target": item["target"], "scope": item["scope"],
                    "evidence": [
                        {**entry, "url": self.sources[entry["source_id"]]["url"],
                         "publisher": self.sources[entry["source_id"]]["publisher"]}
                        for entry in claim["evidence"]
                    ],
                })
        return result


def check(args, definitions, today=None):
    paths = {"plan": args.plan, "packet": args.packet, "ledger": args.ledger}
    raw = {name: path.read_bytes() for name, path in paths.items()}
    documents = {name: read_json(data) for name, data in raw.items()}
    schema_errors = [
        {"code": "SCHEMA", "detail": f"{name} {error}"}
        for name, document in documents.items()
        for error in validate(document, definitions[name], definitions)
    ]
    if schema_errors:
        return {"gate_pass": False, "release_ready": False, "errors": schema_errors}, 2
    plan, packet, ledger = (documents[name] for name in paths)
    gate = Gate(plan, packet, ledger, args.live)
    # Replay retains the live URL checks without enabling release.
    if args.replay:
        gate.live = True
    if ledger["plan_sha256"] != sha256(raw["plan"]).hexdigest():
        gate.flag("PLAN_REVIEW_MISMATCH", "独立复核记录与冻结的计划文件不匹配")
    if args.live or args.replay:
        if ledger["mode"] != "live":
            gate.flag("FIXTURE_MODE", "合成数据不能用于实际发布")
        if args.live and ledger["checked_on"] != (today or date.today()).isoformat():
            gate.flag("STALE_RUN", "生产发布须在当前本地日期重新核验；历史记录仅可回放")
        if args.checked_on != ledger["checked_on"]:
            gate.flag("FRESHNESS_PIN", "核验日期须由独立复核者从本次会话提供")
        for name, expected in (("plan", args.plan_sha256), ("ledger", args.ledger_sha256)):
            if not expected or expected.lower() != sha256(raw[name]).hexdigest():
                gate.flag("TRUST_PIN", f"{name} 缺少匹配的独立摘要")
    elif ledger["mode"] != "fixture":
        gate.flag("OFFLINE_MODE", "离线模式仅用于合成用例")
    result = gate.result(*gate.inspect())
    if args.replay:
        result["mode"] = "replay"
        result["release_ready"] = False
        result.pop("findings", None)
    return result, 0 if result["gate_pass"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    checks = commands.add_parser("check", help="验收计划、结论和独立复核记录")
    for name in ("plan", "packet", "ledger"):
        checks.add_argument(f"--{name}", type=Path, required=True)
    mode = checks.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="依据独立摘要执行生产门禁")
    mode.add_argument("--replay", action="store_true", help="历史记录回放，不允许发布")
    checks.add_argument("--plan-sha256")
    checks.add_argument("--ledger-sha256")
    checks.add_argument("--checked-on")
    digests = commands.add_parser("claim-digests", help="输出供复核者绑定决定的逐项摘要")
    digests.add_argument("packet", type=Path)
    args = parser.parse_args()
    try:
        definitions = read_json(SCHEMA_PATH.read_bytes())["$defs"]
        if args.command == "check":
            result, code = check(args, definitions)
        else:
            packet = read_json(args.packet.read_bytes())
            errors = validate(packet, definitions["packet"], definitions)
            if errors:
                raise ValueError(" | ".join(errors))
            result = [{"item_id": claim["item_id"], "claim_sha256": claim_sha(claim)}
                      for claim in packet["claims"]]
            code = 0
    except (OSError, ValueError, RecursionError) as error:
        result, code = {"gate_pass": False, "release_ready": False,
                        "errors": [{"code": "INPUT", "detail": str(error)}]}, 2
    # ASCII JSON keeps command output safe under Windows legacy console encodings.
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())

