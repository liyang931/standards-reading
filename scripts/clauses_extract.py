#!/usr/bin/env python3
"""clauses_extract.py — 从冻结版 L0 生成 clauses.jsonl（一条文一记录）。

用法：
    python3 clauses_extract.py --l0 <L0.txt> --page-map <map.json>
        --standard-id <GB xxxxx-yyyy> --source-pdf <STD.pdf>
        --out <clauses.jsonl>

    python3 clauses_extract.py --l0 <patched-L0.txt>
        --page-assign <page-assign.json> --body-from-line 300
        --standard-id <GB xxxxx-yyyy> --source-pdf <STD.pdf>
        --out <clauses.jsonl>

--page-assign 模式（v0.2.5，GB 50187）：L0 无换页符、页码无法由 \\f
推导时使用。范围文件 {"ranges": [{"from_line","to_line","pdf_page",
"printed_page","source"}]}，行号为补丁后 L0 的全局行号（1 起）。
记录页码取包含其首行（条文号行）的范围；多范围重叠时取最短者，
同长取 source "patch"（补录行最精确）。首行不在任何范围内时，
pdf_page/printed_page 为 null（记录照常生成，页码缺失是 L0 缺陷
信号，不得静默忽略）。此模式下 --body-from-line 为行号（默认 1），
--page-map 不需要；补丁标记行 "<!-- GB50187-L0-patch: … -->" 不计入
记录正文。默认模式（\\f 分页 + --page-map）行为不变。

输出每行一个 JSON 对象：
    standard_id / clause_id / kind（chapter|clause|appendix）/
    pdf_page（文件页）/ printed_page（印刷页，无编号页为 null）/
    source_hash（源 PDF SHA256）/ text（该条文在 L0 中的原文，未归一化）

条文定位：按行扫描冻结版 L0（pdftotext 输出以换页符 \\f 分页）。
条文号以 coverage_check.normalize_clause_numbers 归一化后判定，
text 取归一化前的原文。行首判定与 coverage_check 的提取规则一致：
三级条文号须在行首且后接中文；二级编号须在行首且后接中文标题；
章标题为“第×章”或行首“N + 章名”；附录为“附录 X”。
只扫描正文起始页及之后（--body-from，默认 11），目次页不参与定位，
同一条文号只保留正文中的首次出现。
页码映射由 --page-map 给出：{"rules": [{"file_from": 11, "file_from": 11,
"file_to": 55, "offset": 10}, {"file_from": 57, "file_to": 57,
"printed": 49}, ...]}，printed = file_page - offset；未命中规则的
文件页 printed_page 为 null。
退出码：0 = 生成成功；2 = 参数或输入错误；1 = 清单比对发现
coverage_check 来源清单中有条文在正文中定位不到（列出缺失项，
仍生成文件——缺失本身是 L0 缺陷信号，不得静默忽略）。

只用 Python 标准库。
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coverage_check import (  # noqa: E402
    CHAPTER_LINE_RE,
    APPENDIX_RE,
    clause_display,
    extract_source,
    no_leading_zero,
    normalize_clause_numbers,
    sort_key,
)

# v0.2.5（GB 50187 盲测后清理）：编号后可直接粘连汉字（"3.0.3厂址选择…"）
# 或斜杠（"5.3.3/氧…"）；仍要求其后有实质字符（\s+\S 或汉字或斜杠），
# 避免把表格里的孤立数字串当条文首行。门控在清单侧（不在清单内不建记录）。
CLAUSE3_LINE_RE = re.compile(
    r"^\s*(\d{1,2}\.\d{1,2}\.\d{1,2})(?=\s+\S|[\u4e00-\u9fff/／])")
# 条文号独占一行（"4.1.2" 后无正文，正文在下行；GB 50472 L0 常见版式，
# v0.2.4）：独占一行的条文号即该条之首，正文由主循环续行累积。
# 112 条（占缺失 135 条的大多数）属此形。清单门控（不在清单内的命中
# 只警告、不建记录）防止把页码/编号类行误认为条文。
_CLAUSE3_ALONE_RE = re.compile(r"^\s*(\d{1,2}\.\d{1,2}\.\d{1,2})\s*$")
# 二级节标题：去空白后须为“编号 + 2 个以上汉字 + 行尾”。
# 正文节标题常为宽空格排版（"7.2   给   水"、"9.2    照   明"），
# coverage_check 的 CLAUSE2_LINE_RE 要求标题连续两字，会漏提；
# 此处去空白后判定，并以来源清单作门控（见 main），不发明编号。
# v0.2.7（GB 50591）：标题中可含拉丁字母/括号（如 "14.4 防静电聚氯乙烯
# (PVC)地板"），首字须为汉字、末字须为汉字；"1.5不限" 仍由清单侧
# CLAUSE2_LINE_RE 的首字禁 "不" 挡下（不在清单内不建记录）。
CLAUSE2_STRIPPED_RE = re.compile(
    r"^(\d{1,2})\.(\d{1,2})[\u4e00-\u9fff](?:[\u4e00-\u9fff、，,：；·—A-Za-z0-9()（）]*[\u4e00-\u9fff])?$")
# 节标题断行：标题首字独占一行（"5.1    一" / 下行 "般规定"），
# 判定见 main() 的 peek 逻辑。
CLAUSE2_SINGLE_RE = re.compile(r"^\s*(\d{1,2})\.(\d{1,2})\s+[\u4e00-\u9fff]\s*$")
CHAPTER_CN_RE = re.compile(r"第([一二三四五六七八九十]+)章")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_page_map(path):
    data = json.loads(open(path, encoding="utf-8").read())
    rules = []
    for r in data["rules"]:
        if "printed" in r:
            rules.append((r["file_from"], r["file_to"], None, r["printed"]))
        else:
            rules.append((r["file_from"], r["file_to"], r["offset"], None))
    return rules


def printed_page_for(file_page, rules):
    for f_from, f_to, offset, printed in rules:
        if f_from <= file_page <= f_to:
            return printed if printed is not None else file_page - offset
    return None


# 补丁标记行（l0_apply_patch.py 插入，行尾跟随补录条文）：元数据，
# 不属于规范正文，--page-assign 模式下不计入记录 text。
PATCH_MARKER_RE = re.compile(r"^<!-- GB50187-L0-patch: .* -->$")


def load_page_assign(path):
    data = json.loads(open(path, encoding="utf-8").read())
    ranges = []
    for r in data["ranges"]:
        ranges.append((r["from_line"], r["to_line"], r["pdf_page"],
                       r.get("printed_page"), r.get("source", "")))
    return ranges


def page_for_line(lineno, ranges):
    """取包含 lineno 的范围；重叠时取最短者，同长取 source "patch"。"""
    best = None
    for a, b, pdf, printed, source in ranges:
        if a <= lineno <= b:
            span = b - a
            key = (span, 0 if source == "patch" else 1)
            if best is None or key < best[0]:
                best = (key, pdf, printed)
    return (best[1], best[2]) if best else (None, None)


def heading_on_line(raw_line):
    """归一化后判定行首条文。返回 (kind, value) 或 None。

    三级条文：行首编号 + 任意非空字符（标题可以拉丁字母开头，
    如 "2.0.43 M描述符"、"2.0.42 U描述符"）；条文号独占一行时
    （编号后无正文，正文在下行，v0.2.4），该行亦为条文之首。
    二级节：去空白后编号 + 2 个以上汉字 + 行尾（容忍宽空格标题）。
    章 / 附录沿用 coverage_check 的行规则。
    """
    line = normalize_clause_numbers(raw_line)
    m = CLAUSE3_LINE_RE.match(line)
    if m and no_leading_zero(m.group(1)):
        return ("条", tuple(int(x) for x in m.group(1).split(".")))
    m = _CLAUSE3_ALONE_RE.match(line)
    if m and no_leading_zero(m.group(1)):
        return ("条", tuple(int(x) for x in m.group(1).split(".")))
    stripped = re.sub(r"\s+", "", line)
    m = CLAUSE2_STRIPPED_RE.match(stripped)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if a >= 1 and b >= 1:
            return ("条", (a, b))
    m = CHAPTER_LINE_RE.match(line)
    if m:
        # v0.2.7（GB 50591 盲测缺陷 3）：表格行会粘连成章标题形
        # （"17 表面洁净度级别 必要时测 不测" 去空白后 13 字），且先于
        # 真正章标题出现——first-wins 会把章记录钉在表行页上（第 17 章
        # 本应钉文件 p.98，却被钉到表行所在文件 p.86）。实测四本书章
        # 标题 ≤9 字，>11 字者视为表行粘连、不认；真标题若 >11 字，
        # 清单比对会 loud 报错（missing），不静默丢。
        title = re.sub(r"\s+", "", m.group(2))
        if len(title) <= 11:
            return ("章", int(m.group(1)))
    m = CHAPTER_CN_RE.search(line)
    if m and line.strip().startswith("第"):
        from coverage_check import cn_to_int
        return ("章", cn_to_int(m.group(1)))
    m = APPENDIX_RE.search(line)
    if m and line.strip().startswith("附录"):
        return ("附录", m.group(1))
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="从冻结版 L0 生成 clauses.jsonl")
    ap.add_argument("--l0", required=True)
    ap.add_argument("--page-map", required=False,
                    help="默认模式必需；--page-assign 模式不需要")
    ap.add_argument("--page-assign", required=False,
                    help="页码指派范围 JSON（无换页符的 L0 用）")
    ap.add_argument("--standard-id", required=True)
    ap.add_argument("--source-pdf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--body-from", type=int, default=11,
                    help="默认模式：正文起始文件页（之前只作目次，不定位）")
    ap.add_argument("--body-from-line", type=int, default=None,
                    help="--page-assign 模式：正文起始行号（默认 1）")
    args = ap.parse_args(argv)

    if args.page_assign:
        if args.page_map:
            ap.error("--page-assign 与 --page-map 二选一")
    elif not args.page_map:
        ap.error("默认模式需要 --page-map（或用 --page-assign）")

    text = open(args.l0, encoding="utf-8").read()
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    rules = load_page_map(args.page_map) if args.page_map else None
    assign = load_page_assign(args.page_assign) if args.page_assign else None
    source_hash = sha256_of(args.source_pdf)
    # 来源清单先行：本脚本只定位清单内条文，不发明编号；
    # 行首命中但不在清单内的，记警告、不建记录（多为表格数字）。
    manifest = extract_source(text)
    not_in_manifest = []

    # 按行扫描：(kind, value) -> {pdf_page, lines:[raw lines]}
    records = {}
    order = []
    current = None
    if assign is not None:
        # --page-assign 模式：全局行号（1 起），无换页符亦可用；
        # --body-from-line 为行号。
        body_from_line = args.body_from_line if args.body_from_line else 1
        flat = [(ln, raw) for ln, raw in
                enumerate(text.splitlines(), start=1) if ln >= body_from_line]
    else:
        flat = [(pno, raw) for pno, page in enumerate(pages, start=1)
                for raw in page.splitlines()]
    for idx, (pno, raw) in enumerate(flat):
        if assign is None and pno < args.body_from:
            continue
        hit = heading_on_line(raw)
        if hit is None:
            # 节标题断行：编号 + 首字独占一行，下行是标题余字
            # （"5.1    一" / "般规定"）；下行须为 1–8 个汉字且无编号。
            m = CLAUSE2_SINGLE_RE.match(normalize_clause_numbers(raw))
            if m and idx + 1 < len(flat):
                nxt = flat[idx + 1][1].strip()
                if re.fullmatch(r"[\u4e00-\u9fff]{1,8}", nxt):
                    a, b = int(m.group(1)), int(m.group(2))
                    if a >= 1 and b >= 1:
                        hit = ("条", (a, b))
        if hit is not None:
            if hit not in manifest:
                not_in_manifest.append((pno, hit))
                continue
            key = hit
            if key not in records:
                if assign is not None:
                    pdf, printed = page_for_line(pno, assign)
                    records[key] = {"pdf_page": pdf,
                                    "printed_page": printed, "lines": []}
                else:
                    records[key] = {"pdf_page": pno, "lines": []}
                order.append(key)
            current = key
        if current is not None:
            if assign is not None and PATCH_MARKER_RE.match(raw.strip()):
                continue  # 补丁标记行不计入记录正文
            records[current]["lines"].append(raw)
    # kind/编号显示
    out = []
    for key in sorted(order, key=sort_key):
        kind, val = key
        if kind == "章":
            clause_id = "第%d章" % val
            k = "chapter"
        elif kind == "附录":
            clause_id = "附录 %s" % val
            k = "appendix"
        else:
            clause_id = clause_display(val)
            k = "clause"
        rec = records[key]
        txt = "\n".join(rec["lines"]).strip("\n")
        if assign is not None:
            pdf_page, printed_page = rec["pdf_page"], rec["printed_page"]
        else:
            pdf_page = rec["pdf_page"]
            printed_page = printed_page_for(rec["pdf_page"], rules)
        out.append({
            "standard_id": args.standard_id,
            "clause_id": clause_id,
            "kind": k,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "source_hash": source_hash,
            "text": txt,
        })
    with open(args.out, "w", encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")

    # 清单比对：coverage_check 来源清单 vs 本脚本定位结果
    found = set(records.keys())
    missing = sorted(manifest - found, key=sort_key)
    print("records: %d (chapter %d, clause %d, appendix %d)" % (
        len(out),
        sum(1 for o in out if o["kind"] == "chapter"),
        sum(1 for o in out if o["kind"] == "clause"),
        sum(1 for o in out if o["kind"] == "appendix")))
    print("manifest: %d, located: %d, missing: %d" % (
        len(manifest), len(found), len(missing)))
    if not_in_manifest:
        print("warning: %d line-start hit(s) not in manifest (ignored):" % (
            len(not_in_manifest)))
        for pno, (kind, val) in sorted(set(not_in_manifest)):
            loc = ("line %d" % pno) if assign is not None else ("file p.%d" % pno)
            if kind == "章":
                print("  %s 第%d章" % (loc, val))
            elif kind == "附录":
                print("  %s 附录 %s" % (loc, val))
            else:
                print("  %s %s" % (loc, clause_display(val)))
    if missing:
        print("missing from body (manifest-only):")
        for kind, val in missing:
            if kind == "章":
                print("  第%d章" % val)
            elif kind == "附录":
                print("  附录 %s" % val)
            else:
                print("  " + clause_display(val))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
