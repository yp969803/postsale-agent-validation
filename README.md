# Can you trust an AI agent's account brief? A test with planted mistakes

A post-sale agent turns a kickoff call into a launch plan, flags a usage drop, and writes the renewal story. A CSM acts on what it writes. If the brief gives the wrong renewal date, hands a task to the wrong person, or says a customer "confirmed" a renewal they only said they'd consider, the team stops trusting the agent. If the check on that brief cries wolf, they stop trusting the check.

**Goal:** measure how well a validation step catches mistakes in an agent's brief, and what makes it better. Start from a correct brief, plant a known mistake, run a checker, and score what it finds and what it falsely flags.

Everything is synthetic: fictional companies, people and numbers, and three checkers I wrote. It shows the method, not any real product's numbers. The answer key and scorer are separate from the checkers, so a real validation step can be scored the same way.

## The setup

Each case is a fictional account with two parts.

- **Sources**: the kickoff call transcript, six emails, the order form, weekly product usage, two news items, the roster and the conventions to apply (health bands, what "quiet" means).
- **Brief**: what an agent should write from those sources: a launch plan (tasks with owner, due date, status and evidence), a usage-risk alert, a renewal summary and an expansion signal.

46 cases, three runs each: 24 with one planted mistake, 12 with two to four, 10 clean. The sources are never altered, so they stay the ground truth. There are 24 kinds of mistake, 11 structural (provable by lookup or arithmetic) and 13 semantic (you have to read what people said). Some examples:

| Planted in the brief | Where the truth is |
|---|---|
| Renewal date is 31 days off | the order form |
| A task is owned by the security lead, who never took it | the kickoff transcript |
| "Executive sponsor has confirmed they intend to renew" | the sponsor said they'd decide after year one |
| Recommended workshop is on a Monday | the customer said no sessions on Mondays |
| The expansion signal is a different company's acquisition | the news item it cites |
| A customer commitment has no task | the transcript |

## Checkers

| Checker | Sees | How it works |
|---|---|---|
| `rules` | brief + sources | Exact lookups and arithmetic, plus three cheap text heuristics |
| `llm_brief_only` | brief | An LLM reviews the brief as written |
| `llm_with_sources` | brief + sources | The same LLM checks each claim against the evidence |

LLM checkers call `claude -p` with `claude-sonnet-5-5`, tools off, from an empty directory, and get a structured answer. Runs that used tools or came back malformed are excluded.

## Results

46 cases, 3 runs each (one with-sources run was invalid and excluded).

| Checker | Mistakes found | Semantic | Structural | False alarms on clean accounts |
|---|---|---|---|---|
| Fixed rules | 68% | 34% | 100% | 0 in 30 runs |
| LLM, brief only | 59% | 44% | 73% | 29 in 30 runs |
| LLM, brief + sources | 100% | 100% | 100% | 1 in 29 runs |

Structural: provable by lookup or arithmetic. Semantic: you have to read what people said.

- **Give the reviewer the sources.** The same LLM went from missing four in ten mistakes to missing none, and from flagging nearly every clean brief to almost none. On the 16 held-out cases it found all 16 mistakes, named the right category every time, and had no false alarms in 9 clean runs.
- **Without sources it can't be trusted either way.** It never caught a wrong renewal date, wrong ARR, wrong usage average or wrong quiet-user count, because nothing in the brief shows the right value. It also flagged one thing on almost every clean brief: that the vendor engineer, not the customer's security lead, owns the security questionnaire. That is a guess it cannot check.
- **Fixed rules catch every structural mistake and almost no semantic ones.** The three semantic mistakes they do catch (wrong owner, invented task, another company's news) are the ones their heuristics were written for, after I wrote the mistakes, so that score is generous. Nothing in them can notice a missing commitment, a wrong deadline, an overstated intent or an action that ignores a stated preference.
- On the 34 development cases, 88% of the with-sources detections also had the right category label; the rest named the right object under a different label.
- Full per-mistake table: [results/results.md](results/results.md).

### History that affects the numbers

A first full run scored with-sources at 100% but with 26 false alarms in 30 clean runs. Twenty came from my own clean brief saying a team would be integrated "this year" when the news said "over the coming quarters". The checker was right. I fixed the wording, made one recommendation cite the usage data too, and re-ran everything. I made that fix after seeing the first run's results on all cases, including the held-out ones, so the held-out split is not fully blind. The first run is kept in `results/archive_v1_this_year/`.

## Why this domain

The four sections of the brief mirror the work a post-sale agent does: a plan from the kickoff, a risk alert from usage, an expansion signal from outside news, and a renewal summary at the end. Each has a source of truth a reviewer can check against. Some mistakes can only be caught that way: a brief-only reviewer cannot know the real renewal date.

## Limits

- Synthetic accounts and my own brief format. Not any company's data or agent output.
- Every account has the same structure; names, dates, numbers and task ids vary. A real agent's mistakes will be messier.
- 24 kinds of mistake I chose, 12 held-out cases, one model, three runs per case.
- The rules checker's heuristics were written after the mistakes.

## Reproduce

```bash
bash demo.sh              # tests, regenerate cases, rules checker, results.md (no paid calls)
RUN_LLM=1 bash demo.sh    # also runs both LLM checkers (276 `claude -p` calls)
```

Needs Python 3 and PyYAML. The LLM checkers also need the `claude` CLI, logged in; without it they stop with a message and the rest still runs.

## Layout

- `account.py`: builds a clean account (sources + brief) from a seed
- `faults.py`: the 24 planted mistakes
- `generate.py`: writes `cases/case_XX/{brief,sources}.yaml`, the answer key `cases/ground_truth.json` and the split; verifies every case
- `checkers/`: `rules.py`, `llm_brief_only.py`, `llm_with_sources.py`, `_llm.py`
- `run_checkers.py`, `make_results.py`: run checkers and score them with `score.py`
- `tests/`
