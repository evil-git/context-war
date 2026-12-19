import unittest
from engine import solve


def score(answer, packet, decision, *gold):
    ids = answer.get("evidence")
    if (
        answer.get("decision") not in ("eligible", "ineligible", "insufficient_info")
        or type(ids) != list
        or not 1 <= len(ids) <= 5
        or any(type(i) != str or i not in packet for i in ids)
        or len(set(ids)) != len(ids)
    ):
        return 0
    return 40 * (answer["decision"] == decision) + max(
        120 * len(set(ids) & set(g)) / (len(ids) + len(g)) for g in gold
    )


def packet(d):
    return dict(
        caseId="run",
        query="Is Mira eligible for Vega?",
        docs=[dict(docId=k, content=v) for k, v in d.items()],
    )


P = "Final policy: minimum CGPA 7.0 and zero active backlogs"
A = dict(p=P, a="Mira CGPA 7.2", b="Mira has no active backlogs")
E, I, U = "eligible", "ineligible", "insufficient_info"
cases = [
    (
        dict(
            p="Final policy: eligible branches CSE, ECE; CGPA >= 7",
            a="Branch CSE, CGPA 8",
        ),
        E,
        "pa",
    ),
    (dict(p="Final policy: eligible branches CSE, ECE", a="Branch civil"), I, "pa"),
    (
        dict(p="Final policy: minimum CGPA 7 and internship required", a="CGPA 8"),
        U,
        "p",
    ),
    (A, E, "pab"),
    (dict(A, a="CGPA 6.99"), I, "pa"),
    (dict(A, b="Active backlogs: 1"), I, "pb"),
    (dict(A, b="1 backlog", a="CGPA 5"), I, "pa", "pb"),
    (dict(A, c="Official correction: CGPA revised from 7.2 to 6.8"), I, "pc"),
    (
        dict(A, c="Official correction: CGPA 6.8", d="Official correction: CGPA 7.2"),
        U,
        "pcd",
    ),
    (dict(A, c="CGPA 6.8"), U, "pac"),
    (dict(A, c="CGPA 6.8", b="2 backlogs"), I, "pb"),
    (
        dict(
            A, d="Draft policy CGPA 8", w="WhatsApp: CGPA 2", x="Policy: attendance 95%"
        ),
        E,
        "pab",
    ),
    (dict(p=P, a="CGPA 7"), U, "p"),
    (dict(p=P, a="CGPA 6"), I, "pa"),
    (dict(A, c="CGPA 7.2 and no backlogs"), E, "pc"),
    (
        dict(
            p="अंतिम नीति: सीजीपीए ≥ 7 और शून्य बैकलॉग",
            a="सीजीपीए 7.2",
            b="शून्य बैकलॉग",
        ),
        E,
        "pab",
    ),
    (
        dict(p="Rules: attendance >= 75%, batch 2027", a="Attendance 78%, batch 2027"),
        E,
        "pa",
    ),
    (dict(A, p="Final policy CGPA > 7.2"), I, "pa"),
    (dict(A, c="Final policy CGPA 8"), U, "pc"),
    (dict(A, **{str(i): "Group chat CGPA 0" for i in range(27)}), E, "pab"),
]


class Tests(unittest.TestCase):
    def test_scores(self):
        for d, label, *gold in cases:
            with self.subTest(d=d):
                for order in [d, dict(reversed(d.items()))]:
                    result, detail = solve(packet(order))
                    self.assertEqual(
                        score(result, d, label, *gold), 100, (result, detail)
                    )

    def test_invalid(self):
        for ids in [[], None, ["p", "p"], ["z"], list("abcdef")]:
            self.assertEqual(
                score(dict(evidence=ids, decision=E), "abcdefp", E, "p"), 0
            )
        for docs in [[], [{}], packet(A)["docs"] * 2]:
            with self.assertRaises(ValueError):
                solve(dict(packet(A), docs=docs))

    def test_scope(self):
        data = packet(dict(A, x="CGPA 2"))
        data["docs"][-1]["student"] = "Nina"
        self.assertEqual(solve(data)[0]["decision"], E)
