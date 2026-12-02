#!/usr/bin/env python3
"""claims_check.py — claims.jsonl 门禁（v1.1，首版）。

检查：
  1. 每行合法 JSON，一行一记录；
  2. 必填字段齐全（按 kind 区分 value / resolution）；
  3. 有本地源 PDF 的 value 记录：文件存在、SHA256 与 source_hash 一致、
     原文摘录（text）经归一化后出现在所引文件页文本中；
  4. 无 PDF 的记录（仅核全文页）：须有 evidence_url，跳过文本核对并明示；
  5. resolution 记录引用的 claim_id 全部存在。

归一化（与技能 v0.2.2 条文号归一化同族）：去空白、全角点 ．→.、
全角数字→半角、数字间的 o/O→0。只用于比对，不改写原文。

用法：python3 claims_check.py [--claims PATH] [--pdf-dir DIR]
默认 claims 为 reading-vault/02_Wiki/cross-book/claims.jsonl，
PDF 在 workspace/downloads/standards-index/。
退出码：0 内容检查无失败且无跳过项；1 任一失败或跳过（默认）。\n--diagnostic 仅用于结构诊断，允许显式跳过，不能作为权威发布依据。
"""

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
DEFAULT_CLAIMS = HOME / "workspace/reading-vault/02_Wiki/cross-book/claims.jsonl"
DEFAULT_PDF_DIR = HOME / "workspace/downloads/standards-index"

FULLWIDTH_DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")


def normalize(s: str) -> str:
    s = s.translate(FULLWIDTH_DIGITS)
    s = s.replace("．", ".")
    s = re.sub(r"\s+", "", s)
    # o/O 视为 0 的 OCR 误识：数字间的 o（如 1o.5），或独立的 o + 小数（如 o.15）
    s = re.sub(r"(?<=[0-9.])[oO](?=[0-9.])", "0", s)
    s = re.sub(r"(?<![0-9A-Za-z])[oO](?=\.[0-9])", "0", s)
    return s


