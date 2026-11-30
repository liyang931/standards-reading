#!/usr/bin/env python3
"""条文覆盖检查：对比 L0 提取文本的条文清单与 L2 笔记的引用清单。

用法：
    python3 coverage_check.py <L0.txt> <L2.md>

输出：来源条文总数、L2 引用总数、未覆盖清单（每条一行）。
只做清单 diff，不判断遗漏是否有意。

层级规则：引用某条即视为覆盖其所属节与章（例如 §5.2.2 覆盖 5.2 与第 5 章）。
提取规则（确定性正则，无模型判断）：
- 章：第×章（中文或阿拉伯数字），以及独立成行的“N + 章名”行（如“1 总则”）；
- 节/条：三级编号如 5.2.2、10.0.1（全文任意位置，但后接单位字母时不算，
  如 0.2m、2.0m 不计入）；二级编号如 5.2 仅在行首且后接中文标题时计入，
  以避开小数（如 2.5、3.00 等表格数字）；
- 附录：附录 A、附录 B。

只用 Python 标准库。

v0.2.1 新增（Gemini Neon 评审发现 1、Grok 评审）：
- 条文号连续性校验：同一（章，节）内第三级编号跳号（如 5.2.1 直接到
  5.2.3）即报警“疑似漏项”——标准本身可能跳号，故只作警告，不定罪；
- 目次（TOC）核对（--headings 目次文件）：目次有、来源清单无的节
  （如 GB 50187 第 4 章整章）即 L0 提取漏整节；来源清单有、目次结构
  无的条文号（如 1.20.8）即疑似 OCR 数字粘连；
- --strict：来源清单本身存在连续性缺口或目次漏节时退出码 1。
  默认运行只报告不失败（L2 本就是选择性蒸馏，未覆盖≠错误）。

v0.2.2 新增（GB 50073-2013 盲测发现）：条文号归一化
（normalize_clause_numbers，提取前对文本做确定性折叠，不改动 L0 文件）。
pdftotext -layout 把条文号抽成间隔形（"3. 0. 1"、"1. o. 2"、"s. 2.10"、
"9. 5. S"），严格正则全部漏提——GB 50073 正文 148 个条文号中 107 个
（72%）仅以间隔形存在，导致 37 处跳号 + 2 处目次漏节全为假阳性。
归一化规则（证据：GB 50073 校准日志 §5，L0 行号为证）：
- 点号前后空白折叠（"3. 0. 1" → "3.0.1"）；行首二级编号间隔形
  （"4. 1 洁净厂房位置选择…"，L0 目次页）同样折叠；
- 条文号位置上的字母代数字：o/O → 0、s/S → 5（如 "9.5.2" 作
  "9. s. 2"、"5.2.10" 作 "s. 2.10"、"4.3.5" 作 "4. 3. S"）；
- 单例字形混淆："6几 7" → "6.1.7"（L0 行 881）、"6.6立" → "6.6.2"
  （L0 行 1003）、行首 ",. 2. 3" → "7.2.3"（L0 行 1058，"7" 错读为
  逗号，clauses_extract 生成时发现）；模式要求数字紧邻，日常用字
  （"几个"、"成立"）不触发；
- 章标题字间宽空格（"1 总 则"、"5 建 筑"、"9 电 气"）由
  CHAPTER_LINE_RE 容忍（标题仍限 2–8 字、行尾锚定）。
不处理：附录条文号（"A. 2. 2"、"C. o. 1"——提取规则本身只取附录字母，
两侧一致缺失，不影响 diff）；除上述三例外未见其他字形混淆。
归一化分隔空白只取横向空白（空格/制表/不换行空格），不用空白类转义：
空白类转义会跨行，把表格上下行的数字粘成假条文号（v0.2.2-dev 首版实测：
GB 50187 误增 "1.0.0"、"2.0.80.8" 等 11 条，已修正并回归）。

v0.2.7 新增（GB 50591-2010 盲测发现）：extract_source 的章标题行
上限 15（GB 50472 的 15 章）改为 30——17 章标准的第 16、17 章此前
被静默丢弃（clauses_extract 亦报第 16、17 章不在清单）；与
CHAPTER_RE 的 1<=n<=30 对齐。夹具 coverage_chapter17_* 证明。
v0.2.4 新增（GB 50472-2008 盲测缺陷 1、2，同族新一类）：
- 全角字形折叠：条文号间隔号 ．(U+FF0E) → "."，全角数字 ０-９
  (U+FF10–FF19) → 0-9。GB 50472 L0 全部条文号用全角点（411 行含 ．，
  0 个 §），不折叠则 extract_source 得 0 条条文；全角数字在三本已
  校准书 L0 中均为 0 处，属同族预防性折叠（夹具 coverage_fullwidth_*
  证明：全角点条文号通过、全角数字条文号通过、真缺口仍失败）。
- 章标题行正则放宽：编号后空格可选（"1总则"、"2术语"，L0 行 61、73）、
  标题放宽至 2–20 字（第 3 章 12 字 "电子产品生产环境设计要求"、
  第 7 章 11 字 "空气净化和空调通风设计"，L0 行 152、456）。行尾锚定
  不变：带标点或超长（>20 字）标题仍不计入（夹具证明）。
- 标题首字 guard（回归实测发现）：放宽后 GB 50187 L0 行 48
  "1 宜位于企业边缘的安全地带"（条文分项残行）误增第 1 章；
  章标题为名词性短语，首字禁为情态/动词字
  （宜/应/须/不/可/禁/当/得/勿/需/必），三本已校准书章标题首字
  均无命中。夹具以该行与 "9 应有适宜地形工程地质条件" 证明拒绝。
- 节标题行正则（CLAUSE2_LINE_RE）同族修复：v0.2.2 只容忍了章标题
  的字间宽空格，节标题仍要求标题前两字连续，漏掉宽空格节标题
  （GB 50472 第 7.6 节 "排 烟"、8.2 "给 水"、8.3 "排 水"、8.4 "雨 水"、
  12.1 "配 电"、12.2 "照 明"、12.5 "接 地"，L0 行 599、647、663、674、
  918、944、1031——7 节占目次 48 节的 15%，此前被三级条文号的前缀
  携带掩盖，目次核对报 0 漏节而清单仍缺 7 节）。现容忍标题字间宽空格，
  与章标题规则对齐；夹具 coverage_fullwidth_* 以 "7．6 排 烟" 证明。
"""

