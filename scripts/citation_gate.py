#!/usr/bin/env python3
"""citation_gate.py — Citation Integrity Gate for standards-reading (v0.2.2).

Checks an L2 reading note (and its calibration log / frozen L0) for
citation integrity. Stdlib only.

Hard failures (exit 1):
  H1  L2 frontmatter lacks source_hash, or it does not match --source-pdf.
  H2  L0 is not frozen (owner-write bit set) or L0_patch.jsonl is missing/invalid.
      --l0 若为 effective L0（l0_apply_patch.py 派生，文件名 *-patched.txt，
      sidecar 在场），H2 改为核对 sidecar：派生版只读位 + 派生版/冻结版/
      修正层三方 SHA256 与 sidecar 记录一致，任一不符即 H2（防篡改）；
      sidecar 可由 --sidecar 显式指定。
  H3  The same clause_id is cited with two different single printed pages
      (a page RANGE, e.g. p.16-17, is allowed and never conflicts).
  H4  A checked "[x] 校准已完成" box remains while release_status != verified
      (stale complete-marker; the exact leftover caught by the GPT-6/Sol
      High reviews of v0.2).

Warnings (do not fail the gate, reported for the release checklist):
  W1  A cited clause has no page anchor on its line or in its table row.
  W2  A cited clause has a page anchor but only as a bare "p.N" with no
      explicit printed/file-page label (ambiguous).

Usage:
  citation_gate.py --l2 NOTE.md --l0 L0.txt [--log CAL.md] [--source-pdf STD.pdf]
                   [--report report.json] [--sidecar SIDECAR.json]
Exit code: 0 = no hard failures; 1 = at least one hard failure; 2 = bad args.

v0.2.2 变更（effective L0 机制，2026-11-23）：修正层含 insert/suppress
记录时，冻结版 L0 本身不完整，三门禁须读 l0_apply_patch.py 派生的
effective L0；H2 凭 sidecar 认出它并核对三方 SHA256。--sidecar 缺省时
按约定找 `<stem>-patch-sidecar.json`（与 `<stem>-patched.txt` 同目录）。
"""
import argparse
import json
import os
import re
import stat
import sys

CLAUSE_RE = re.compile(r"§\s*(\d+(?:\.\d+){1,3})")
# Page anchors: p.49 / pp.16-17 / 印刷页 p.49 / 文件页 p.13 / printed p.49
# （v0.2.2：pp. 亦接受——docstring 本就承诺 pp.16-17，但旧正则 [pP]? 只吃
# 一个 p，pp. 被静默丢弃；GB 50187 补锚时 5 处 pp. 范围锚因此漏计 W1。
# 50073/50472 L2 现有 7 处 pp. 仍按旧行为通过，改动不改变其结论。）
PAGE_RE = re.compile(
    r"(?:印刷页|文件页|printed|pdf)[ ]*[pP]{1,2}\.?[ ]*(\d+)\s*(?:[–—-]\s*(\d+))?"
    r"|(?<![\w.])[pP]{1,2}\.\s*(\d+)\s*(?:[–—-]\s*(\d+))?"
)
CHECKED_DONE_RE = re.compile(r"\[x\]\s*校准已完成")
RELEASE_RE = re.compile(r"^release_status:\s*(\S+)", re.M)
HASH_RE = re.compile(r"^source_hash:\s*[\"']?([0-9a-fA-F]{64})[\"']?", re.M)


