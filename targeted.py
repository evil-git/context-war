"""Measure deliberately targeted development checks, not held-out accuracy."""

from collections import defaultdict
from benchmark import v5
from engine import solve
from test_engine import packet, score
from test_reasoning import Reasoning


def measure():
    observed = defaultdict(list)

    class Collect(Reasoning):
        def check_case(self, docs, label, ids):
            row = []
            for run in (v5.solve, solve):
                answer = run(packet(docs))[0]
                row.append(
                    (answer["decision"] == label, score(answer, docs, label, ids))
                )
            observed[self._testMethodName].append(row)

    for name, method in vars(Reasoning).items():
        if name.startswith("test_"):
            method(Collect(name))
    print("Cases defined through check_case in test_reasoning.py")
    print(
        "Group / count / correct v5 / correct current / mean points v5 / mean points current"
    )
    total = [pair for group in observed.values() for pair in group]
    for name, rows in [*observed.items(), ("All targeted", total)]:
        a, b = zip(*rows)
        print(
            name,
            len(rows),
            sum(x[0] for x in a),
            sum(x[0] for x in b),
            round(sum(x[1] for x in a) / len(rows), 2),
            round(sum(x[1] for x in b) / len(rows), 2),
        )
    if not all(b[1] == 100 for a, b in total):
        raise SystemExit("Mismatch in targeted checks")


if __name__ == "__main__":
    measure()
