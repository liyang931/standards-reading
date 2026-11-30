#!/usr/bin/env python3
"""l0_apply_patch.py — 把 L0 修正层应用到冻结版 L0，生成派生版 patched L0。

用法：
    python3 l0_apply_patch.py --l0 <冻结版 L0.txt> --patch <L0_patch.jsonl>
        --out <patched.txt> --sidecar <sidecar.json>
        [--line-map <line_map.json>] [--tool-version <版本>]

背景（GB 50187-2012 缺口补录，2026-11-23；effective L0 机制，2026-11-23）：
冻结版 L0 不可直接编辑；一切修正只进修正层（citation_gate H2 只校验
修正层的存在与五字段齐全，不应用它）。此前修正层只是“出处记录”，
三门禁读的仍是未修正的冻结版 L0——7.4.5 的 3‰/2‰ 修正、28 条补录
条文都进不了门禁。本脚本把修正层变成可执行的派生：冻结版 L0 +
修正层 → patched L0（派生品）+ sidecar（审计链）+ line_map（行号映射，
供 clauses_extract --page-assign 用）。

写出的 patched L0 即“effective L0”（有效 L0）：本脚本写出后立即置
只读（0444），并在 sidecar 中记 output_mode；citation_gate H2 凭
sidecar 认出它是 effective L0——核对 sidecar 记录的三方 SHA256
（冻结版、修正层、派生版）与只读位，任一不符即 H2 失败。门禁输入规则：
修正层含 insert/suppress 记录时，三门禁必须读 effective L0；修正层
仅为值修正时，三门禁可读原冻结版 L0（50073/50472 即此情形）。

修正层记录的三种操作（按字段推断，kind 只作说明）：
- 值修正：含 `l0_line`——核对该行含 original_value 后做子串替换；
  若该行已含 corrected_value 且无 original_value，记 already_applied
  跳过（7.4.5“不宜小手”即此情形）；两者皆无则失败。
- 插入：含 `insert_after_l0_line`——在该冻结行之后插入 corrected_value
  （可多行，以换行分隔），末尾附标记行 `<!-- GB50187-L0-patch: <条文号> -->`
  （无数字，不干扰任何提取器；标记归入被插入条文自己的记录）。
  同一锚点多条插入时按 `insert_seq`（默认 0）排序。
- 删除：含 `suppress_lines: [起, 止]`——逐行精确核对 original_value
  （以换行 join 的冻结行原文）后整段删除；只用于已证实为非原文的
  摘录残留（如职卫云问答残句混入 L0 尾部），不得用于删正文。

安全规则：
- 输入 L0 必须已冻结（无属主写权限），否则拒绝（防误 patch 未冻结文件）。
- 写出的 patched L0 立即置只读（0444），即 effective L0；重跑覆盖时
  先恢复写权限再写，写完再置只读。
- 锚点核对：含 `anchor_text` 的插入记录，核对锚点行含该子串，否则失败。
- 同一 clause_id 不得有两条插入记录（会生成两条同号记录）。
- 全部核对通过才写出；任一记录失败即整体退出 1，--out 不写文件。
- sidecar 绑定冻结版 SHA256 + 修正层 SHA256 + 派生版 SHA256，事后可审计。

只用 Python 标准库。退出码：0 = 全部应用成功；1 = 任一记录失败；2 = 参数错误。
"""

import argparse
import hashlib
import json
import os
import stat
import sys
from datetime import date

