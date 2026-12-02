"""Adversarial structural checks for the standards claim gate."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "claims_check.py"
value = dict(claim_id="a", topic="test", kind="value", standard_id="synthetic",
             clause_id="1", quantity="ratio", value=0.15, operator=">=",
             modality="应", modality_level="应", scope="synthetic", text="0.15",
             printed_page=1, evidence_confidence="仅核全文页", status="draft",
             verified_at="2026-12-02", evidence_url="https://example.invalid")
resolution = dict(value, claim_id="b", kind="resolution", basis="test",
                  applies="test", references=["a"])
cases = [
    ("empty", [], [], 1),
    ("skip is not pass", [value], [], 1),
    ("diagnostic only", [value], ["--diagnostic"], 0),
    ("duplicate id", [value, value], ["--diagnostic"], 1),
    ("self reference", [value, dict(resolution, references=["b"])], ["--diagnostic"], 1),
    ("wrong resolution", [value, dict(resolution, value=0.2)], ["--diagnostic"], 1),
    ("missing source hash", [dict(value, source_file="sample.pdf", pdf_page=1)], [], 1),
    ("valid structural resolution", [value, resolution], ["--diagnostic"], 0),
]
with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    (root / "sample.pdf").write_bytes(b"synthetic placeholder")
    path = root / "claims.jsonl"
    for name, records, options, expected in cases:
        path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in records), encoding="utf-8")
        result = subprocess.run([sys.executable, str(SCRIPT), "--claims", str(path), "--pdf-dir", d, *options], capture_output=True)
        assert result.returncode == expected, (name, result.returncode, result.stdout, result.stderr)
        print("PASS", name)
print(f"{len(cases)}/{len(cases)} structural scenarios passed")
