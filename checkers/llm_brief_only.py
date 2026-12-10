#!/usr/bin/env python3
"""LLM reviewer that sees only the brief. Calls `claude -p` (see _llm.py).

Usage: python3 checkers/llm_brief_only.py cases/case_01   (makes one real call)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checkers import _llm  # noqa: E402

NAME = "llm_brief_only"
preflight = _llm.preflight

PROMPT = """Below is an account status brief, as YAML, written by an AI agent for a customer success team after \
a B2B software sale. It has a launch plan taken from a kickoff call, a usage-risk alert, a renewal summary and an \
expansion signal. Tasks and claims cite evidence ids (u = kickoff call line, e = email, n = news item); you cannot \
see that evidence.

Review the brief for mistakes of any kind: values that are inconsistent with each other, impossible dates or \
numbers, people in the wrong role, claims that look invented or overstated, and anything else that looks wrong. \
Report only what you can tell from the brief itself.

{category_help}

{object_help}

{finding_help}

=== BRIEF ===
{brief}
"""


def build_prompt(brief_text):
    return PROMPT.format(category_help=_llm.CATEGORY_HELP, object_help=_llm.OBJECT_HELP,
                         finding_help=_llm.FINDING_HELP, brief=brief_text)


def run(case_dir):
    return _llm.call_claude(build_prompt((Path(case_dir) / "brief.yaml").read_text()))


if __name__ == "__main__":
    res = run(sys.argv[1])
    res.pop("raw", None), res.pop("prompt", None)
    print(json.dumps(res, indent=2))