VALUE_REQUIRED = [
    "claim_id", "topic", "kind", "standard_id", "clause_id", "quantity",
    "value", "operator", "modality", "modality_level", "scope", "text",
    "printed_page", "evidence_confidence", "status", "verified_at",
]
RESOLUTION_REQUIRED = [
    "claim_id", "topic", "kind", "quantity", "value", "operator",
    "modality", "modality_level", "scope", "text", "basis", "applies",
    "references", "evidence_confidence", "status", "verified_at",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pdf_page_text(pdf: Path, page: int) -> str:
    r = subprocess.run(
        ["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(pdf), "-"],
        capture_output=True, text=True, errors="replace",
    )
    if r.returncode != 0:
        raise RuntimeError(f"pdftotext failed for {pdf} p.{page}: {r.stderr[:200]}")
    return r.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", default=str(DEFAULT_CLAIMS))
    ap.add_argument("--pdf-dir", default=str(DEFAULT_PDF_DIR))
    ap.add_argument("--diagnostic", action="store_true", help="仅诊断；不允许将结果用作权威发布")
    args = ap.parse_args()

    claims_path = Path(args.claims)
    pdf_dir = Path(args.pdf_dir)
    lines = claims_path.read_text(encoding="utf-8").splitlines()
    records = []
    failures, skips = [], []
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if not isinstance(rec, dict):
                failures.append(f"L{i}: 记录必须为 JSON 对象")
                continue
            records.append((i, rec))
        except json.JSONDecodeError as e:
            failures.append(f"L{i}: JSON 解析失败：{e}")

    if not records:
        failures.append('没有任何主张记录')
    ids = set()
    by_id = {}
    for i, rec in records:
        kind = rec.get("kind")
        required = VALUE_REQUIRED if kind == "value" else (
            RESOLUTION_REQUIRED if kind == "resolution" else None)
        if required is None:
            failures.append(f"L{i}: 未知 kind={kind!r}")
            continue
        missing = [f for f in required if f not in rec or rec[f] in (None, "")]
        if missing:
            failures.append(f"L{i} {rec.get('claim_id')}: 缺字段 {missing}")
        if rec.get("modality_level") not in ("应", "宜"):
            failures.append(f"L{i} {rec.get('claim_id')}: modality_level 非 应/宜")
        value = rec.get("value")
        if type(value) not in (int, float) or not math.isfinite(value):
            failures.append(f"L{i} {rec.get('claim_id')}: value 非有限数值")
        cid = rec.get("claim_id")
        if not isinstance(cid, str) or not cid.strip():
            failures.append(f"L{i}: claim_id 无效")
        elif cid in ids:
            failures.append(f"L{i}: 重复 claim_id {cid}")
        else:
            ids.add(cid)
            by_id[cid] = rec

    for i, rec in records:
        cid = rec.get("claim_id")
        if rec.get("kind") == "resolution":
            refs = rec.get("references")
            if not isinstance(refs, list) or not refs or not all(isinstance(r, str) for r in refs):
                failures.append(f"L{i} {cid}: references 必须为非空 ID 列表")
                continue
            for ref in refs:
                if ref not in ids:
                    failures.append(f"L{i} {cid}: 引用不存在的 claim_id {ref}")
                elif by_id[ref].get("kind") != "value":
                    failures.append(f"L{i} {cid}: 裁决仅能引用原始 value 记录，禁止递归或自引用")
            supports = [by_id[r] for r in refs if r in by_id and by_id[r].get("kind") == "value"]
            if not any(all(rec.get(k) == s.get(k) for k in ("quantity", "value", "operator", "unit")) for s in supports):
                failures.append(f"L{i} {cid}: 裁决缺少相同量、数值、运算符及单位的直接依据")
            continue
        if rec.get("kind") != "value":
            continue
        src = rec.get("source_file")
        if rec.get("pdf_page") is None:
            if not rec.get("evidence_url"):
                failures.append(f"L{i} {cid}: 无 PDF 且无 evidence_url")
            elif rec.get("evidence_confidence") != "仅核全文页":
                failures.append(f"L{i} {cid}: 无 PDF 但 evidence_confidence 非 仅核全文页")
            else:
                skips.append(f"L{i} {cid}: 无本地 PDF，文本核对跳过（仅核全文页）")
            continue
        pdf = pdf_dir / Path(src).name if src else None
        if not pdf or not pdf.exists():
            failures.append(f"L{i} {cid}: 源 PDF 不存在：{src}")
            continue
        if not isinstance(rec.get("source_hash"), str) or not re.fullmatch(r"[0-9a-fA-F]{64}", rec["source_hash"]):
            failures.append(f"L{i} {cid}: 本地 PDF 缺少有效 source_hash")
            continue
        if sha256_file(pdf) != rec["source_hash"].lower():
            failures.append(f"L{i} {cid}: source_hash 与本地 PDF 不一致")
            continue
        try:
            page_text = normalize(pdf_page_text(pdf, rec["pdf_page"]))
        except RuntimeError as e:
            failures.append(f"L{i} {cid}: {e}")
            continue
        # 句末标点各源写法不一（。/；/.），比对时去掉句末标点，只核实质内容
        needle = normalize(rec["text"]).rstrip("。；，、.；")
        if not needle or needle not in page_text:
            failures.append(
                f"L{i} {cid}: 原文摘录未在所引文件页 p.{rec['pdf_page']} 文本中找到"
                "（归一化后比对）")

    print(f"claims: {len(records)} 条（value {sum(1 for _, r in records if r.get('kind') == 'value')}，"
          f"resolution {sum(1 for _, r in records if r.get('kind') == 'resolution')}）")
    for s in skips:
        print(f"  SKIP: {s}")
    for f in failures:
        print(f"  FAIL: {f}")
    if failures or (skips and not args.diagnostic):
        print(f"结果：内容检查未通过，失败 {len(failures)} 项，跳过 {len(skips)} 项")
        return 1
    print(f"结果：{'仅结构诊断' if args.diagnostic else '内容检查通过（不代表权威或现行有效）'}，跳过 {len(skips)} 项")
    return 0


if __name__ == "__main__":
    sys.exit(main())
