"""One-click launcher (Windows / macOS / Linux): creates a private .venv, installs requirements, starts the app.

Double-click this file, or run:  py start.py   (Windows)   python3 start.py   (macOS / Linux)
Options are passed through to run.py, e.g.  py start.py --port 9000 --no-browser
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = Path(os.environ.get("INFOR360_VENV", ROOT / ".venv"))
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main() -> None:
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or later is required (python.org, tick 'Add python.exe to PATH').")
    if not PY.exists():
        print(f"  Creating private Python environment in {VENV} ...")
        venv.EnvBuilder(with_pip=True).create(VENV)
    req = ROOT / "requirements.txt"
    stamp = VENV / "requirements.sha"
    h = hashlib.sha256(req.read_bytes()).hexdigest()
    if not stamp.exists() or stamp.read_text().strip() != h:
        print("  Installing requirements (first run takes a minute or two) ...")
        cmd = [str(PY), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(req)]
        wheels = ROOT / "wheels"
        if wheels.is_dir():
            cmd += ["--no-index", "--find-links", str(wheels)]
        subprocess.check_call(cmd)
        drivers = ROOT / "requirements-drivers.txt"
        if subprocess.call(cmd[:-1] + [str(drivers)]) != 0:
            print("  Note: a database driver could not be installed. Demo, ION API and offline modes still work;")
            print("        see README section 4 to install pyodbc / oracledb for direct database connections.")
        stamp.write_text(h)
    os.chdir(ROOT)
    sys.exit(subprocess.call([str(PY), "run.py", *sys.argv[1:]]))


if __name__ == "__main__":
    main()