import re
import sys

USAGE = ("用法：python3 coverage_check.py [--strict] [--headings 目次.md] "
         "<L0.txt> <L2.md>")

CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10, "零": 0}


def cn_to_int(s):
    """中文数字转整数（支持一～九十九，如 十一、二十、三、十）。"""
    if s.isdigit():
        return int(s)
    if s == "十":
        return 10
    if "十" in s:
        before, _, after = s.partition("十")
        total = (CN_NUM.get(before, 1) if before else 1) * 10
        if after:
            total += CN_NUM.get(after, 0)
        return total
    return CN_NUM.get(s, 0)


CHAPTER_RE = re.compile(r"第\s*([一二三四五六七八九十\d]+)\s*章")
# 章标题行：标题字间允许宽空格（如 "1 总 则"、"5 建 筑"、"9 电 气"），
# 编号后空格可选（"1总则"、"2术语"，GB 50472 L0 行 61、73），
# 标题放宽至 2–20 个汉字（第 3 章 12 字、第 7 章 11 字，GB 50472
# L0 行 152、456；v0.2.2 限 2–8 字漏章）；行尾锚定不变，带标点
# 或超长（>20 字）的行仍不计入（夹具 coverage_fullwidth_* 证明）。
# 标题首字禁为情态/动词字（宜/应/须/不/可/禁/当/得/勿/需/必）：
# 章标题为名词性短语，条文内编号分项以情态动词开头
# （GB 50187 L0 行 48 "1 宜位于企业边缘的安全地带" 为条文分项残行，
# 非章标题；无此 guard 时误增第 1 章，回归实测为证）。
# GB 章标题首字无一属此表（GB 50472 15 章、GB 50073 9 章、GB 50187
# 已定位 7 章均核对无命中）。
CHAPTER_LINE_RE = re.compile(
    r"^\s*(\d{1,2})\s*(?![宜应须不可禁当得勿需必])"
    r"((?:[\u4e00-\u9fff]\s*){2,20})$")
