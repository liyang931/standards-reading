"""Shared verification primitives. Canonical copy: core/verification_core.py.

This module validates records and freshness, not the truth of their contents.
"""
from datetime import date
import json
import re
from urllib.parse import urlsplit

TYPES = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'null': type(None)}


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


def source_url_ok(value, live=False):
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if parts.scheme != "https" or "." not in host or parts.username is not None:
            return False
        if re.search(r"[\s\\]", value):
            return False
        if live and (host.endswith((".invalid", ".test", ".example", ".localhost"))
                     or host in {"example.com", "example.org", "example.net"}):
            return False
        return True
    except (ValueError, TypeError):
        return False


def current_day_matches(checked_on, today=None):
    """Use the host clock; optional date argument is for in-process test injection."""
    return checked_on == (today or date.today()).isoformat()
