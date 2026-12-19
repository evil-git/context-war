"""Score 24 frozen synthetic placement packets against v5 and the current engine.

Run python3 challenge.py from the release directory. Output is Markdown.
Use --check to return a nonzero status for regressions or invalid responses.
"""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

import engine
from benchmark import v5
from test_engine import score

SOURCE = Path(__file__).resolve().parent / "benchmark" / "challenge.json"
SHA256 = "e8d3a58d681f16a1e1fc3bda356d666af2bbe7a0d803038a18ab0b41c60bef86"
DECISIONS = ("eligible", "ineligible", "insufficient_info")


def valid_ids(values, ids):
    return (type(values) is list and 1 <= len(values) <= 5
            and all(type(x) is str and x in ids for x in values)
            and len(set(values)) == len(values))


def load_cases():
    raw = SOURCE.read_bytes()
    if sha256(raw).hexdigest() != SHA256:
        raise ValueError("Frozen challenge checksum mismatch")
    rows = json.loads(raw)
    if len(rows) != 24 or len({row["packet"]["case_id"] for row in rows}) != 24:
        raise ValueError("Expected 24 distinct challenge packets")
    for row in rows:
        packet, gold = row["packet"], row["expected"]
        ids = {doc["id"] for doc in packet["documents"]}
        if (len(ids) != 30 or len(packet["documents"]) != len(ids)
                or gold["decision"] not in DECISIONS or not gold["evidence"]
                or not all(valid_ids(x, ids) for x in gold["evidence"])):
            raise ValueError(f"Malformed challenge packet {packet['case_id']}")
    return rows


def describe(decision, proofs):
    return decision + " " + " or ".join("[" + ", ".join(p) + "]" for p in proofs)


def evaluate(module, row):
    packet, gold = row["packet"], row["expected"]
    ids = {doc["id"] for doc in packet["documents"]}
    answer, _ = module.solve(deepcopy(packet))
    valid = (type(answer) is dict and set(answer) == {"decision", "evidence"}
             and answer["decision"] in DECISIONS and valid_ids(answer["evidence"], ids))
    if not valid:
        return dict(valid=False, decision=0, evidence=0, total=0,
                    text="Invalid " + json.dumps(answer, ensure_ascii=False))
    points = score(answer, ids, gold["decision"], *gold["evidence"])
    d = 40 * (answer["decision"] == gold["decision"])
    return dict(valid=True, decision=d, evidence=points-d, total=points,
                text=describe(answer["decision"], [answer["evidence"]]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = load_cases()
    stats = {"v5": [], "Current": []}
    regressions, failures = [], []
    print("# Synthetic challenge")
    print()
    print("AI-authored regression cases. Scores use local expected proofs.")
    print("Each result shows the decision, citations and total points out of 100.")
    print()
    print("| Case | Expected | v5 | Current | Change |")
    print("|---|---|---|---|---|")
    for row in rows:
        name = row["packet"]["case_id"]
        gold = row["expected"]
        a, b = (evaluate(module, row) for module in (v5, engine))
        stats["v5"].append(a)
        stats["Current"].append(b)
        if not b["valid"]:
            failures.append(name)
        # Check both components because improving one can hide losses in the other.
        lost = [k for k in ("decision", "evidence") if b[k] < a[k]]
        if lost:
            regressions.append(name)
        cells = [name + " · " + row["label"], describe(gold["decision"], gold["evidence"])]
        cells.extend(f"{r['text']} ({r['total']:.2f})" for r in (a, b))
        delta = f"{b['total'] - a['total']:+.2f}"
        cells.append(delta + (" · lower " + ", ".join(lost) if lost else ""))
        print("| " + " | ".join(cells) + " |")
    print()
    print("| Version | Correct decisions | Exact proofs | Mean evidence / 60 | Mean total / 100 |")
    print("|---|---:|---:|---:|---:|")
    for name, scores in stats.items():
        correct = sum(r["decision"] == 40 for r in scores)
        exact = sum(r["evidence"] == 60 for r in scores)
        evidence = mean(r["evidence"] for r in scores)
        total = mean(r["total"] for r in scores)
        print(f"| {name} | {correct}/{len(rows)} | {exact}/{len(rows)} | {evidence:.3f} | {total:.3f} |")
    print()
    print("Cases with a lower decision or evidence score — " + (", ".join(regressions) or "none"))
    print()
    print("Invalid current answers — " + (", ".join(failures) or "none"))
    return int(args.check and bool(regressions or failures))


if __name__ == "__main__":
    raise SystemExit(main())
