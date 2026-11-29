"""The three framework agents of the triage (domino-agent-service spec #673, ADR 0071): the agent folders langgraph/, crewai/ and
hand-written/, each a ready-made agent with no code, seen from outside: their files, and `domino-agent check` of the released command
on each folder.

The command is domino-agent 0.11.0, the first one that reads a framework folder. The check installs it in a new venv, in a temporary
folder, with this Python's venv and pip (Python 3.10 or later), from PyPI. DOMINO_AGENT_SOURCE replaces what pip installs: a path of
domino-agent's package folder, or another pip argument (README, "The check" of "Create the agent").

  python tests/check_agent_folders.py
  DOMINO_AGENT_SOURCE=/path/to/domino-agent-service/domino_agent python tests/check_agent_folders.py
"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("langgraph", "crewai", "hand-written")   # one agent folder for each framework
CLI = "domino-agent==0.11.0"   # the released command: the first one that reads a framework folder
failed = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  [{str(detail)[:600]}]" if detail and not ok else ""), flush=True)
    if not ok:
        failed.append(name)


def done(skip=None):
    if skip:
        print(f"SKIP: {skip}", flush=True)
    sys.exit(1 if failed else 0)


# --------------------------------------------------------------------------------------------------------------------- the files
def files(folder):
    """The files of the agent folder `folder`, by their paths in it (caches left out)."""
    root = ROOT / folder
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts) if root.is_dir() else []


for f in FOLDERS:
    check(f"{f}/ holds definition.md and instructions.md, and nothing else: no code folder, so no entry point (a ready-made agent)",
          files(f) == ["definition.md", "instructions.md"], files(f))

# ------------------------------------------------------------------------------------------------------------- the released command
source = os.environ.get("DOMINO_AGENT_SOURCE", "").strip() or CLI
if sys.version_info < (3, 10):
    check(f"this Python can install {CLI} (it needs Python 3.10 or later)", False, sys.version.split()[0])
    done()
work = Path(tempfile.mkdtemp(prefix="aml-agent-folders-"))
atexit.register(shutil.rmtree, work, ignore_errors=True)
venv = work / "venv"
made = subprocess.run([sys.executable, "-m", "venv", str(venv)], capture_output=True, text=True)
pip = subprocess.run([str(venv / "bin" / "python"), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", source],
                     capture_output=True, text=True) if made.returncode == 0 else made
command = venv / "bin" / "domino-agent"
version = subprocess.run([str(command), "--version"], capture_output=True, text=True) if pip.returncode == 0 else pip
check(f"the command installs in a new venv: {source}" + (f" (in place of {CLI})" if source != CLI else ""),
      version.returncode == 0, (version.stdout + version.stderr)[-600:])
if version.returncode != 0:
    done()
print(f"     the command: {version.stdout.strip()}", flush=True)

for f in FOLDERS:
    ran = subprocess.run([str(command), "check", f], cwd=ROOT, capture_output=True, text=True)
    check(f"domino-agent check {f}: no refusal", ran.returncode == 0 and ran.stdout.startswith("0 refusals."),
          (ran.returncode, (ran.stdout + ran.stderr)[-600:]))

done()
