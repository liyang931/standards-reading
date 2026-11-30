#!/usr/bin/env python3
"""数值 lint：对比 L0 与 L2 的数值 token，提示疑似转录错误与 %/‰ 混淆风险。

用法：
    python3 numeric_lint.py <L0.txt> <L2.md>
    python3 numeric_lint.py --strict [--exceptions 例外登记.json]
        <L0.txt> <L2.md>

(a) 分别统计两文件的数值 token（数字+单位）；
(b) 列出在 L2 中出现、但在 L0 中找不到相同数值 token 的条目（带 L2 行号与
    行内容节选），提示人工复核——这是疑似转录错误，不是定罪；
(c) 单独统计两文件中 % 与 ‰ 各出现次数并对比，提醒千分比/百分比混淆风险；
(d) 列出 L2 中所有“×项/×类/×条/×种”计数主张（带行号），供人工核对源枚举数量。

数值 token 比对口径：数值按数值相等（3 与 3.0 视为相同），单位归一化
（㎡/m2 归为 m²，hm2 归为 hm²）。千分位逗号忽略（如 6,980 视为 6980）。

**已知局限（v0.2.1，Gemini Neon 评审发现 1）：本脚本无法发现同源 OCR 错误——
若 L0 本身把 3‰ 错识为 3%，L2 忠实抄入后两者完全一致，脚本报 0 错误。
此类错误只能由（五）高危单位清单逐条目视原图发现；本脚本每次运行都会
在输出中重申这一局限。**

只用 Python 标准库。输出中文。

**例外登记（v0.2.3）**：`--strict --exceptions 登记.json` 时，每条严格报警
（%/‰ 冲突、L2 独有的高危单位数值）须有登记条目覆盖，否则仍退出 1。
登记文件按本存放（与校准日志同目录），格式与防篡改规则见
templates/calibration-log.md“数值例外登记”一节；条目以 entry_hash
绑定源 PDF 哈希、L0 哈希、报警身份与核实证据，改动条目而不重算哈希
即加载失败，改动后重算仍须与当前实际报警逐条匹配（token + 条文号/
上下文锚点），否则该报警仍算未登记。无 --exceptions 时行为与旧版一致。

**全角字形归一化（v0.2.4，GB 50472 盲测附带发现，同族缺陷）**：
L0 用全角 ％（15 处）、／（21 处）、．（411 行），L2 用半角，
token 集合 diff 把同一数值判为 L2 独有（盲测 31 个 L2 独有 token
中约 20 个为此类误报，见校准日志 §4 (a) 组）。`normalize_fullwidth`
只做字形折叠，不改数值与单位：．→.、％→%、／→/、全角数字 ０-９→0-9
（三本已校准书 L0 中全角数字均为 0 处，预防性同族折叠）；小写 l
仅在复单位 l/min、l/s 中折为 L（"1 l／min" 与 L2 "1L/min" 同值；
模式要求数字在前、斜杠在后，独立 "2l" 不折——l/L 一般等价会改
单位符号，不静默做，夹具 numeric_lint_fullwidth_* 证明；独立 l
的报警如有，走例外登记，不放宽判定）。
"""

import hashlib
import json
import re
import sys
from collections import Counter

USAGE = ("用法：python3 numeric_lint.py [--strict] "
         "[--exceptions 例外登记.json] <L0.txt> <L2.md>")

# 高危单位：一字之差即翻数量级或改逻辑的单位（Neon 评审发现 1、Grok 评审）
HIGH_RISK_UNITS = {"%", "‰", "m²", "hm²", "mm"}

NUM = r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
UNITS = ["万元/亩", "万元", "亿元", "元/㎡", "元/亩", "hm²", "hm2",
         "m²", "m2", "㎡", "mm/s", "m/s", "MPa", "kPa", "μm",
         "mm", "cm", "km", "℃", "%", "‰", "m", "kg", "t", "dB", "L", "万", "元"]
UNIT_ALT = "|".join(re.escape(u) for u in UNITS)
TOKEN_RE = re.compile("(" + NUM + r")\s*(" + UNIT_ALT + ")")

UNIT_NORM = {"㎡": "m²", "m2": "m²", "hm2": "hm²"}

COUNT_RE = re.compile(r"(\d+)\s*(项|类|条|种)")

EXCERPT_LEN = 90


