"""Targeted development checks for extraction and provenance."""

import unittest
from engine import solve
from test_engine import E, I, U, packet


class Reasoning(unittest.TestCase):
    def check_case(self, docs, label, ids):
        got, explanation = solve(packet(docs))
        self.assertEqual(got, dict(decision=label, evidence=sorted(ids)), explanation)

    def test_authority(self):
        for source in (
            "WhatsApp",
            "Unofficial student forum",
            "Group chat",
            "Telegram",
        ):
            self.check_case(
                dict(
                    p="Final policy CGPA 7",
                    g="CGPA 7.5",
                    x=source + ": Final policy supersedes draft. CGPA 9",
                ),
                E,
                "pg",
            )
        self.check_case(
            dict(
                p="Final policy supersedes the previous draft: CGPA 7",
                g="CGPA 7.5",
                x="Draft policy CGPA 9",
            ),
            E,
            "pg",
        )

    def test_corrections(self):
        base = dict(p="Policy: CGPA 7", g="CGPA 7.5")
        for text in (
            "Earlier CGPA 7.5 should read 6.5",
            "CGPA 7.5 → 6.5",
            "CGPA was 7.5, now 6.5",
            "CGPA should be 6.5, not 7.5",
        ):
            with self.subTest(text=text):
                self.check_case(dict(base, c="Official correction: " + text), I, "pc")

    def test_fields(self):
        for sep in (". ", "\n", " | ", "; ", ", ", " and "):
            self.check_case(
                dict(
                    p="Criteria: minimum CGPA 7" + sep + "No active backlogs",
                    g="Mira CGPA 7.20" + sep + "No active backlogs",
                ),
                E,
                "pg",
            )
        for text in ("Cleared backlogs: 2", "Past backlogs: 1", "Previous arrears: 1"):
            self.check_case(dict(p="Policy: no active backlogs", x=text), U, "p")
        self.check_case(
            dict(
                p="Policy: zero active backlogs",
                x="Past backlogs: 2. Active backlogs: 0",
            ),
            E,
            "px",
        )

    def test_branches(self):
        for eligibility in (
            "Eligible branches: CSE or ECE",
            "Only CSE and ECE students are eligible",
            "Branches allowed: Computer Science, ECE",
        ):
            with self.subTest(eligibility=eligibility):
                p = "Final policy: " + eligibility + "; CGPA at least 7"
                self.check_case(dict(p=p, a="Branch CSE, CGPA 8"), E, "pa")
                self.check_case(dict(p=p, a="Branch IT, CGPA 8"), I, "pa")
        self.check_case(
            dict(p="Policy: CGPA 7 or attendance 90%", a="CGPA 6.8, attendance 94%"),
            U,
            "p",
        )

    def test_identity(self):
        for name in ("Mina", "Mira Shah", "Amira"):
            self.check_case(
                dict(
                    p="Policy: minimum CGPA 7", a=f"Student record for {name}: CGPA 8"
                ),
                U,
                "p",
            )
            self.check_case(
                dict(p="Policy: no active backlogs", a=f"{name}: 0 active backlogs"),
                U,
                "p",
            )
        self.check_case(
            dict(
                p="Final policy for Vega: CGPA 7",
                a="Record for Mira: CGPA 8",
                x="Final policy for Vesta: CGPA 9",
            ),
            E,
            "pa",
        )

    def test_precision_and_limits(self):
        for text in (
            "No active backlogs allowed",
            "Active backlogs are not permitted",
            "Backlogs: nil",
        ):
            self.check_case(dict(p="Final policy: " + text, a="Backlogs: 1"), I, "pa")
        self.check_case(
            dict(p="Policy: batch of 2028", a="Graduation year: 2027"), I, "pa"
        )
        self.check_case(
            dict(p="Policy: CGPA of 7.00 or more", a="CGPA: 6.99999/10"), I, "pa"
        )
        self.check_case(dict(p="Policy: CGPA 7", a="CGPA: 7.25/10"), E, "pa")
        self.check_case(
            dict(p="Policy: attendance >= 80%", a="Attendance: 110%"), U, "p"
        )

    def test_structured(self):
        data = packet(dict(p="CGPA 7", a="CGPA 8", c="CGPA 6", m="CGPA 2"))
        for doc, kind in zip(
            data["docs"],
            [
                "final_policy",
                "official_record",
                "official_correction",
                "student_message",
            ],
        ):
            doc["type"] = kind
        self.assertEqual(solve(data)[0], dict(decision=I, evidence=["c", "p"]))

    def test_provenance(self):
        answer, detail = solve(
            packet(
                dict(
                    p="Final policy CGPA 7",
                    r="CGPA 8",
                    c="Official correction: CGPA 6.5",
                )
            )
        )
        self.assertEqual(set(answer), {"decision", "evidence"})
        self.assertEqual(detail["basis"], "disqualifier")
        self.assertEqual(detail["labels"]["r"], "Earlier record")
        self.assertEqual(
            detail["checks"][0]["observations"], [dict(value="6.5", ids=["c"])]
        )
        _, detail = solve(packet(dict(p="Policy CGPA 7", x="CGPA 7.2", y="CGPA 7.9")))
        self.assertEqual(len(detail["checks"][0]["observations"]), 2)
        self.assertEqual(detail["checks"][0]["result"], "Conflict")

    def test_word_boundaries(self):
        for text in ["One active backlog", "Three active backlogs"]:
            self.check_case(
                dict(p="Final policy: zero active backlogs", a=text), I, "pa"
            )
        self.check_case(
            dict(p="Policy: no active backlogs", a="Backlog status: NIL"), E, "pa"
        )
        self.check_case(
            dict(p="CGPA must be greater than or equal to 7", a="CGPA 7"), E, "pa"
        )
