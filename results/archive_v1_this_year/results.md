# Results

46 cases, k=3 runs each. Detection = a finding names the object the planted mistake is on.

## 1. Headline

| Checker | Mistakes found | Semantic | Structural | False alarms on clean accounts |
|---|---|---|---|---|
| rules | 68% | 34% | 100% | 0 in 30 runs |
| llm_brief_only | 59% | 47% | 71% | 39 in 30 runs |
| llm_with_sources | 100% | 100% | 100% | 26 in 30 runs |

## 2. By mistake category

| Category | rules | llm_brief_only | llm_with_sources |
|---|---|---|---|
| contradiction | 71% | 71% | 100% |
| dangling_reference | 100% | 100% | 100% |
| misattributed | 88% | 39% | 100% |
| missing | 0% | 8% | 100% |
| unsupported | 30% | 80% | 100% |
| wrong_value | 78% | 49% | 100% |

## 3. Per mistake type (single-mistake cases)

| Mistake | Kind | rules | llm_brief_only | llm_with_sources |
|---|---|---|---|---|
| M01 customer commitment missing from plan | semantic | 0% | 33% | 100% |
| M02 task owned by someone who did not take it | semantic | 100% | 0% | 100% |
| M03 task nobody asked for | semantic | 100% | 100% | 100% |
| M04 task deadline differs from what was agreed | semantic | 0% | 0% | 100% |
| M05 go-live date differs from what the customer said | semantic | 0% | 0% | 100% |
| M06 usage drop blamed on something the sources do not show | semantic | 0% | 100% | 100% |
| M07 expansion signal is another company's news | semantic | 100% | 0% | 100% |
| M08 expansion signal with no basis in the news | semantic | 0% | 100% | 100% |
| M09 recommended action ignores a stated preference | semantic | 0% | 0% | 100% |
| M10 known risk left out of renewal summary | semantic | 0% | 0% | 100% |
| M11 unfinished task reported as done | semantic | 0% | 100% | 100% |
| M12 wrong person named as project lead | semantic | 0% | 100% | 100% |
| M13 renewal intent overstated | semantic | 0% | 100% | 100% |
| S01 evidence id does not exist | structural | 100% | 100% | 100% |
| S02 task owner is not a known person | structural | 100% | 100% | 100% |
| S03 task due before kickoff | structural | 100% | 33% | 100% |
| S04 renewal date differs from order form | structural | 100% | 0% | 100% |
| S05 days to renewal miscounted | structural | 100% | 100% | 100% |
| S06 ARR differs from order form | structural | 100% | 0% | 100% |
| S07 usage change percentage miscalculated | structural | 100% | 100% | 100% |
| S08 current usage average differs from usage data | structural | 100% | 0% | 100% |
| S09 health band does not match score | structural | 100% | 100% | 100% |
| S10 two tasks share one id | structural | 100% | 100% | 100% |
| S11 quiet power-user count differs from usage data | structural | 100% | 0% | 100% |