def sha256_of(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_sidecar_path(l0_path):
    """按约定找 effective-L0 sidecar：`<stem>-patched.txt` 配
    `<stem>-patch-sidecar.json`（同目录）；非 patched 文件名返回 None。"""
    base = os.path.basename(l0_path)
    if base.endswith("-patched.txt"):
        stem = base[:-len("-patched.txt")]
        return os.path.join(os.path.dirname(os.path.abspath(l0_path)),
                            stem + "-patch-sidecar.json")
    return None


def resolve_recorded(recorded, sidecar_dir):
    """sidecar 里记录的路径：先找 sidecar 所在目录的同名文件，再按原值找。
    sidecar 与它的书同目录共进退，复制整目录后仍自洽；同名文件优先于
    原值——否则把 sidecar 连同篡改过的修正层复制到别处，会因原值仍指向
    未篡改的文件而绕过哈希核对（夹具 effective_l0_tampered_patch 曾
    命中此漏洞）。两处都无则返回原值，由调用方报 not found。"""
    cand = os.path.join(sidecar_dir, os.path.basename(recorded or ""))
    if os.path.exists(cand):
        return cand
    return recorded


def validate_patch_records(patch_path, H):
    """修正层五字段校验（H2 共用）：空文件、无效 JSONL、缺字段均报 H2。"""
    try:
        recs = [json.loads(l) for l in open(patch_path, encoding="utf-8")
                if l.strip()]
        if not recs:
            H("H2", f"L0 patch layer is empty: {patch_path}")
        for i, r in enumerate(recs):
            for k in ("clause_id", "original_value", "corrected_value",
                      "evidence", "correction_date"):
                if k not in r:
                    H("H2", f"L0 patch record {i} lacks field {k}")
    except (OSError, ValueError) as e:
        H("H2", f"L0 patch layer invalid JSONL: {e}")


def parse_page_anchors(line):
    """Return (set_of_single_pages, list_of_ranges, bare_count)."""
    singles, ranges, bare = set(), [], 0
    for m in PAGE_RE.finditer(line):
        labelled = m.group(1) is not None
        a = m.group(1) or m.group(3)
        b = m.group(2) or m.group(4)
        if a is None:
            continue
        if b:
            ranges.append((int(a), int(b)))
        else:
            singles.add(int(a))
            if not labelled:
                bare += 1
    return singles, ranges, bare


def main():
    ap = argparse.ArgumentParser(description="Citation Integrity Gate (v0.2.2)")
    ap.add_argument("--l2", required=True, help="L2 reading-note markdown")
    ap.add_argument("--l0", required=True,
                    help="frozen L0 text file, or effective L0 (*-patched.txt)")
    ap.add_argument("--log", help="calibration log markdown (optional)")
    ap.add_argument("--source-pdf", help="source standard PDF (optional)")
    ap.add_argument("--report", help="write JSON report here (optional)")
    ap.add_argument("--sidecar", help="effective-L0 sidecar JSON (optional; "
                    "default: <stem>-patch-sidecar.json beside <stem>-patched.txt)")
    args = ap.parse_args()

    hard, warns = [], []

    def H(code, msg):
        hard.append({"code": code, "message": msg})

    def W(code, msg):
        warns.append({"code": code, "message": msg})

    try:
        l2_text = open(args.l2, encoding="utf-8").read()
    except OSError as e:
        print(f"cannot read --l2: {e}", file=sys.stderr)
        return 2
    try:
        l0_stat = os.stat(args.l0)
    except OSError as e:
        H("H2", f"cannot stat --l0: {e}")
        l0_stat = None

    # --- H1: source hash -------------------------------------------------
    m = HASH_RE.search(l2_text)
    if not m:
        H("H1", "L2 frontmatter lacks source_hash (64-hex SHA-256 of source PDF)")
    elif args.source_pdf:
        try:
            actual = sha256_of(args.source_pdf)
        except OSError as e:
            H("H1", f"cannot read --source-pdf: {e}")
            actual = None
        if actual and m.group(1).lower() != actual.lower():
            H("H1", f"source_hash mismatch: frontmatter {m.group(1)[:12]}… "
                     f"!= file {actual[:12]}…")

    # --- H2: L0 frozen + patch layer --------------------------------------
    # 两条路：① effective L0（sidecar 在场）——核对 sidecar 三方 SHA256 +
    # 只读位；② 原冻结版 L0——只读位 + 修正层存在与五字段齐全。sidecar
    # 缺失时不静默降级：patched 文件名无 sidecar 即按②走，修正层查无
    # 即 H2（出处不完整，不可放行）。
    l0_mode = "frozen"
    if l0_stat is not None:
        sidecar_path = args.sidecar
        explicit_sidecar = sidecar_path is not None
        if sidecar_path is None:
            sidecar_path = resolve_sidecar_path(args.l0)
        if explicit_sidecar and not os.path.exists(sidecar_path):
            H("H2", f"--sidecar not found: {sidecar_path}")
        elif sidecar_path is not None and os.path.exists(sidecar_path):
            l0_mode = "effective"
            try:
                sc = json.load(open(sidecar_path, encoding="utf-8"))
            except (OSError, ValueError) as e:
                H("H2", f"effective-L0 sidecar invalid: {sidecar_path}: {e}")
                sc = None
            if sc is not None:
                sc_dir = os.path.dirname(os.path.abspath(sidecar_path))
                if l0_stat.st_mode & stat.S_IWUSR:
                    H("H2", f"effective L0 is not frozen (owner-write bit "
                            f"set): {args.l0}")
                if sha256_of(args.l0) != sc.get("patched_sha256"):
                    H("H2", "effective L0 content mismatch: file hash != "
                            "sidecar patched_sha256 (file was tampered)")
                fz = resolve_recorded(sc.get("frozen_l0"), sc_dir)
                if not os.path.exists(fz):
                    H("H2", f"effective-L0 sidecar frozen_l0 not found: {fz}")
                elif sha256_of(fz) != sc.get("frozen_l0_sha256"):
                    H("H2", "effective-L0 sidecar frozen_l0 hash mismatch "
                            "(frozen L0 was tampered)")
                pt = resolve_recorded(sc.get("patch"), sc_dir)
                if not os.path.exists(pt):
                    H("H2", f"effective-L0 sidecar patch not found: {pt}")
                else:
                    if sha256_of(pt) != sc.get("patch_sha256"):
                        H("H2", "effective-L0 patch hash mismatch: file "
                                "hash != sidecar patch_sha256 "
                                "(patch layer was tampered)")
                    validate_patch_records(pt, H)
        else:
            if l0_stat.st_mode & stat.S_IWUSR:
                H("H2", f"L0 is not frozen (owner-write bit set): {args.l0}")
            patch = os.path.join(os.path.dirname(os.path.abspath(args.l0)),
                                 os.path.basename(args.l0).replace(".txt", "") +
                                 "-L0_patch.jsonl")
            if not os.path.exists(patch):
                H("H2", f"L0 patch layer missing: {patch}")
            else:
                validate_patch_records(patch, H)

    # --- H4: stale complete marker ---------------------------------------
    rel = RELEASE_RE.search(l2_text)
    release = rel.group(1).strip().strip("\"'") if rel else None
    if CHECKED_DONE_RE.search(l2_text) and release != "verified":
        H("H4", "checked '[x] 校准已完成' remains while "
                 f"release_status={release!r} (stale complete-marker)")

    # --- H3/W1/W2: per-citation page anchors ------------------------------
    lines = l2_text.splitlines()
    # clause -> {singles:set, ranges:list, bare:int, anchored:bool}
    per_clause = {}
    for ln in lines:
        clauses = CLAUSE_RE.findall(ln)
        if not clauses:
            continue
        singles, ranges, bare = parse_page_anchors(ln)
        for c in clauses:
            d = per_clause.setdefault(c, {"singles": set(), "ranges": [],
                                          "bare": 0, "seen": 0})
            d["singles"] |= singles
            d["ranges"] += ranges
            d["bare"] += bare
            d["seen"] += 1
    for clause, d in sorted(per_clause.items()):
        if not d["singles"] and not d["ranges"]:
            W("W1", f"clause §{clause} cited {d['seen']}x with no page anchor")
        elif d["bare"] and not d["ranges"]:
            W("W2", f"clause §{clause} has only bare 'p.N' anchors "
                     f"(no 印刷页/文件页 label)")
        if len(d["singles"]) > 1 and not d["ranges"]:
            H("H3", f"clause §{clause} cited with conflicting printed pages "
                     f"{sorted(d['singles'])} (use a page range if it spans pages)")

    report = {"l2": args.l2, "l0": args.l0, "l0_mode": l0_mode,
              "clauses_checked": len(per_clause),
              "hard_failures": hard, "warnings": warns,
              "passed": not hard}
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
