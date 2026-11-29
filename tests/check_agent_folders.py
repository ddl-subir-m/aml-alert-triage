"""The three framework agents of the triage (domino-agent-service spec #673, ADR 0071): the agent folders langgraph/, crewai/ and
hand-written/, each a ready-made agent with no code, seen from outside:
  - their files: definition.md and instructions.md, and no code folder (so no entry point);
  - the instructions of the four folders: the three framework folders have one text, and the harness agent's (harness/) has the same
    lines in the same order, with the tools' harness names, but for the lines of each lane; and the AML rules in that text;
  - what went away: no file names the shared definition's folder, its registration script, its entry points of one line or the
    registration check, and the triage has no code;
  - the README's parts on the agent, its certification and its creation (`domino-agent deploy` of each folder, the ID line);
  - `domino-agent check` of the released command on each folder, and each folder's settings (read with the command's YAML library):
    today's fields of the framework agent, with its own name, title, framework and Environment.

The command is domino-agent 0.11.0, the first one that reads a framework folder. The check installs it in a new venv, in a temporary
folder, with this Python's venv and pip (Python 3.10 or later), from PyPI. DOMINO_AGENT_SOURCE replaces what pip installs: a path of
domino-agent's package folder, or another pip argument (README, "The check" of "Create the agent"). One line per case, with a non-zero
exit code on any failure. Nothing calls a Domino host.

  python tests/check_agent_folders.py
  DOMINO_AGENT_SOURCE=/path/to/domino-agent-service/domino_agent python tests/check_agent_folders.py
"""
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("langgraph", "crewai", "hand-written")   # one agent folder for each framework
CLI = "domino-agent==0.11.0"   # the released command: the first one that reads a framework folder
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


def text(path):
    try:
        return path.read_text()
    except OSError as e:
        return f"<{e}>"


# ------------------------------------------------------------------------------------------------- the instructions of the four
# The three framework folders have one text. The harness agent (harness/instructions.md) has the same lines, with the names that a
# harness agent gives the case-management tools (domino_aml_<tool>), but for the lines of each lane: the escalation, the question,
# rules 6, 7 and 9, and the harness agent's result tool and notes (README, "Where it differs from the framework agents").
FRAMEWORK_LANE = ("- aml_escalate_to_sar(", "- ask_human(", "6. ", "7. ", "9. ")
HARNESS_LANE = ("- domino_aml_escalate_to_sar(", "- domino_ask_user(", "- domino_report_result(", "You need no other Domino tool",
                "Your notes:", "- Task memory:", "- Agent memory:", "- Personal memory:", "6. ", "7. ", "9. ")
texts = {f: text(ROOT / f / "instructions.md") for f in FOLDERS}
prompt = texts[FOLDERS[0]]
check("the instructions of langgraph/, crewai/ and hand-written/ are one text", len(set(texts.values())) == 1,
      {f: len(t) for f, t in texts.items()})
harness = text(ROOT / "harness" / "instructions.md")


def lane_lines(body, starts):
    """How many lines of `body` start with each of `starts`."""
    return [sum(ln.startswith(s) for ln in body.splitlines()) for s in starts]


check("each line of a lane is in its text once: in the framework agents' text, the escalation, ask_human and rules 6, 7 and 9",
      lane_lines(prompt, FRAMEWORK_LANE) == [1] * len(FRAMEWORK_LANE), dict(zip(FRAMEWORK_LANE, lane_lines(prompt, FRAMEWORK_LANE))))
check("...and in the harness agent's, the escalation, domino_ask_user, domino_report_result, the notes and rules 6, 7 and 9",
      lane_lines(harness, HARNESS_LANE) == [1] * len(HARNESS_LANE), dict(zip(HARNESS_LANE, lane_lines(harness, HARNESS_LANE))))
framework_shared = [re.sub(r"(?<![a-z_])aml_", "domino_aml_", ln) for ln in prompt.splitlines()
                    if ln.strip() and not ln.startswith(FRAMEWORK_LANE)]
harness_shared = [ln for ln in harness.splitlines() if ln.strip() and not ln.startswith(HARNESS_LANE)]
check("the harness agent's other lines are the framework agents' other lines, in their order, with the tools' harness names "
      "(domino_aml_<tool>)", framework_shared == harness_shared and len(framework_shared) > 10,
      [(a, b) for a, b in zip(framework_shared + [""] * 99, harness_shared + [""] * 99) if a != b][:2] or len(framework_shared))

