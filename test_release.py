import unittest
from engine import solve
from test_engine import packet

class ReleaseTests(unittest.TestCase):
    def test_compressed_witnesses(self):
        docs = {"P":"Policy: CGPA 7, attendance >= 75%, zero backlogs, batch 2027"}
        for i in range(32):
            for j, text in enumerate(["CGPA 8", "Attendance 85%", "No backlogs", "Batch 2027"]):
                docs[f"{i}-{j}"]=text
        docs["Z"]="CGPA 8, attendance 85%, no backlogs, batch 2027"
        self.assertEqual(solve(packet(docs))[0],dict(decision="eligible",evidence=["P","Z"]))

    def test_negated_limit(self):
        for value,expected in [(1,"eligible"),(2,"ineligible")]:
            docs=dict(x="Rules: backlogs cannot exceed 1",y=f"Backlogs: {value}")
            self.assertEqual(solve(packet(docs))[0]["decision"],expected)

    def test_missing_threshold(self):
        docs=dict(x="Policy: CGPA 7, attendance to be confirmed",y="CGPA 8")
        self.assertEqual(solve(packet(docs))[0]["decision"],"insufficient_info")

    def test_tag_boundaries(self):
        data=packet(dict(x="Rules: CGPA 7",y="CGPA 8"))
        data["docs"][1]["student"]="Mir"
        self.assertEqual(solve(data)[0]["decision"],"insufficient_info")

    def test_clearance_scope(self):
        policy = "Rules: zero live backlogs"
        for text,label in [
            ("Mira has cleared all backlogs","eligible"),
            ("Mira has not cleared all backlogs","insufficient_info"),
            ("Mira cleared one backlog","insufficient_info"),
            ("Mira has one live backlog","ineligible"),
            ("Mira will have cleared all backlogs","insufficient_info"),
        ]:
            with self.subTest(text=text):
                result=solve(packet(dict(x=policy,y=text)))[0]
                self.assertEqual(result["decision"],label)
                self.assertEqual(result["evidence"],["x"] if label=="insufficient_info" else ["x","y"])

    def test_replacement_direction(self):
        for old,new,label in [("8","7.49","ineligible"),("7.49","8","eligible")]:
            for verb in ("changed","adjusted","amended"):
                docs=dict(p="Policy: CGPA 7.5",a=f"CGPA {old}",
                          b=f"Official correction: CGPA {verb} from {old} to {new}")
                self.assertEqual(solve(packet(docs))[0],dict(decision=label,evidence=["b","p"]))