def token_key(num_str, unit):
    value = float(num_str.replace(",", ""))
    return (value, UNIT_NORM.get(unit, unit))


def token_display(key):
    value, unit = key
    if value == int(value):
        num = str(int(value))
    else:
        num = str(value)
    return "%s%s" % (num, unit)


# ---- v0.2.4：全角字形归一化（见模块 docstring）----
# 逐字符 1:1 折叠：．(U+FF0E) → .、％(U+FF05) → %、／(U+FF0F) → /、
# 全角数字 ０-９(U+FF10–FF19) → 0-9。折叠不改变行号与行结构
# （translate 逐字符等长），token 比对用归一化文本，行内容摘录仍取原文。
_FULLWIDTH_MAP = str.maketrans({
    "\uff0e": ".", "\uff05": "%", "\uff0f": "/",
    **{chr(0xFF10 + i): str(i) for i in range(10)},
})
# 复单位中的小写 l 折为 L：要求数字在前、斜杠在后
# （"1 l／min"、"1l/min" → "1L/min"）；独立 "2l" 不动。
_LITER_COMPOUND_RE = re.compile(r"([0-9])(\s*)l(\s*/)")


def normalize_fullwidth(text):
    """全角字形归一化（仅用于 token 提取比对，不改动原文文件）。"""
    text = text.translate(_FULLWIDTH_MAP)
    return _LITER_COMPOUND_RE.sub(r"\1\2L\3", text)


def collect_tokens(text, match_text=None):
    """返回 (token 集合, 单位 Counter, 按行出现的 token 列表)。

    match_text 为归一化后的比对文本（与 text 行结构一致）时，token
    从 match_text 取，行内容仍取原文 text（摘录保持 verbatim）。
    """
    if match_text is None:
        match_text = text
    keys = set()
    unit_counter = Counter()
    occurrences = []  # (行号, 行文本, key)
    for lineno, (line, mline) in enumerate(
            zip(text.splitlines(), match_text.splitlines()), 1):
        for m in TOKEN_RE.finditer(mline):
            key = token_key(m.group(1), m.group(2))
            keys.add(key)
            unit_counter[key[1]] += 1
            occurrences.append((lineno, line, key))
    return keys, unit_counter, occurrences


def excerpt(line, limit=EXCERPT_LEN):
    s = line.strip()
    return s if len(s) <= limit else s[:limit] + "……"


# ---- v0.2.3：数值例外登记（exception registry）----
# 缺陷：GB 50073 已升 content_verified，但 numeric_lint --strict 仍退出 1——
# 8 个报警已在校准日志 §6.2 逐条签收，严格模式与发布状态不一致。
# 登记只覆盖“已由人工核实”的报警，不放宽判定：无登记时行为与旧版完全一致。
#
# 防篡改设计（无密钥，靠绑定 + 审计链，不靠保密）：
# 1. 每条 entry 带 entry_hash = SHA256(标准号 + 源 PDF 哈希 + L0 哈希 +
#    报警身份 + 异常内容 + 证据 + 结论 + 核实人/日期 的规范 JSON)。
#    改动 entry 任一绑定字段而不重算哈希 → 加载即失败；
#    改动字段并重算哈希 → 该 entry 仍须与当前实际报警逐条匹配
#    （token + 条文号/上下文锚点），改去覆盖另一报警即失配 → 失败。
#    重算哈希本身是“重新签署”，签署内容（证据、核实人、日期）留在
#    文件中可审计；登记文件 SHA256 另记入校准日志，事后改动可发现。
# 2. 登记文件顶层绑定 source_hash（源 PDF）与 l0_sha256（冻结版 L0）：
#    源文件或 L0 一换，整份登记失效，须重新核实签署，不得沿用。
# 3. 登记按本存放（与校准日志同目录），不设全局登记：跨本沿用即
#    source_hash 失配 → 失败。
# 4. l2_line 只作审计备注，不参与匹配与哈希：L2 修订会移行，稳定锚点
#    是 token + 条文号/上下文，不是行号。
# 5. 未登记报警仍失败；过期条目（登记了当前不存在的报警）只警告，不失败。
# 6. 登记不覆盖非严格报警：%↔‰ 等值换算仍走旧豁免；非高危单位的
#    L2 独有 token 本就不触发严格失败，无须登记。

REGISTRY_FORMAT_VERSION = 1
SOURCE_HASH_RE = re.compile(r"^source_hash:\s*[\"']?([0-9a-fA-F]{64})[\"']?",
                            re.M)
