"""Runs the jd-fit eval described in EVALS.md.

Usage:
    python eval.py                       # real run: 10 runs per pair, labels.csv
    python eval.py --runs 2              # cheaper trial
    python eval.py --dry-run             # fake scorer, no API calls (tests the logic)

labels.csv columns: pair_id, resume_file, jd_file, label_a, label_b
(file paths are relative to labels.csv; labels are high, medium or low).
"""
import argparse
import csv
import random
from collections import Counter
from pathlib import Path

from scorer import category, score_pair

CATEGORIES = ["high", "medium", "low"]

# Ship criterion from EVALS.md section 2.
MIN_RECALL = 0.90
MIN_PRECISION = 0.60
MIN_CATEGORY_ACCURACY = 0.90
MAX_FLIP_RATE = 0.10
MAX_FAIL_RATE = 0.05


def load_labels(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for key in ("label_a", "label_b"):
            r[key] = r[key].strip().lower()
            if r[key] not in CATEGORIES:
                raise SystemExit(f"{path}: pair {r['pair_id']} has bad {key}: {r[key]!r}")
    return rows


def fake_score_pair(label: str, rng: random.Random) -> dict:
    """Dry-run stand-in: scores centred on the label, with noise and rare failures."""
    if rng.random() < 0.02:
        return {"error": "LLM call failed: FakeError"}
    centre = {"high": 88, "medium": 60, "low": 20}[label]
    score = max(0, min(100, rng.gauss(centre, 9)))
    return {"score": score, "category": category(score)}


def ratio(num: int, den: int):
    return num / den if den else None


def pct(x) -> str:
    return "n/a" if x is None else f"{x * 100:.0f}%"


def high_metrics(pairs: list[tuple[str, str | None]]) -> tuple[int, int, int, int]:
    """pairs = (human label, predicted category or None). Returns TP, FP, FN, TN for 'high'."""
    tp = sum(1 for h, p in pairs if h == "high" and p == "high")
    fp = sum(1 for h, p in pairs if h != "high" and p == "high")
    fn = sum(1 for h, p in pairs if h == "high" and p != "high")  # includes failed pairs
    tn = sum(1 for h, p in pairs if h != "high" and p != "high")
    return tp, fp, fn, tn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="labels.csv")
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--out", default="results.csv")
    ap.add_argument("--dry-run", action="store_true", help="fake scorer, no API calls")
    args = ap.parse_args()

    labels_path = Path(args.labels)
    base = labels_path.parent
    rows = load_labels(labels_path)
    rng = random.Random(0)

    # 1. Run every pair `runs` times and record each run.
    results = []  # one dict per run
    for i, r in enumerate(rows, 1):
        resume = (base / r["resume_file"]).read_text()
        jd = (base / r["jd_file"]).read_text()
        for run in range(1, args.runs + 1):
            if args.dry_run:
                out = fake_score_pair(r["label_a"], rng)
            else:
                out = score_pair(resume, jd)
            results.append({
                "pair_id": r["pair_id"], "run": run,
                "score": out.get("score", ""), "category": out.get("category", ""),
                "error": out.get("error", ""),
            })
        print(f"  scored pair {i}/{len(rows)}: {r['pair_id']}")

    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["pair_id", "run", "score", "category", "error"])
        w.writeheader()
        w.writerows(results)

    # 2. One result per pair: the most common category across successful runs.
    #    Ties go to whichever category was seen first. A pair with no successful run gets None.
    by_pair = {}
    for res in results:
        by_pair.setdefault(res["pair_id"], []).append(res)

    ambiguous, scored = [], []  # ambiguous = the two human labels disagree
    flips, failed_pairs = 0, []
    for r in rows:
        runs = by_pair[r["pair_id"]]
        cats = [x["category"] for x in runs if x["category"]]
        predicted = Counter(cats).most_common(1)[0][0] if cats else None
        if len(set(cats)) > 1:
            flips += 1
        if not cats:
            failed_pairs.append(r["pair_id"])
        if r["label_a"] != r["label_b"]:
            ambiguous.append(r["pair_id"])
        else:
            scored.append((r["label_a"], predicted))

    # 3. Metrics.
    total_calls = len(results)
    failed_calls = sum(1 for x in results if x["error"])
    fail_rate = ratio(failed_calls, total_calls)
    flip_rate = ratio(flips, len(rows))

    tp, fp, fn, tn = high_metrics(scored)
    precision, recall = ratio(tp, tp + fp), ratio(tp, tp + fn)

    cat_acc = {}
    for c in CATEGORIES:
        mine = [(h, p) for h, p in scored if h == c]
        cat_acc[c] = ratio(sum(1 for h, p in mine if p == h), len(mine))

    # Per-run precision and recall, to show how much they move between runs.
    labelled = {r["pair_id"]: r["label_a"] for r in rows if r["label_a"] == r["label_b"]}
    per_run = []
    for run in range(1, args.runs + 1):
        pairs = [(labelled[x["pair_id"]], x["category"] or None)
                 for x in results if x["run"] == run and x["pair_id"] in labelled]
        a, b, c, _ = high_metrics(pairs)
        per_run.append((ratio(a, a + b), ratio(a, a + c)))

    def span(values):
        vals = [v for v in values if v is not None]
        return f"{pct(min(vals))} to {pct(max(vals))}" if vals else "n/a"

    # 4. Report and verdict.
    print("\n=== jd-fit eval ===" + ("  (DRY RUN: fake scorer)" if args.dry_run else ""))
    print(f"pairs: {len(rows)}  runs per pair: {args.runs}  calls: {total_calls}")
    print(f"ambiguous pairs (humans disagree, excluded from metrics): {len(ambiguous)} {ambiguous}")
    print(f"high fit confusion matrix: TP={tp} FP={fp} FN={fn} TN={tn}")
    print(f"per-run precision range: {span(p for p, _ in per_run)}")
    print(f"per-run recall range:    {span(r for _, r in per_run)}\n")

    def check(name, value, ok):
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {pct(value)}")
        return ok

    checks = [
        check(f"high recall >= {MIN_RECALL:.0%}", recall, recall is not None and recall >= MIN_RECALL),
        check(f"high precision >= {MIN_PRECISION:.0%}", precision,
              precision is not None and precision >= MIN_PRECISION),
    ]
    for c in CATEGORIES:
        checks.append(check(f"{c} accuracy >= {MIN_CATEGORY_ACCURACY:.0%}", cat_acc[c],
                            cat_acc[c] is not None and cat_acc[c] >= MIN_CATEGORY_ACCURACY))
    checks.append(check(f"flip rate <= {MAX_FLIP_RATE:.0%}", flip_rate,
                        flip_rate is not None and flip_rate <= MAX_FLIP_RATE))
    checks.append(check(f"failed-call rate <= {MAX_FAIL_RATE:.0%}", fail_rate,
                        fail_rate is not None and fail_rate <= MAX_FAIL_RATE))

    if failed_pairs:
        print(f"\nHuman review needed, every run failed: {failed_pairs}")
    errors = Counter(x["error"] for x in results if x["error"])
    for msg, n in errors.most_common(3):
        print(f"  {n} x {msg}")

    print(f"\nOVERALL: {'PASS' if all(checks) else 'FAIL'}  (results saved to {args.out})")
    print("Note: a pass on a small pilot set is a signal, not proof (see EVALS.md section 2).")


if __name__ == "__main__":
    main()
