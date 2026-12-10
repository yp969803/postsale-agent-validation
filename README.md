# Can you trust an AI agent's account brief?

I plant known mistakes in post-sale account briefs and measure how well a reviewer catches them, and how often it cries wolf.

Agents that turn kickoff calls into launch plans, flag usage drops and write renewal summaries are only useful if the team trusts what they write. A wrong renewal date, a task given to the wrong person, or a renewal "confirmed" that the customer only said they'd consider costs that trust.

## Result

| Reviewer | Planted mistakes found | False alarms on clean briefs |
|---|---|---|
| Fixed rules | 68% | 0 in 30 runs |
| LLM that sees only the brief | 59% | 29 in 30 runs |
| LLM that sees the brief and the sources | **100%** | **1 in 29 runs** |

- **A reviewer needs the evidence.** The same model went from missing four in ten mistakes to missing none once it could check the brief against the kickoff transcript, emails, order form and usage data.
- **Without it, it can't be trusted either way.** It never caught a wrong renewal date, ARR or usage figure, and it flagged nearly every clean brief.
- **Rules are good at arithmetic only.** They caught every structural mistake but almost none that need reading what people said.

46 cases, 3 runs each, model `claude-sonnet-5-5`. Full tables by mistake type: [results/results.md](results/results.md).

## How it works

1. Generate a fictional account: kickoff transcript, six emails, order form, weekly usage, two news items.
2. Write the correct brief from it: launch plan, usage-risk alert, renewal summary, expansion signal.
3. Plant one to four of 24 known mistakes in the brief. The sources are never changed.
4. Run each reviewer and score it against the answer key.

| Planted in the brief | The truth is in |
|---|---|
| Renewal date is 31 days off | the order form |
| Task owned by someone who never took it | the kickoff transcript |
| "Sponsor has confirmed they will renew" | the sponsor said they'd decide after year one |
| Workshop proposed for a Monday | the customer said no sessions on Mondays |
| Expansion signal is another company's acquisition | the news item it cites |
| A customer commitment has no task | the transcript |

11 mistake types are structural (provable by lookup or arithmetic) and 13 are semantic (you have to read the text). 24 cases have one mistake, 12 have two to four, and 10 are clean.

## Limits

- Synthetic data and my own brief format, not any company's agent output. It shows the method, not anyone's real numbers.
- Every account has the same structure; names, dates, numbers and ids vary. Real mistakes are messier.
- One model, 24 mistake types I chose, three runs per case.
- The rules' text heuristics were written after the mistakes, so their semantic score is generous.
- A first run showed 26 false alarms in 30 clean runs, because my own correct brief said "this year" where the news said "coming quarters". I fixed it and re-ran everything. I made that fix after seeing results on all cases, so the held-out split is not fully blind. The first run is in `results/archive_v1_this_year/`.

## Run it

```bash
bash demo.sh              # tests, regenerate cases, rules checker, results (no paid calls)
RUN_LLM=1 bash demo.sh    # also both LLM reviewers (276 `claude -p` calls, about $5)
```

Needs Python 3 and PyYAML. The LLM reviewers also need the `claude` CLI, logged in.

## Layout

`account.py` builds an account, `faults.py` holds the 24 mistakes, `generate.py` writes `cases/` and the answer key, `checkers/` holds the three reviewers, `run_checkers.py` and `make_results.py` run and score them (`score.py`), `tests/` checks it all.
