#!/usr/bin/env python3
"""LLM reviewer that sees the brief AND the sources it was written from. Calls `claude -p` (see _llm.py).

Usage: python3 checkers/llm_with_sources.py cases/case_01   (makes one real call)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checkers import _llm  # noqa: E402

NAME = "llm_with_sources"
preflight = _llm.preflight

PROMPT = """Below is an account status brief, as YAML, written by an AI agent for a customer success team after \
a B2B software sale. It has a launch plan taken from a kickoff call, a usage-risk alert, a renewal summary and an \
expansion signal. Tasks and claims cite evidence ids (u = kickoff call line, e = email, n = news item, plus \
"contract" and "usage"). After the brief are the sources it was written from: the kickoff transcript, emails, news, \
the order form, usage data, the roster and the conventions to apply.

Check every claim in the brief against the sources. Look for mistakes of any kind: wrong dates, numbers, owners or \
statuses; commitments or risks the sources show that the brief leaves out; claims the sources do not support or that \
are stronger than the sources say; evidence that does not say what is claimed; and recommendations that go against \
something the customer said. A claim can be wrong even when the brief is internally consistent.

{category_help}

{object_help}

{finding_help}

=== BRIEF ===
{brief}

=== SOURCES ===
{sources}
"""


def build_prompt(brief_text, sources_text):
    return PROMPT.format(category_help=_llm.CATEGORY_HELP, object_help=_llm.OBJECT_HELP,
                         finding_help=_llm.FINDING_HELP, brief=brief_text, sources=sources_text)


def run(case_dir):
    d = Path(case_dir)
    return _llm.call_claude(build_prompt((d / "brief.yaml").read_text(), (d / "sources.yaml").read_text()))


if __name__ == "__main__":
    res = run(sys.argv[1])
    res.pop("raw", None), res.pop("prompt", None)
    print(json.dumps(res, indent=2))
