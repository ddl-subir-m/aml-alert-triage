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
import json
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

# ------------------------------------------------------------------------------------------------------------------- the settings
# Today's fields of the triage's framework agent (the shared definition of AML 34c4197, before these folders), as the folder format
# writes them. The three folders differ only in the name, the title, the framework and the Environment.
SHARED = {
    "description": "Triages one transaction monitoring alert: reads the alert, the customer's profile and transactions in the fake "
                   "case-management system, then closes the alert, escalates it to a SAR case (a reviewer approves first), or asks "
                   "the analyst. Fake data only.",
    "lane": "framework",
    "client-tools": ["aml_close_alert", "aml_escalate_to_sar"],
    "model": "sonnet",
    "limits": {"minutes": 30, "turns": 20, "wait-minutes": 0},
    "identity": "requester",
    "on-error": "fail",
    "access": {"project": "read", "datasets": "none", "attached": "read", "other": "none"},
    "inputs": [{"type": "project", "required": True}],
    "tool-servers": ["aml"],
}
OWN = {   # folder: (name, title, framework, Environment). The titles are the wizard's names of the frameworks; the Environments are
    # the default Environments of the Domino test deployment
    "langgraph": ("aml-alert-triage-langgraph", "AML alert triage", "langgraph", "agent-service-langgraph"),
    "crewai": ("aml-alert-triage-crewai", "AML alert triage (CrewAI)", "crewai", "agent-service-crewai"),
    "hand-written": ("aml-alert-triage-hand-written", "AML alert triage (Domino AG-UI SDK)", "domino-agui", "agent-service-ddl-agui"),
}
READ = ("import json, sys\n"   # the settings on top of a definition file, as JSON: with the YAML library of the command (ruamel.yaml)
        "from ruamel.yaml import YAML\n"
        "lines = open(sys.argv[1]).read().splitlines(keepends=True)\n"
        "end = next(i for i in range(1, len(lines)) if lines[i].strip() == '---')\n"
        "print(json.dumps({'settings': YAML(typ='safe').load(''.join(lines[1:end])), 'below': ''.join(lines[end + 1:])}))\n")
python = venv / "bin" / "python"
for f in FOLDERS:
    ran = subprocess.run([str(python), "-c", READ, str(ROOT / f / "definition.md")], capture_output=True, text=True)
    try:
        top = json.loads(ran.stdout)
    except ValueError:
        top = {"settings": ran.stderr[-600:], "below": ""}
    name, title, framework, environment = OWN[f]
    want = {**SHARED, "name": name, "title": title, "framework": framework, "environment": environment}
    got = top["settings"] if isinstance(top["settings"], dict) else {}
    check(f"{f}/definition.md has today's fields of the framework agent, with the name {name}, the title {title!r}, the framework "
          f"{framework} and the Environment {environment}, and no other field (no entry-point)", got == want,
          {k: (got.get(k), want.get(k)) for k in sorted(set(got) | set(want)) if got.get(k) != want.get(k)} or top["settings"])
    check(f"{f}/definition.md holds only the settings: the instructions are instructions.md", top["below"].strip() == "",
          top["below"][:200])

done()
