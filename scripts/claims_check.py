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
退出码：0 全部通过（含跳过项为 0 失败）；1 任一失败。
"""

import argparse
import hashlib
import json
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
            records.append((i, json.loads(line)))
        except json.JSONDecodeError as e:
            failures.append(f"L{i}: JSON 解析失败：{e}")

    ids = set()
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
        if not isinstance(rec.get("value"), (int, float)):
            failures.append(f"L{i} {rec.get('claim_id')}: value 非数值")
        ids.add(rec.get("claim_id"))

    for i, rec in records:
        cid = rec.get("claim_id")
        if rec.get("kind") == "resolution":
            for ref in rec.get("references", []):
                if ref not in ids:
                    failures.append(f"L{i} {cid}: 引用不存在的 claim_id {ref}")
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
        if rec.get("source_hash") and sha256_file(pdf) != rec["source_hash"]:
            failures.append(f"L{i} {cid}: source_hash 与本地 PDF 不一致")
            continue
        try:
            page_text = normalize(pdf_page_text(pdf, rec["pdf_page"]))
        except RuntimeError as e:
            failures.append(f"L{i} {cid}: {e}")
            continue
        # 句末标点各源写法不一（。/；/.），比对时去掉句末标点，只核实质内容
        needle = normalize(rec["text"]).rstrip("。；，、.；")
        if needle not in page_text:
            failures.append(
                f"L{i} {cid}: 原文摘录未在所引文件页 p.{rec['pdf_page']} 文本中找到"
                "（归一化后比对）")

    print(f"claims: {len(records)} 条（value {sum(1 for _, r in records if r.get('kind') == 'value')}，"
          f"resolution {sum(1 for _, r in records if r.get('kind') == 'resolution')}）")
    for s in skips:
        print(f"  SKIP: {s}")
    for f in failures:
        print(f"  FAIL: {f}")
    if failures:
        print(f"结果：失败 {len(failures)} 项，跳过 {len(skips)} 项")
        return 1
    print(f"结果：通过，跳过 {len(skips)} 项")
    return 0


if __name__ == "__main__":
    sys.exit(main())