TOOL_VERSION_DEFAULT = "1.1"
REQUIRED_FIELDS = ("clause_id", "original_value", "corrected_value",
                   "evidence", "correction_date")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def op_kind(rec):
    """按字段推断操作类型（kind 字段只作说明，不参与推断）。"""
    if "suppress_lines" in rec:
        return "suppress"
    if "l0_line" in rec:
        return "correct"
    if "insert_after_l0_line" in rec:
        return "insert"
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="把 L0 修正层应用到冻结版 L0")
    ap.add_argument("--l0", required=True, help="冻结版 L0 文本")
    ap.add_argument("--patch", required=True, help="L0 修正层 jsonl")
    ap.add_argument("--out", required=True, help="写出的 patched L0")
    ap.add_argument("--sidecar", required=True, help="写出的审计 sidecar")
    ap.add_argument("--line-map", help="写出的行号映射（可选）")
    ap.add_argument("--tool-version", default=TOOL_VERSION_DEFAULT)
    args = ap.parse_args(argv)

    errors = []
    try:
        l0_stat = os.stat(args.l0)
    except OSError as e:
        print("读取 L0 失败：%s" % e, file=sys.stderr)
        return 2
    if l0_stat.st_mode & stat.S_IWUSR:
        print("拒绝：输入 L0 未冻结（属主写权限未清除）：%s" % args.l0,
              file=sys.stderr)
        return 1
    try:
        with open(args.l0, encoding="utf-8") as f:
            frozen_text = f.read()
    except OSError as e:
        print("读取 L0 失败：%s" % e, file=sys.stderr)
        return 2
    frozen_lines = frozen_text.split("\n")
    # split 产生的末尾空串是文件尾换行，不是行；统一去掉
    if frozen_lines and frozen_lines[-1] == "":
        frozen_lines.pop()
    n_frozen = len(frozen_lines)

    try:
        with open(args.patch, encoding="utf-8") as f:
            patch_raw = f.read()
        recs = [json.loads(l) for l in patch_raw.splitlines() if l.strip()]
    except (OSError, ValueError) as e:
        print("读取修正层失败：%s" % e, file=sys.stderr)
        return 2
    if not recs:
        print("修正层为空：%s" % args.patch, file=sys.stderr)
        return 1

    # ---- 记录校验：H2 五字段 + 操作字段 + 插入 clause_id 不重复 ----
    insert_ids = set()
    for i, r in enumerate(recs):
        if not isinstance(r, dict):
            errors.append("第 %d 条记录须为 JSON 对象" % i)
            continue
        for k in REQUIRED_FIELDS:
            if k not in r:
                errors.append("记录 %d（clause_id=%r）缺少字段 %s"
                              % (i, r.get("clause_id"), k))
        kind = op_kind(r)
        if kind is None:
            errors.append("记录 %d（clause_id=%r）无法推断操作类型："
                          "须含 l0_line / insert_after_l0_line / "
                          "suppress_lines 之一"
                          % (i, r.get("clause_id")))
            continue
        if kind == "correct":
            ln = r.get("l0_line")
            if not isinstance(ln, int) or not 1 <= ln <= n_frozen:
                errors.append("记录 %d（%s）l0_line 非法：%r"
                              % (i, r.get("clause_id"), ln))
        elif kind == "insert":
            ln = r.get("insert_after_l0_line")
            if not isinstance(ln, int) or not 1 <= ln <= n_frozen:
                errors.append("记录 %d（%s）insert_after_l0_line 非法：%r"
                              % (i, r.get("clause_id"), ln))
            cid = r.get("clause_id")
            if cid in insert_ids:
                errors.append("记录 %d：clause_id %r 已有插入记录（重复插入）"
                              % (i, cid))
            insert_ids.add(cid)
            if "insert_seq" in r and not isinstance(r["insert_seq"], int):
                errors.append("记录 %d（%s）insert_seq 须为整数"
                              % (i, cid))
        elif kind == "suppress":
            rng = r.get("suppress_lines")
            if (not isinstance(rng, (list, tuple)) or len(rng) != 2
                    or not all(isinstance(x, int) for x in rng)
                    or not 1 <= rng[0] <= rng[1] <= n_frozen):
                errors.append("记录 %d（%s）suppress_lines 非法：%r"
                              % (i, r.get("clause_id"), rng))
    if errors:
        for e in errors:
            print("修正层校验失败：%s" % e, file=sys.stderr)
        return 1

    # ---- 预核对：值修正的行内容、删除段原文、插入锚点 ----
    suppress_set = set()
    for i, r in enumerate(recs):
        kind = op_kind(r)
        if kind == "correct":
            ln = r["l0_line"]
            line = frozen_lines[ln - 1]
            if r["original_value"] not in line \
                    and r["corrected_value"] not in line:
                errors.append(
                    "记录 %d（%s）：L0 第 %d 行既无 original_value %r，"
                    "也无 corrected_value %r（行内容：%s）"
                    % (i, r["clause_id"], ln, r["original_value"],
                       r["corrected_value"], line[:80]))
        elif kind == "suppress":
            a, b = r["suppress_lines"]
            actual = "\n".join(frozen_lines[a - 1:b])
            if actual.rstrip() != r["original_value"].rstrip():
                errors.append(
                    "记录 %d（%s）：删除段原文不符（L0 第 %d–%d 行）：\n"
                    "  修正层：%r\n  实际：%r"
                    % (i, r["clause_id"], a, b,
                       r["original_value"][:120], actual[:120]))
            else:
                suppress_set.update(range(a, b + 1))
        elif kind == "insert":
            anchor = r.get("anchor_text")
            if anchor:
                line = frozen_lines[r["insert_after_l0_line"] - 1]
                if anchor not in line:
                    errors.append(
                        "记录 %d（%s）：锚点不符——L0 第 %d 行不含 "
                        "anchor_text %r（行内容：%s）"
                        % (i, r["clause_id"], r["insert_after_l0_line"],
                           anchor, line[:80]))
    if errors:
        for e in errors:
            print("预核对失败：%s" % e, file=sys.stderr)
        return 1

    # ---- 单遍应用：边读冻结行边写出 ----
    inserts_by_anchor = {}
    for r in recs:
        if op_kind(r) == "insert":
            inserts_by_anchor.setdefault(
                r["insert_after_l0_line"], []).append(r)
    for lst in inserts_by_anchor.values():
        lst.sort(key=lambda r: r.get("insert_seq", 0))

    out_lines = []
    frozen_to_patched = {}
    insert_positions = []
    dispositions = []
    for idx, line in enumerate(frozen_lines, start=1):
        if idx in suppress_set:
            continue  # 删除段的 disposition 在循环后按记录汇总记一条
        # 值修正（同一行多条修正按记录顺序依次做）
        new_line = line
        for r in recs:
            if op_kind(r) == "correct" and r["l0_line"] == idx:
                if r["original_value"] in new_line:
                    new_line = new_line.replace(r["original_value"],
                                                r["corrected_value"], 1)
                    dispositions.append({
                        "clause_id": r["clause_id"], "kind": "correct",
                        "frozen_line": idx, "disposition": "applied",
                        "before": line[:120], "after": new_line[:120]})
                else:
                    dispositions.append({
                        "clause_id": r["clause_id"], "kind": "correct",
                        "frozen_line": idx,
                        "disposition": "already_applied",
                        "note": "该行已含 corrected_value，未改动"})
        frozen_to_patched[idx] = len(out_lines) + 1
        out_lines.append(new_line)
        # 该行之后的插入（按 insert_seq）
        for r in inserts_by_anchor.get(idx, []):
            text_lines = r["corrected_value"].split("\n")
            first_patched = len(out_lines) + 1
            for t in text_lines:
                out_lines.append(t)
            out_lines.append("<!-- GB50187-L0-patch: %s -->"
                             % r["clause_id"])
            insert_positions.append({
                "clause_id": r["clause_id"],
                "kind": r.get("kind", "clause_recovery"),
                "anchor_frozen_line": idx,
                "patched_line": first_patched,
                "pdf_page": r.get("pdf_page"),
                "printed_page": r.get("printed_page"),
            })
            dispositions.append({
                "clause_id": r["clause_id"],
                "kind": r.get("kind", "clause_recovery"),
                "anchor_frozen_line": idx,
                "insert_seq": r.get("insert_seq", 0),
                "patched_line": first_patched,
                "disposition": "inserted"})
    # 删除记录的 disposition（上循环里已按行记，此处补一条汇总）
    for r in recs:
        if op_kind(r) == "suppress":
            dispositions.append({
                "clause_id": r["clause_id"], "kind": "suppress",
                "frozen_lines": list(r["suppress_lines"]),
                "disposition": "suppressed"})

    patched_text = "\n".join(out_lines) + "\n"
    # 重跑覆盖：若旧 effective L0 已置只读，先恢复写权限再写
    if os.path.exists(args.out) and not os.access(args.out, os.W_OK):
        os.chmod(args.out, 0o644)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(patched_text)
    # 派生版即 effective L0：写出后立即置只读，H2 凭只读位 + sidecar 认它
    os.chmod(args.out, 0o444)
    sidecar = {
        "tool": "l0_apply_patch.py",
        "tool_version": args.tool_version,
        "date": date.today().isoformat(),
        "effective_l0": True,
        "output_mode": "0444",
        "frozen_l0": os.path.abspath(args.l0),
        "frozen_l0_sha256": sha256_file(args.l0),
        "patch": os.path.abspath(args.patch),
        "patch_sha256": sha256_text(patch_raw),
        "patched_sha256": sha256_text(patched_text),
        "frozen_lines": n_frozen,
        "patched_lines": len(out_lines),
        "records_applied": len(recs),
        "dispositions": dispositions,
    }
    with open(args.sidecar, "w", encoding="utf-8") as f:
        json.dump(sidecar, f, ensure_ascii=False, indent=2)
    if args.line_map:
        line_map = {
            "frozen_to_patched": {str(k): v
                                  for k, v in frozen_to_patched.items()},
            "inserts": insert_positions,
            "suppressed_frozen_lines": sorted(suppress_set),
        }
        with open(args.line_map, "w", encoding="utf-8") as f:
            json.dump(line_map, f, ensure_ascii=False, indent=2)
    n_ins = sum(1 for d in dispositions if d["disposition"] == "inserted")
    n_cor = sum(1 for d in dispositions if d["disposition"] == "applied")
    n_alr = sum(1 for d in dispositions
                if d["disposition"] == "already_applied")
    n_sup = len(suppress_set)
    print("应用成功：插入 %d 条，值修正 %d 条（已应用 %d 条跳过），"
          "删除 %d 行；冻结 %d 行 → 派生 %d 行"
          % (n_ins, n_cor, n_alr, n_sup, n_frozen, len(out_lines)))
    print("patched SHA256：%s" % sidecar["patched_sha256"])
    print("effective L0 已置只读（0444）：%s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