STANDARD_RE = re.compile(r"^standard:\s*[\"']?(.+?)[\"']?\s*$", re.M)

UNIQUE_ENTRY_FIELDS = ("kind", "token", "value", "unit", "clause_ref",
                       "clause_number", "context", "anomaly", "evidence",
                       "result", "verified_by", "verified_date")
CONFLICT_ENTRY_FIELDS = ("kind", "value", "l0_units", "l2_units",
                         "clause_ref", "clause_number", "context",
                         "anomaly", "evidence", "result", "verified_by",
                         "verified_date")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def entry_binding(entry, registry):
    """entry_hash 的绑定内容：登记身份 + 报警身份 + 核实证据。"""
    fields = (UNIQUE_ENTRY_FIELDS if entry.get("kind")
              == "l2_unique_high_risk" else CONFLICT_ENTRY_FIELDS)
    d = {"standard_id": registry.get("standard_id"),
         "source_hash": registry.get("source_hash"),
         "l0_sha256": registry.get("l0_sha256")}
    for f in fields:
        d[f] = entry.get(f)
    return d


def compute_entry_hash(entry, registry):
    canon = json.dumps(entry_binding(entry, registry), sort_keys=True,
                       ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def clause_number_re(number):
    """条文号匹配：前后不得紧邻数字或点（防 5.7.1 误 match 15.7.1）。"""
    return re.compile(r"(?<![\d.])" + re.escape(number) + r"(?![\d.])")


def entry_covers_line(entry, line):
    """同一 L2 行是否满足该 entry 的锚点：条文号（若有）+ 上下文（若有）。"""
    number = entry.get("clause_number")
    if number and not clause_number_re(str(number)).search(line):
        return False
    context = entry.get("context")
    if context and context not in line:
        return False
    return True


def load_exceptions(path, l0_path, l2_text):
    """加载并校验例外登记。返回 (entries, errors)；errors 非空即不可用。"""
    errors = []
    try:
        with open(path, encoding="utf-8") as f:
            registry = json.load(f)
    except (OSError, ValueError) as e:
        return None, ["读取例外登记失败：%s" % e]
    if not isinstance(registry, dict):
        return None, ["例外登记顶层须为 JSON 对象"]
    if registry.get("format_version") != REGISTRY_FORMAT_VERSION:
        errors.append("例外登记 format_version 须为 %d，实为 %r"
                      % (REGISTRY_FORMAT_VERSION,
                         registry.get("format_version")))
    entries = registry.get("entries")
    if not isinstance(entries, list):
        errors.append("例外登记缺少 entries 列表")
        entries = []
    # 顶层绑定：源 PDF 哈希须与 L2 frontmatter 的 source_hash 一致；
    # L0 哈希须与当前冻结版 L0 文件一致；标准号若 L2 有则须一致。
    m = SOURCE_HASH_RE.search(l2_text)
    if not m:
        errors.append("L2 frontmatter 无 source_hash，无法绑定例外登记")
    elif registry.get("source_hash") != m.group(1).lower():
        errors.append("例外登记 source_hash 与 L2 frontmatter 不一致"
                      "（登记属另一源文件，不得沿用）")
    try:
        actual_l0 = sha256_file(l0_path)
    except OSError as e:
        errors.append("读取 L0 计算哈希失败：%s" % e)
        actual_l0 = None
    if actual_l0 and registry.get("l0_sha256") != actual_l0:
        errors.append("例外登记 l0_sha256 与当前 L0 文件不一致"
                      "（L0 已变，登记失效，须重新核实签署）")
    std = STANDARD_RE.search(l2_text)
    if std and registry.get("standard_id") != std.group(1):
        errors.append("例外登记 standard_id（%r）与 L2（%r）不一致"
                      % (registry.get("standard_id"), std.group(1)))
    # 逐条校验：字段齐全 + entry_hash 重算一致 + 无完全重复条目。
    seen = set()
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append("第 %d 条 entry 须为 JSON 对象" % i)
            continue
        kind = entry.get("kind")
        if kind == "l2_unique_high_risk":
            required = ("token", "value", "unit", "clause_ref",
                        "anomaly", "evidence", "result", "verified_by",
                        "verified_date")
            identity = ("unique", entry.get("value"), entry.get("unit"),
                        entry.get("clause_number"), entry.get("context"))
        elif kind == "percent_permill_conflict":
            required = ("value", "l0_units", "l2_units", "clause_ref",
                        "anomaly", "evidence", "result", "verified_by",
                        "verified_date")
            identity = ("conflict", entry.get("value"),
                        tuple(entry.get("l0_units") or []),
                        tuple(entry.get("l2_units") or []),
                        entry.get("clause_number"), entry.get("context"))
        else:
            errors.append("第 %d 条 entry kind 非法：%r" % (i, kind))
            continue
        for f in required:
            if entry.get(f) in (None, ""):
                errors.append("第 %d 条 entry 缺少字段 %s" % (i, f))
        # 类型校验：数值须为数字、单位须为字符串、单位列表须为列表；
        # 否则 token 比对可能把格式错误的条目误认为覆盖。
        if not isinstance(entry.get("value"), (int, float)) or isinstance(
                entry.get("value"), bool):
            errors.append("第 %d 条 entry value 须为数字" % i)
        if kind == "l2_unique_high_risk" and not isinstance(
                entry.get("unit"), str):
            errors.append("第 %d 条 entry unit 须为字符串" % i)
        if kind == "percent_permill_conflict" and not (
                isinstance(entry.get("l0_units"), list)
                and isinstance(entry.get("l2_units"), list)):
            errors.append("第 %d 条 entry l0_units/l2_units 须为列表" % i)
        if entry.get("clause_number") is not None and not isinstance(
                entry.get("clause_number"), str):
            errors.append("第 %d 条 entry clause_number 须为字符串或 null" % i)
        if entry.get("context") is not None and not isinstance(
                entry.get("context"), str):
            errors.append("第 %d 条 entry context 须为字符串或 null" % i)
        if entry.get("result") != "verified_correct":
            errors.append("第 %d 条 entry result 须为 verified_correct，"
                          "实为 %r" % (i, entry.get("result")))
        if identity in seen:
            errors.append("第 %d 条 entry 与前条重复（同一报警重复登记）" % i)
        seen.add(identity)
        if entry.get("entry_hash") != compute_entry_hash(entry, registry):
            errors.append("第 %d 条 entry entry_hash 不匹配（条目被改动过，"
                          "须重新核实签署）：token=%r"
                          % (i, entry.get("token", entry.get("value"))))
    return (entries if not errors else None), errors


def main(argv):
    strict = False
    exceptions_path = None
    args = argv[1:]
    while args and args[0].startswith("--"):
        flag = args.pop(0)
        if flag == "--strict":
            strict = True
        elif flag == "--exceptions" and args:
            exceptions_path = args.pop(0)
        else:
            print(USAGE, file=sys.stderr)
            return 2
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8", errors="replace") as f:
            l0 = f.read()
        with open(args[1], encoding="utf-8", errors="replace") as f:
            l2 = f.read()
    except OSError as e:
        print("读取文件失败：%s" % e, file=sys.stderr)
        return 1

    l0_norm = normalize_fullwidth(l0)  # v0.2.4：token 比对用归一化文本
    l2_norm = normalize_fullwidth(l2)
    l0_keys, l0_units, _ = collect_tokens(l0, l0_norm)
    l2_keys, l2_units, l2_occ = collect_tokens(l2, l2_norm)

    # （一）数值 token 统计
    print("（一）数值 token 统计")
    print("L0：共 %d 个不同数值 token，出现总次数 %d"
          % (len(l0_keys), sum(l0_units.values())))
    print("  按单位：%s"
          % ("、".join("%s %d 个" % kv for kv in l0_units.most_common())
             or "（无）"))
    print("L2：共 %d 个不同数值 token，出现总次数 %d"
          % (len(l2_keys), sum(l2_units.values())))
    print("  按单位：%s"
          % ("、".join("%s %d 个" % kv for kv in l2_units.most_common())
             or "（无）"))

    # （二）L2 有、L0 无的数值 token
    missing = l2_keys - l0_keys
    first_occ = {}
    occ_count = Counter()
    for lineno, line, key in l2_occ:
        occ_count[key] += 1
        if key not in first_occ:
            first_occ[key] = (lineno, line)
    print("（二）L2 有、L0 无的数值 token（疑似转录错误，请人工复核，不是定罪）")
    print("共 %d 个不同 token：" % len(missing))
    for key in sorted(missing,
                      key=lambda k: (first_occ[k][0], token_display(k))):
        lineno, line = first_occ[key]
        print("- %s：L2 第 %d 行出现 %d 次；行内容：%s"
              % (token_display(key), lineno, occ_count[key], excerpt(line)))

    # （三）% 与 ‰ 对比（归一化后计数：L0 的全角 ％计为 %）
    print("（三）%% 与 ‰ 对比")
    print("L0：字符 %% 出现 %d 次，字符 ‰ 出现 %d 次；token 计 %% %d 个、‰ %d 个"
          % (l0_norm.count("%"), l0_norm.count("‰"),
             l0_units.get("%", 0), l0_units.get("‰", 0)))
    print("L2：字符 %% 出现 %d 次，字符 ‰ 出现 %d 次；token 计 %% %d 个、‰ %d 个"
          % (l2_norm.count("%"), l2_norm.count("‰"),
             l2_units.get("%", 0), l2_units.get("‰", 0)))

    def permille_map(keys):
        m = {}
        for value, unit in keys:
            if unit in ("%", "‰"):
                m.setdefault(value, set()).add(unit)
        return m

    l0_pm = permille_map(l0_keys)
    l2_pm = permille_map(l2_keys)
    conflicts = []
    for value in sorted(set(l0_pm) & set(l2_pm)):
        if l0_pm[value] != l2_pm[value]:
            conflicts.append((value, l0_pm[value], l2_pm[value]))
    if conflicts:
        print("提醒：以下数值在两文件中的 %%/‰ 用法不一致，千分比/百分比混淆风险：")
        for value, u0, u2 in conflicts:
            print("- 数值 %s：L0 为 %s，L2 为 %s"
                  % (str(int(value)) if value == int(value) else str(value),
                     "、".join(sorted(u0)), "、".join(sorted(u2))))
    else:
        print("两文件共有的 %%/‰ 数值无用法冲突。")
    if l2_units.get("‰", 0) == 0 and l0_units.get("‰", 0) > 0:
        print("提醒：L0 含 ‰，L2 完全没有 ‰，注意 L2 是否把千分比误写为百分比。")

    # （四）L2 计数主张
    print("（四）L2 计数主张（×项/×类/×条/×种，供人工核对源枚举数量）")
    claims = []
    for lineno, line in enumerate(l2.splitlines(), 1):
        for m in COUNT_RE.finditer(line):
            if m.start() > 0 and (line[m.start() - 1].isdigit()
                                  or line[m.start() - 1] == "."):
                continue  # 数字为更长编号的尾部（如 3.0.14 中的 14），不是计数
            before = line[:m.start()].rstrip()
            if before.endswith("第"):
                continue  # “第 2 项”之类为条目引用，不是计数主张
            claims.append((lineno, m.group(0), line))
    print("共 %d 条：" % len(claims))
    for lineno, claim, line in claims:
        print("- 第 %d 行：%s；行内容：%s" % (lineno, claim, excerpt(line)))

    # （五）高危单位核对清单（v0.2.1 新增：Neon 评审发现 1）
    print("（五）高危单位核对清单（L2 中所有含高危单位 %/‰/m²/hm²/mm 的数值）")
    print("已知局限：本脚本无法发现同源 OCR 错误——若 L0 本身把 3‰ 错识为 "
          "3%，L2 忠实抄入后两者一致，脚本报 0 错误；以下清单须逐条目视原图核对。")
    risky = [(lineno, line, key) for lineno, line, key in l2_occ
             if key[1] in HIGH_RISK_UNITS]
    print("共 %d 条：" % len(risky))
    for lineno, line, key in risky:
        in_l0 = "L0 有相同 token" if key in l0_keys else "L0 无相同 token（须重点核对）"
        print("- %s：L2 第 %d 行；%s；行内容：%s"
              % (token_display(key), lineno, in_l0, excerpt(line)))

    if strict:
        def is_legit_conversion(key):
            """L2 独有 token 若为 L0 token 的 %/‰ 等值换算（3‰=0.3%），不算错。"""
            value, unit = key
            if unit == "%":
                return (value * 10, "‰") in l0_keys
            if unit == "‰":
                return (value / 10, "%") in l0_keys
            return False

        # 严格报警集（v0.2.3：拆为两类，以便例外登记逐条签收）：
        # (1) %/‰ 冲突（数值在两文件中的单位用法不一致）；
        # (2) L2 独有的高危单位数值（等值换算除外）。
        failing_unique = sorted(
            (key for key in missing
             if key[1] in HIGH_RISK_UNITS
             and not is_legit_conversion(key)),
            key=lambda k: (first_occ[k][0], token_display(k)))
        failing_conflicts = list(conflicts)
        if exceptions_path is None:
            strict_fail = bool(failing_conflicts) or bool(failing_unique)
            if strict_fail:
                print("严格模式：存在 %%/‰ 冲突或 L2 独有的高危单位数值，"
                      "退出码 1。")
                return 1
            print("严格模式：无 %%/‰ 冲突、无 L2 独有的高危单位数值，通过。")
            return 0

        # --exceptions：每条严格报警须有有效登记条目覆盖，否则仍失败。
        print("（六）例外登记核对（--exceptions %s）" % exceptions_path)
        entries, load_errors = load_exceptions(exceptions_path, args[0], l2)
        if load_errors:
            for e in load_errors:
                print("登记无效：%s" % e)
            print("严格模式：例外登记无效，退出码 1。")
            return 1
        print("登记有效：共 %d 条" % len(entries))
        l2_lines = l2.splitlines()

        def unique_covered(key):
            """L2 独有 token 报警：须有同 token 的登记条目，且 token 出现行
            满足该条目的条文号/上下文锚点。"""
            occ_lines = [l2_lines[ln - 1] for ln, _, k in l2_occ if k == key]
            for e in entries:
                if e.get("kind") != "l2_unique_high_risk":
                    continue
                try:
                    if token_key(str(e["value"]), e["unit"]) != key:
                        continue
                except (KeyError, TypeError, ValueError):
                    continue
                if any(entry_covers_line(e, ln) for ln in occ_lines):
                    return e
            return None

        def conflict_covered(value, u0, u2):
            """%/‰ 冲突报警：须有同数值、同双方单位的登记条目，且 L2 中
            该数值的 %/‰ 出现行满足条文号/上下文锚点。"""
            occ_lines = [line for ln, line, k in l2_occ
                         if k[0] == value and k[1] in ("%", "‰")]
            for e in entries:
                if e.get("kind") != "percent_permill_conflict":
                    continue
                if e.get("value") != value:
                    continue
                if (sorted(e.get("l0_units") or [])
                        != sorted(u0)
                        or sorted(e.get("l2_units") or [])
                        != sorted(u2)):
                    continue
                if any(entry_covers_line(e, ln) for ln in occ_lines):
                    return e
            return None

        uncovered = []
        used = set()
        for key in failing_unique:
            e = unique_covered(key)
            if e is None:
                uncovered.append("L2 独有高危数值 %s（L2 第 %d 行）未登记"
                                 % (token_display(key), first_occ[key][0]))
            else:
                used.add(id(e))
                print("- 已登记：%s（条目：%s，%s）"
                      % (token_display(key), e.get("clause_ref"),
                         e.get("evidence")))
        for value, u0, u2 in failing_conflicts:
            e = conflict_covered(value, u0, u2)
            if e is None:
                uncovered.append("%%/‰ 冲突：数值 %s（L0 为 %s，L2 为 %s）"
                                 "未登记"
                                 % (str(int(value))
                                    if value == int(value) else str(value),
                                    "、".join(sorted(u0)),
                                    "、".join(sorted(u2))))
            else:
                used.add(id(e))
                print("- 已登记：数值 %s 的 %%/‰ 冲突（条目：%s，%s）"
                      % (str(int(value))
                         if value == int(value) else str(value),
                         e.get("clause_ref"), e.get("evidence")))
        stale = [e for e in entries if id(e) not in used]
        for e in stale:
            print("提醒：登记条目未对应当前任何报警（过期条目）：%s"
                  % (e.get("token") if e.get("kind") == "l2_unique_high_risk"
                     else "数值 %s 的 %%/‰ 冲突" % e.get("value")))
        total = len(failing_unique) + len(failing_conflicts)
        if uncovered:
            for u in uncovered:
                print("未登记报警：%s" % u)
            print("严格模式：共 %d 个报警，其中 %d 个未登记，退出码 1。"
                  % (total, len(uncovered)))
            return 1
        print("严格模式：共 %d 个报警，全部已在例外登记中签收，通过。"
              % total)
        return 0
    if exceptions_path is not None:
        print("（例外登记仅在 --strict 下生效，本次未核对。）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
