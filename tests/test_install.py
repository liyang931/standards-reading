"""Test clean installation, independent installed scripts and safe upgrade."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from install_skills import install

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    paths, backup = install(root)
    assert backup is None and all((p / "SKILL.md").is_file() for p in paths.values())
    # Run directly from copied packages; no repo imports or original cwd.
    for name, script in (("information-verification", "audit.py"), ("evidence-guardian", "gate.py")):
        result = subprocess.run([sys.executable, "-B", str(paths[name] / "scripts" / script), "--help"],
                                cwd=root, capture_output=True)
        assert result.returncode == 0, result.stderr
    marker = paths["information-verification"] / "local-marker.txt"
    marker.write_text("previous", encoding="utf-8")
    try:
        install(root)
    except FileExistsError:
        assert marker.exists()
    else:
        raise AssertionError("Installer overwrote existing skill")
    paths, backup = install(root, replace=True)
    assert (backup / "information-verification" / "local-marker.txt").read_text(encoding="utf-8") == "previous"
    assert not (paths["information-verification"] / "local-marker.txt").exists()
    assert (backup / "evidence-guardian" / "SKILL.md").exists()
print("PASS clean install, standalone CLI, refusal to overwrite, backed-up upgrade")