APPENDIX_RE = re.compile(r"附录\s*([A-Z])")
# 三级及以上编号：后接空白、标点、条/节/款、括号或行尾；后接单位字母时不算。
# v0.2.5（GB 50187 盲测后清理）：后接汉字亦可——OCR 常把条文号与正文
# 粘连（"3.0.3厂址选择…"），无空格；后接 "/" 亦可（"5.3.3/氧…"，斜杠为
# 空格的 OCR 误读）。数字后接拉丁字母仍不算（单位/型号）。
CLAUSE3_RE = re.compile(
    r"(?<![\d.])(\d{1,2}\.\d{1,2}(?:\.\d{1,2}){1,2})(?![\d.])"
    r"(?=[\s，。；：、）】」』（）()条节款—/／\u4e00-\u9fff-]|$)"
)
# 二级编号：仅行首且后接至少两个中文字符的标题。
# 标题字间允许宽空格（如 "7.6 排 烟"、"8.2 给 水"，v0.2.4；
# 旧正则要求标题前两字连续，宽空格节标题漏提）。
# v0.2.5（GB 50187 清理）：编号与标题可粘连（"9.1一般规定"、"6.4道路"，
# OCR 丢空格），故标题前空白 \s+ 放宽为 \s*；但须防表格数字碎片（附录 B
# 表 B.0.14 "给水管 / 1.5 / 不限" 断行成 "1.5不限"），故标题首字禁 "不"
# （否定词，真实节标题不以否定词开头；与 CHAPTER_LINE_RE 首字禁情态/
# 动词字同例）。仍要求标题 ≥2 字（"1.5米" 之类单字量词不成节）。
CLAUSE2_LINE_RE = re.compile(
    r"^\s*(\d{1,2})\.(\d{1,2})(?![\d.])(?=\s*(?![不])(?:[\u4e00-\u9fff]\s*){2})"
)
SECTION_RE = re.compile(r"§\s*(\d{1,2}(?:\.\d{1,2}){1,3})")


# ---- v0.2.2：条文号归一化（见模块 docstring）----
# ---- v0.2.4：全角字形折叠（GB 50472 盲测缺陷 1，见模块 docstring）----
# 全角间隔号 ．(U+FF0E) → "."；全角数字 ０-９(U+FF10–FF19) → 0-9。
# 折叠在间隔形处理之前：全角点条文号（"15．3．4"）先变半角点，
# 再由既有规则处理；全角数字条文号（"４．１．１"）同理。
_FULLWIDTH_DIGITS = str.maketrans(
    {chr(0xFF10 + i): str(i) for i in range(10)})
# 条文号位置上的字母代数字（pdftotext 错读）：o/O → 0，s/S → 5。
_LETTER_DIGIT = {"o": "0", "O": "0", "s": "5", "S": "5"}


def _group_to_digits(g):
    if len(g) == 1 and g in _LETTER_DIGIT:
        return _LETTER_DIGIT[g]
    return g


