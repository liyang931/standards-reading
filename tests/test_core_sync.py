"""Prevent the standalone installation copies from drifting."""
from pathlib import Path
root = Path(__file__).resolve().parents[1]
canonical = (root / "core/verification_core.py").read_bytes()
for name in ("information-verification", "evidence-guardian"):
    path = root / "skills" / name / "scripts/verification_core.py"
    assert path.read_bytes() == canonical, f"Out-of-sync shared core: {path}"
    print("PASS shared core:", name)
