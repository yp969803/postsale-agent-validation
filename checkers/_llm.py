"""Shared plumbing for the LLM checkers: call the Claude Code CLI as a subprocess (no API key needed).

Isolation and validity rules- Each call runs from a fresh EMPTY temp directory; the only input is the prompt text.
- Built-in tools are disabled (--tools ""), MCP servers ignored, slash commands/skills disabled, no session
  saved, and a minimal system prompt replaces the default one.
- No answer key, fault label or catalog text is ever put in a prompt; checkers only receive a case directory.
- A call is invalid (and excluded from rates) if the CLI reports more than 2 turns (a structured answer is
  normally 2), an error, a permission denial, another model, or no structured output.
"""
import json
import shutil
import subprocess
import tempfile

MODEL = "claude-sonnet-5-5"
EFFORT = "medium"
EXPECTED_TURNS = 2
TIMEOUT_S = 600
MAX_BUDGET_USD = "0.75"
CATEGORIES = ["missing", "wrong_value", "unsupported", "dangling_reference", "contradiction", "misattributed"]

FINDINGS_SCHEMA = {
    "type": "object",
    "properties": {"findings": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "object": {"type": "string"},
            "category": {"type": "string", "enum": CATEGORIES},
            "explanation": {"type": "string"},
            "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        },
        "required": ["object", "category", "explanation", "confidence"],
        "additionalProperties": False}}},
    "required": ["findings"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = ("You are a careful reviewer of account status briefs written by an AI agent for a customer "
                 "success team. You answer only with the structured findings requested. You have no tools and "
                 "no other files.")

CATEGORY_HELP = """Categories:
- missing: something that should be in the brief is absent
- wrong_value: a date, number, status or other value is incorrect
- unsupported: a claim, task or signal that is invented, or stronger than what the evidence says
- dangling_reference: refers to a person or evidence id that does not exist
- contradiction: the brief contradicts itself, a stated convention, or something the customer said
- misattributed: assigned to the wrong person, company or source"""

OBJECT_HELP = """The objects you can name are: "plan" (kickoff date, go-live date), each task id (for example \
T-07), "risk" (the usage metrics, health score and cause), each recommended action id (R1, R2), "renewal" \
(renewal date, ARR, people, intent and open risks) and "expansion". If the problem is that something is \
missing, name the closest object: "plan" for a missing task, "renewal" for a missing open risk."""

FINDING_HELP = """For each problem give: the id of the affected object, one category, a short explanation, and \
your confidence (low, medium or high).
The brief may or may not contain problems. Report only problems you believe are real; do not list anything you \
conclude is fine. If you find none, return an empty list."""


class ClaudeUnavailable(RuntimeError):
    pass


def preflight():
    if shutil.which("claude") is None:
        raise ClaudeUnavailable("The `claude` CLI was not found on PATH. Install Claude Code and run `claude` once "
                                "to log in. LLM checkers cannot run; the rules checker and scorer still work.")


def build_command():
    return ["claude", "-p", "--model", MODEL, "--effort", EFFORT, "--tools", "", "--strict-mcp-config",
            "--disable-slash-commands", "--no-session-persistence", "--system-prompt", SYSTEM_PROMPT,
            "--max-budget-usd", MAX_BUDGET_USD, "--output-format", "json",
            "--json-schema", json.dumps(FINDINGS_SCHEMA)]


def parse_result(stdout):
    """Turn CLI JSON stdout into (findings, invalid_reason, meta). Never repairs bad output."""
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        return [], "stdout is not JSON", {}
    usage = data.get("modelUsage") or {}
    meta = {"model": sorted(usage), "requested_model": MODEL, "effort": EFFORT,
            "cost_usd": data.get("total_cost_usd"), "num_turns": data.get("num_turns"),
            "duration_ms": data.get("duration_ms"), "stop_reason": data.get("stop_reason"),
            "input_tokens": sum(u.get("inputTokens", 0) for u in usage.values()),
            "output_tokens": sum(u.get("outputTokens", 0) for u in usage.values())}
    if data.get("is_error"):
        text = str(data.get("result", ""))
        if "login" in text.lower() or "not logged" in text.lower():
            raise ClaudeUnavailable(f"The claude CLI is not logged in ({text[:120]}). Run `claude` once to log in.")
        return [], f"cli error: {text[:200]}", meta
    if (data.get("num_turns") or 0) > EXPECTED_TURNS:
        return [], f"{data.get('num_turns')} turns (> {EXPECTED_TURNS}): tools may have been used", meta
    if data.get("permission_denials"):
        return [], f"permission denials: {data['permission_denials']}", meta
    if meta["model"] != [MODEL]:
        return [], f"unexpected model(s) {meta['model']}", meta
    out = data.get("structured_output")
    if not isinstance(out, dict) or not isinstance(out.get("findings"), list):
        return [], "no structured_output with findings", meta
    for f in out["findings"]:
        if not (isinstance(f, dict) and {"object", "category", "explanation", "confidence"} <= set(f)):
            return [], "malformed finding", meta
    return out["findings"], None, meta


def call_claude(prompt):
    """Run one review call from an empty temp dir. Returns a result dict for the runner."""
    preflight()
    with tempfile.TemporaryDirectory(prefix="llmcheck_") as empty:
        try:
            p = subprocess.run(build_command(), input=prompt, capture_output=True, text=True,
                               cwd=empty, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"findings": [], "invalid": True, "invalid_reason": "timeout", "meta": {}, "raw": "",
                    "prompt": prompt}
    findings, reason, meta = parse_result(p.stdout)
    if reason is None and p.returncode != 0:
        reason = f"exit status {p.returncode}"
    err = p.stderr.lower()
    if not p.stdout.strip() and any(w in err for w in ("not logged in", "please run /login", "authenticat")):
        raise ClaudeUnavailable(f"The claude CLI is not logged in or not authenticated: {p.stderr[:200]}")
    return {"findings": [] if reason else findings, "invalid": reason is not None, "invalid_reason": reason,
            "meta": meta, "raw": p.stdout, "stderr": p.stderr, "prompt": prompt}