_GROUP = r"(?:\d{1,2}|[oOsS])"
# （分隔空白只取横向空白 [ \t\xa0]，不得用 \s：\s 会跨行，把表格中
# 上下行的数字粘成假条文号，如 "1.2" 行尾 + "1.0" 行首粘成 "1.1.2"。）
_GROUP = r"(?:\d{1,2}|[oOsS])"
# 三级及以上间隔形条文号：组间点号前后允许空白，
# 如 "3. 0. 1"、"1. o. 2"、"s. 2.10"、"9. 5. S"
_CLAUSE_SPACED_RE = re.compile(
    r"(?<![\d.])(" + _GROUP + r")[ \t\xa0]*\.[ \t\xa0]*(" + _GROUP
    + r")[ \t\xa0]*\.[ \t\xa0]*(" + _GROUP + r")"
    r"(?:[ \t\xa0]*\.[ \t\xa0]*(" + _GROUP + r"))?(?![\d.])"
)
# 行首二级间隔形：仅后接中文标题时，如 "4. 1 洁净厂房位置选择…"
_CLAUSE2_SPACED_RE = re.compile(
    r"(?m)^([ \t]*)(" + _GROUP + r")[ \t\xa0]*\.[ \t\xa0]*(" + _GROUP
    + r")(?=[ \t\xa0]+[\u4e00-\u9fff])"
)
# 单例字形混淆（GB 50073 校准日志 §5）：几 = ".1."，立 = ".2"
_JI_RE = re.compile(r"(?<![\d.])(\d)几[ \t\xa0]*(\d)(?![\d.])")
_LI_RE = re.compile(r"(\d{1,2}\.\d{1,2})立(?![\d.])")
# 单例字形混淆之三（clauses_extract 生成时发现，L0 行 1058）：
# 行首 "7" 错读为逗号，",. 2. 3" 即 7.2.3。行首逗号在正文中
# 不可能出现，模式锚定行首且后接空白，误触发面为零。
_COMMA73_RE = re.compile(r"(?m)^,\.[ \t\xa0]*2\.[ \t\xa0]*3(?=[ \t\xa0])")


def normalize_clause_numbers(text):
    """归一化条文号间隔形（确定性折叠，仅用于提取，不改动原文）。

    只折叠条文号形状的数字串：三级及以上点号组、行首后接中文标题的
    二级编号、三处单例字形混淆。普通小数（如 "2. 0m"、"0. 3µm"、
    "40.62%"）只有两级且后不接中文标题，不受影响。
    v0.2.4：先折叠全角间隔号与全角数字（"15．3．4" → "15.3.4"、
    "４．１．１" → "4.1.1"），再走既有规则。
    """
    text = text.translate(_FULLWIDTH_DIGITS).replace("\uff0e", ".")
    text = _JI_RE.sub(lambda m: "%s.1.%s" % (m.group(1), m.group(2)), text)
    text = _LI_RE.sub(lambda m: "%s.2" % m.group(1), text)
    text = _COMMA73_RE.sub("7.2.3", text)

    def _join(m):
        parts = [_group_to_digits(m.group(i)) for i in (1, 2, 3)]
        if m.group(4) is not None:
            parts.append(_group_to_digits(m.group(4)))
        return ".".join(parts)

    text = _CLAUSE_SPACED_RE.sub(_join, text)
    text = _CLAUSE2_SPACED_RE.sub(
        lambda m: "%s%s.%s" % (m.group(1), _group_to_digits(m.group(2)),
                               _group_to_digits(m.group(3))),
        text)
    return text


def parse_clause(s):
    return tuple(int(x) for x in s.split("."))


def no_leading_zero(num_str):
    """拒绝带前导零的组（如表格粘连 '2.01.5' 中的 '01'）。

    真实条文号的组从无前导零（"3.0.1" 的 "0" 为单零，合法）；
    OCR 表格常把相邻单元格数值粘连（"2.0"+"1.5" → "2.01.5"），
    int() 会把 "01" 读作 1 而误建成假条文号（GB 50187：1.1.0、
    1.1.1.2、2.1.0、2.1.5、3.2.0 皆由此来；v0.2.5）。
    """
    return all(len(g) == 1 or not g.startswith("0")
               for g in num_str.split("."))