# --------------------------------------------------------------------------------------------- the AML rules in the instructions
lines = [ln.lower() for ln in prompt.splitlines()]


def rule(name, *words):
    """One line of the framework agents' instructions says the rule: it holds every one of `words` (case aside)."""
    check(f"the instructions say: {name}", any(all(w.lower() in ln for w in words) for ln in lines), words)


rule("read the alert first", "aml_get_alert", "first")
rule("a closed or escalated alert gets a report and no write", "closed or escalated", "write nothing", "report")
rule("read the profile and the transactions before any decision", "aml_get_customer_profile", "aml_get_transactions",
     "before", "decide")
rule("close only with a reason code and a rationale", "aml_close_alert", "only with a reason code", "rationale")
rule("the reason codes", "false_positive", "explained_activity", "duplicate")
rule("escalate only with a narrative and the supporting transaction IDs", "aml_escalate_to_sar", "only with a narrative",
     "transaction ids", "support")
rule("ask the analyst when the evidence is unclear", "unclear", "ask the analyst", "ask_human")
rule("...unclear means one transaction that doesn't fit the profile and no pattern: ask what it is for before escalating",
     "unclear when", "no pattern", "ask what the transaction is for before you escalate")
rule("with no answer, leave the alert open and say why", "no answer", "leave the alert open", "say why")
rule("after a denied escalation, report the denial and who denied it", "denies", "report the denial", "who denied it")
rule("...and make no other write", "denies", "no other write")
heads = ["**Decision**", "**Rationale**", "**Evidence**", "**Action taken**"]
at = [prompt.find(h) for h in heads]
check("the instructions end the task with the summary: Decision, Rationale, Evidence, Action taken, in that order",
      all(i >= 0 for i in at) and at == sorted(at), dict(zip(heads, at)))
rule("the summary's Evidence names the transaction IDs", "**evidence**", "transaction ids")
rule("an answer with a SAR case ID means that a reviewer approved the escalation and it ran", "sar case id",
     "reviewer approved", "only after it ran")
rule("...so Action taken never says that an escalation that ran still waits for approval", "**action taken**", "no longer waits")
named = set(re.findall(r"\baml_[a-z_]+", prompt))
check("the instructions name the five case-management tools, and no other aml_ name",
      named == {"aml_get_alert", "aml_get_customer_profile", "aml_get_transactions", "aml_close_alert", "aml_escalate_to_sar"}, named)
gateway = {"domino_", "get_project", "list_projects", "list_datasets", "get_dataset", "list_jobs"}
check("the instructions name no Domino gateway tool", not [g for g in gateway if g in prompt], [g for g in gateway if g in prompt])

# ------------------------------------------------------------------------------------------------------------- what went away
# The folders replace agent/: its definition file (agent/definition.json), its registration script (agent/register.py), its three files
# of one line (the entry points agent/graph.py:build_graph, agent/flow.py:build_flow and agent/handler.py:handler) and the registration
# check (tests/check_registration.py). No file of the repo names them. A task branch is agent/<task key> (agent/AGT-1, agent/{key}):
# that is not the folder. This file is left out: it names them.
GONE = re.compile(r"\bregister\.py\b|\bcheck_registration\b|(?<![\w./-])agent/(?![<{]|AGT-)"
                  r"|(?<![\w./-])(?:graph\.py:build_graph|flow\.py:build_flow|handler\.py:handler)\b")
TEXT = (".md", ".py", ".yaml", ".yml", ".json", ".sh", ".txt", ".toml", ".html", ".csv")
repo_files = [p for p in sorted(ROOT.rglob("*")) if p.is_file() and p.suffix in TEXT
              and not any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(ROOT).parts)]
said = [f"{p.relative_to(ROOT)}:{n}: {m.group(0)}" for p in repo_files if p.resolve() != Path(__file__).resolve()
        for n, ln in enumerate(p.read_text(errors="replace").splitlines(), 1) for m in GONE.finditer(ln)]
check("no file of the repo names the registration script, agent/, its three entry points or the registration check", not said,
      said[:12])
check("agent/ and tests/check_registration.py are gone",
      not (ROOT / "agent").exists() and not (ROOT / "tests" / "check_registration.py").exists())
