#!/usr/bin/env python3
"""Install the two standalone verification skills in an explicit project directory."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("information-verification", "evidence-guardian")


def install(project, replace=False):
    project = Path(project).resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Project must be an existing directory")
    agents = project / ".agents"
    target = agents / "skills"
    if agents.is_symlink() or target.is_symlink():
        raise ValueError("Refusing symlinked installation directory")
    destinations = {name: target / name for name in NAMES}
    for path in destinations.values():
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError(f"Unsafe destination: {path}")
        if path.exists() and not replace:
            raise FileExistsError(f"Already installed: {path}; use --replace to back up and upgrade")
    target.mkdir(parents=True, exist_ok=True)
    backup = None
    moved = []
    installed = []
    with tempfile.TemporaryDirectory(prefix=".verification-stage-", dir=agents) as staging:
        stage = Path(staging)
        for name in NAMES:
            source = ROOT / "skills" / name
            if not (source / "SKILL.md").is_file():
                raise ValueError(f"Incomplete source: {source}")
            shutil.copytree(source, stage / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        try:
            for name, path in destinations.items():
                if path.exists():
                    if backup is None:
                        backup_root = agents / "skill-backups"
                        if backup_root.is_symlink():
                            raise ValueError("Refusing symlinked backup directory")
                        backup_root.mkdir(exist_ok=True)
                        backup = Path(tempfile.mkdtemp(prefix="verification-", dir=backup_root))
                    path.rename(backup / name)
                    moved.append(name)
                (stage / name).rename(path)
                installed.append(name)
        except Exception:
            for name in reversed(installed):
                shutil.rmtree(destinations[name])
            for name in reversed(moved):
                (backup / name).rename(destinations[name])
            raise
    return destinations, backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--replace", action="store_true", help="Back up existing installations before upgrading")
    args = parser.parse_args()
    try:
        destinations, backup = install(args.project, args.replace)
    except (OSError, ValueError) as exc:
        print(f"Installation blocked: {exc}", file=sys.stderr)
        return 1
    for name, path in destinations.items():
        print(f"Installed {name}: {path}")
    if backup:
        print(f"Previous versions backed up: {backup}")
    print("Restart/reload the Agent Skills host before calling the skills.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