def plausible_clause(parts):
    """条文编号合理性检查：排除 OCR 表格数字粘连产生的假编号。
    章号不为 0；节号不大于 20；四级编号的第三级不为 0。"""
    if parts[0] == 0:
        return False
    if len(parts) >= 2 and parts[1] > 20:
        return False
    if len(parts) == 4 and parts[2] == 0:
        return False
    return True


def clause_display(parts):
    return ".".join(str(x) for x in parts)


def display(item):
    kind, val = item
    if kind == "章":
        return "第%d章" % val
    if kind == "条":
        return clause_display(val)
    return "附录 %s" % val


def sort_key(item):
    kind, val = item
    if kind == "章":
        return (0, val, "")
    if kind == "条":
        return (1, val, "")
    return (2, 0, val)


def extract_source(text):
    """从 L0 提取来源清单，返回 set of (kind, value)。"""
    text = normalize_clause_numbers(text)
    items = set()
    for m in CHAPTER_RE.finditer(text):
        n = cn_to_int(m.group(1))
        if 1 <= n <= 30:
            items.add(("章", n))
    for m in APPENDIX_RE.finditer(text):
        items.add(("附录", m.group(1)))
    for m in CLAUSE3_RE.finditer(text):
        parts = parse_clause(m.group(1))
        if plausible_clause(parts) and no_leading_zero(m.group(1)):
            items.add(("条", parts))
    for line in text.splitlines():
        m = CHAPTER_LINE_RE.match(line)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 30:
                items.add(("章", n))
            continue
        m = CLAUSE2_LINE_RE.match(line)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a >= 1 and b >= 1:
                items.add(("条", (a, b)))
    return items


def extract_covered(text):
    """从 L2 提取直接引用清单，返回 set of (kind, value)。"""
    text = normalize_clause_numbers(text)
    items = set()
    for m in CHAPTER_RE.finditer(text):
        n = cn_to_int(m.group(1))
        if 1 <= n <= 30:
            items.add(("章", n))
    for m in APPENDIX_RE.finditer(text):
        items.add(("附录", m.group(1)))
    for m in SECTION_RE.finditer(text):
        parts = parse_clause(m.group(1))
        if plausible_clause(parts) and no_leading_zero(m.group(1)):
            items.add(("条", parts))
    for m in CLAUSE3_RE.finditer(text):
        parts = parse_clause(m.group(1))
        if plausible_clause(parts) and no_leading_zero(m.group(1)):
            items.add(("条", parts))
    return items


def expand_covered(covered):
    """层级展开：引用某条即覆盖其所属节与章。"""
    expanded = set(covered)
    for kind, val in covered:
        if kind == "条":
            if len(val) >= 2:
                expanded.add(("条", val[:2]))
            expanded.add(("章", val[0]))
    return expanded


def count_by_kind(items):
    chapters = sum(1 for k, _ in items if k == "章")
    clauses = sum(1 for k, _ in items if k == "条")
    appendices = sum(1 for k, _ in items if k == "附录")
    return chapters, clauses, appendices


def parse_headings(text):
    """解析目次文件，返回 (chapters:set, sections:set of (章, 节))。"""
    chapters, sections = set(), set()
    for line in text.splitlines():
        m = re.match(r"\s*-\s*(\d{1,2})\.(\d{1,2})\s", line)
        if m:
            sections.add((int(m.group(1)), int(m.group(2))))
            continue
        m = re.match(r"\s*-\s*(\d{1,2})\s+[\u4e00-\u9fff]", line)
        if m:
            chapters.add(int(m.group(1)))
    return chapters, sections


