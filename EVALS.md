# jd-fit eval plan

Status: plan v1, 2026-12-19. Nothing below is built yet. Lines marked **(proposed)** are my suggestions and need your confirmation or a change.

## 1. What the scorer does

- Input: one resume and one job description (JD), both as `.txt`.
- An LLM judges the fit and returns a score from 0 to 100.
- Category from the score: **high** if the score is above 80, **medium** from 40 to 80 inclusive, **low** below 40.
- For each pair it prints the score and category, 3 positives, 3 negatives, and one point that needs human review.
- If the LLM call fails or no score comes back, the pair is marked for human review, and the error message is shown.
- Category is assigned by code from the score, not by the LLM so the same score always gives the same category.
- The LLM returns JSON (score, positives, negatives, review note) so the script reads the score from a field and not from free text.

## 2. Ship criterion (pilot)

The scorer is good enough to roll out when, on the held-out test pairs, all of these hold:

- **Pilot size:** 30 pairs, 10 each of high, medium and low fit, labelled by humans. With only 10 high-fit pairs, one miss moves recall by 10 points, so a pass is a signal, not proof.
- **High fit recall at least 90%** (a missed good candidate costs more).
- **High fit precision at least 60%**.
- **Each category correct at least 90% of the time** against the human label.
- **Stable:** at most 10% of pairs change category across the 10 runs **(proposed)**.
- **Reliable:** at most 5% of calls fail **(proposed)**. Failed calls are counted and reported, never silently dropped.

Open questions:
- Where do 80 and 40 come from? Today the strong JD scores about 42, so threshold 80 would call nothing "high". Choose the cutoffs on a tuning set, then measure on a separate held-out set.
- Real applicants are probably mostly not high-fit. Equal thirds make precision look better than it will in use. Note the expected real mix here: ______

## 3. Test data

- Inputs: `samples/` (resume and JD files), unchanged. They never contain the answer.
- Labels: one file, `labels.csv`, with columns `pair_id, resume_file, jd_file, label_a, label_b`. Two people label each pair before any scorer run. Where they disagree, mark the pair as ambiguous and track it as its own group.
- Edge cases to include: right skills but experience level off, very verbose resume, candidate from a competitor, empty or irrelevant input, very long input, and new roles (AI engineer, forward-deployed engineer) where even humans disagree.

## 4. Eval script

1. Read `labels.csv`.
2. For each pair, run the scorer 10 times. Save one row per run to `results.csv`: pair id, run number, score, category, error (if any).
3. Per pair, take the **most common category across its runs** as the pair's result. Also keep the per-run precision and recall, and report their range.
4. Compute: confusion matrix for high fit, precision and recall for high fit, accuracy per category, flip rate per pair and overall, and failed-call rate.
5. Compare each number with section 2 and print PASS or FAIL for each line. Overall PASS only if every line passes.
6. Failed calls: count them, list them for human review, and apply the 5% reliability limit.

## 5. Baseline, run by hand on 2026-12-05 (from `eval.md`)

| JD | Run 1 | Run 2 |
| --- | --- | --- |
| Strong | 42 | 42 |
| Medium | 35 | 35 |
| Poor | 4 | 3 |

The ranking held, but the scores do not match the categories above (strong would be "low").

## 6. Prediction before running

I expect the scorer to get this one wrong: new roles such as AI engineer or forward-deployed engineer, where JDs and resumes are hard to match and humans disagree. Reason: there is no agreed answer to measure against.