FRAMEWORK_IMPORT = re.compile(r"^\s*(from|import)\s+(domino_agui|langgraph|langchain\w*|crewai|litellm|anthropic|openai|ag_ui\w*)\b", re.M)
agent_code = sorted(str(p.relative_to(ROOT)) for p in repo_files if p.suffix == ".py" and FRAMEWORK_IMPORT.search(text(p)))
OTHER_AGENT_CODE = ["governance/check-vulnerability-scan/calls.py",    # the graph's gateway calls, for both paths (spec #499)
                    "governance/check-vulnerability-scan/graph.py",    # the check Vulnerability scan of spec #388: a fixed graph of its own
                    "governance/check-vulnerability-scan/rescan.py",   # the graph's schedule path (spec #499)
                    "tests/check_vulnerability_scan.py"]                # its check, which runs that graph
check("the triage has no code: no Python file imports domino-agui or an agent framework, but the Vulnerability scan's graph and its "
      "check", agent_code == OTHER_AGENT_CODE, agent_code)

# -------------------------------------------------------------------------------------------------------------------- the README
README = text(ROOT / "README.md")


def section(title):
    """The README's `## <title>` part, on one line (the README wraps its lines), up to the next `## `."""
    part = README.split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0] if f"\n## {title}\n" in README else ""
    return " ".join(part.split())


PARTS = {t: section(t) for t in ("The agent", "Certification", "Create the agent")}
check("the README has the sections The agent, Certification and Create the agent", all(PARTS.values()),
      [t for t, p in PARTS.items() if not p])
OLD = re.compile(r"certified Environment|Environment certified|certifies (revision|an Environment)|certified (list|revision)|"
                 r"AGENT_CERTIFIED_ENVIRONMENTS|certified-environments|revision #\d|\.lock\b", re.I)
check("the README's sections on the agent, its certification and its creation name no certified Environment, no revision list, no "
      "lock file and no old route", not [m.group(0) for p in PARTS.values() for m in OLD.finditer(p)],
      [m.group(0) for p in PARTS.values() for m in OLD.finditer(p)])
check("...and the whole README names neither the old route nor the old setting, and says certified of no Environment",
      not re.findall(r"certified-environments|AGENT_CERTIFIED_ENVIRONMENTS|certified Environment|Environment certified", README, re.I),
      re.findall(r"certified-environments|AGENT_CERTIFIED_ENVIRONMENTS|certified Environment|Environment certified", README, re.I))
agent_part = PARTS["The agent"]
check("The agent: a table row for each folder, with its title and its Environment",
      all(f"`{f}/`" in agent_part and f"`{OWN[f][1]}`" in agent_part and f"`{OWN[f][3]}`" in agent_part for f in FOLDERS),
      agent_part[:600])
PIP = {"langgraph": 'pip install "domino-agui[langgraph]==0.4.0"', "crewai": 'pip install "domino-agui[crewai]==0.4.0"',
       "domino-agui": 'pip install "domino-agui[loop]==0.4.0"'}   # each framework's pip line: the newest accepted stack
check("The agent: each framework's pip line (the helper library's extra), and the stack check before the agent loads",
      all(line in agent_part for line in PIP.values()) and "stack check" in agent_part, agent_part[-900:])
check("Certification: a stack is certified, not an Environment, the certification of each stack covers its ready-made agent, and "
      "a contract test is for own code", all(w in PARTS["Certification"] for w in (
          "stack", "stack check", "docs/certification/<framework>.md", "ready-made", "domino-agent contract")),
      PARTS["Certification"][:600])
create = PARTS["Create the agent"]
check("Create the agent: `domino-agent deploy` for each folder, with --dry-run first",
      all(f"domino-agent deploy {f}" in create and f"domino-agent deploy --dry-run {f}" in create for f in FOLDERS), create[:600])
check("Create the agent: domino-agent 0.11.0 or later, each reviewer as an editor in the wizard (a folder holds no person), and "
      "`domino-agent environments` for an Environment on another deployment",
      all(w in create for w in ("domino-agent 0.11.0", "Identity & sharing", "editor", "domino-agent environments")), create[:600])
check("Create the agent: how to connect a folder to an agent that exists, with the ID line that `domino-agent pull` writes",
      all(w in create for w in ("ID line", "domino-agent pull", "--agent", "Connected")), create[:600])
check("Create the agent: the check, with DOMINO_AGENT_SOURCE", "python tests/check_agent_folders.py" in create
      and "DOMINO_AGENT_SOURCE" in create, create[-800:])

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