def continuity_gaps(source):
    """同一（章，节）内第三级编号的跳号。返回 [(前缀, 缺失编号), ...]。"""
    by_prefix = {}
    for kind, val in source:
        if kind == "条" and len(val) == 3:
            by_prefix.setdefault(val[:2], set()).add(val[2])
    gaps = []
    for prefix in sorted(by_prefix):
        nums = sorted(by_prefix[prefix])
        for a, b in zip(nums, nums[1:]):
            for missing in range(a + 1, b):
                gaps.append((prefix, missing))
    return gaps


def main(argv):
    strict = False
    headings_path = None
    args = argv[1:]
    while args and args[0].startswith("--"):
        flag = args.pop(0)
        if flag == "--strict":
            strict = True
        elif flag == "--headings" and args:
            headings_path = args.pop(0)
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
    headings = None
    if headings_path:
        try:
            with open(headings_path, encoding="utf-8", errors="replace") as f:
                headings = parse_headings(normalize_clause_numbers(f.read()))
        except OSError as e:
            print("读取目次文件失败：%s" % e, file=sys.stderr)
            return 1

    source = extract_source(l0)
    covered_direct = extract_covered(l2)
    covered = expand_covered(covered_direct)
    uncovered = source - covered
    extra = covered_direct - source

    sc, sb, sa = count_by_kind(source)
    print("来源清单（L0）：共 %d 条，其中章 %d 条、节/条 %d 条、附录 %d 条"
          % (len(source), sc, sb, sa))
    print("引用清单（L2）：直接引用 %d 条；计入层级覆盖后 %d 条"
          % (len(covered_direct), len(covered)))
    print("未覆盖清单（共 %d 条）：%s"
          % (len(uncovered),
             "（无）" if not uncovered else ""))
    for item in sorted(uncovered, key=sort_key):
        print(display(item))
    print("备注：L2 引用中不在来源清单的有 %d 条（可能为引用其他文件，"
          "或 L0 未提取到）：%s"
          % (len(extra), "（无）" if not extra else ""))
    for item in sorted(extra, key=sort_key)[:30]:
        print("  " + display(item))
    if len(extra) > 30:
        print("  ……（仅列前 30 条）")

    # （五）条文号连续性校验（v0.2.1 新增）
    gaps = continuity_gaps(source)
    print("（五）来源清单条文号连续性：共 %d 处跳号（疑似漏项，标准本身可能"
          "跳号，须核对原书）" % len(gaps))
    for prefix, missing in gaps:
        print("- %s 缺 %s" % (".".join(str(x) for x in prefix),
                              ".".join(str(x) for x in prefix) + "." + str(missing)))

    # （六）目次核对（v0.2.1 新增，需 --headings）
    folding = []
    garbage = []
    if headings is not None:
        toc_chapters, toc_sections = headings
        # 目次有、来源清单无的节：L0 提取漏整节
        for sec in sorted(toc_sections):
            has = any(kind == "条" and len(val) >= 2 and val[:2] == sec
                      for kind, val in source)
            if not has:
                folding.append(sec)
        print("（六）目次核对：目次有、来源清单无的节（疑似 L0 提取漏整节）"
              "共 %d 个" % len(folding))
        for sec in folding:
            print("- 第 %d.%d 节" % sec)
        # 来源清单有、目次结构无的条文号：疑似 OCR 数字粘连
        for kind, val in sorted(source, key=sort_key):
            if kind != "条" or len(val) < 2:
                continue
            prefix = val[:2]
            if prefix[1] == 0:
                continue  # （章，0）为通则类编号，目次不单列
            if prefix not in toc_sections:
                garbage.append(val)
        print("来源清单有、目次结构无的条文号（疑似 OCR 数字粘连）共 %d 个"
              % len(garbage))
        for val in garbage:
            print("- %s" % clause_display(val))
    else:
        print("（六）目次核对：未提供 --headings，跳过。")

    if strict and (gaps or folding):
        print("严格模式：来源清单存在跳号或目次漏节，退出码 1。")
        return 1
    if strict:
        print("严格模式：来源清单无跳号、无目次漏节，通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
