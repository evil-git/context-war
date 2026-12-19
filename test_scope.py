"""Examined regression examples. The additional proof expectations are local."""
import unittest
from engine import solve

ROWS="""Nila Zephyr|P: Zephyr final placement policy: CGPA must be at least 7.0 and active backlogs must be zero.|G: Official transcript: Nila's CGPA is 7.00.|B: Official exam-cell record: Nila has zero active backlogs.|D: Zephyr draft: minimum CGPA 7.5.
Tara Lyra|P: Lyra final placement policy requires a CGPA of at least 7.50.|G: Official transcript: Tara's CGPA is 7.49.|M: Student message: My CGPA rounds up to 7.5, so I should be eligible.
Omar Orion|P: Orion final policy requires at least 7.0 CGPA and zero active backlogs.|G: Registrar verified Omar has CGPA 7.6.|B: Verified exam register: Omkar has zero active backlogs.
Riya Iris|P: Iris final policy requires a CGPA of at least 7.0.|G: Official transcript: Riya has CGPA 6.8.|C: Official correction to G: Riya's CGPA is 7.2; replace the earlier value of 6.8.
Varun Atlas|P: Atlas final policy requires zero active backlogs.|R: Official record: Varun has 2 active backlogs.|C: Student message: the registrar said the record is wrong and I have no backlogs.
Adil Vega|P: Vega final policy requires a CGPA of at least 7.0.|X: Official transcript: Adil has CGPA 6.8.|Y: Official transcript: Adil has CGPA 7.3. Neither transcript supersedes the other.
Gia Northstar|P: Northstar final policy requires CGPA at least 8.0 and no active backlogs.|G: Official transcript: Gia's CGPA is 7.7.|B: Official exam-cell record: Gia has one active backlog.
Mahi Quill|P: Quill final policy requires a CGPA of at least 7.0.|X: Quasar final policy requires a CGPA of at least 8.0.|G: Official transcript: Mahi has a CGPA of 7.4.
Zoya Nova|P: Nova final policy requires no active backlogs.|X: Official earlier exam report: Zoya had 4 cleared backlogs.|Y: Official current exam report: Zoya has zero active backlogs.
Dev Echo|P: Echo final policy: CGPA must exceed 7.0.|G: Official transcript: Dev's CGPA is 7.0.|D: Echo draft policy: CGPA must be at least 7.0.""".splitlines()

def sample(i):
    pair,*docs=ROWS[i-1].split('|')
    student,drive=pair.split()
    return dict(case_id=str(i),question=f"Does {student} qualify for {drive}?",
                documents=[dict(id=d[0],content=d[3:]) for d in docs])

class Scope(unittest.TestCase):
    def test_ten(self):
        for i,(decision,proof) in enumerate(zip("EIUEIUIEEI",
                      ["BGP","GP","P","CP","PR","PXY","BP GP","GP","PY","GP"]),1):
            with self.subTest(i=i):
                out=solve(sample(i))[0]
                self.assertEqual(out["decision"],dict(E="eligible",I="ineligible",U="insufficient_info")[decision])
                self.assertIn("".join(sorted(out["evidence"])),proof.split())

    def test_counterfactual(self):
        a=sample(3)
        a['documents'][2]['content']="Verified exam register: Omar has zero active backlogs."
        self.assertEqual(solve(a)[0],dict(decision="eligible",evidence=["B","G","P"]))
        b=sample(8)
        b['documents'][1]['content']="Quill final policy requires a CGPA of at least 8.0."
        self.assertEqual(solve(b)[0],dict(decision="insufficient_info",evidence=["P","X"]))

    def test_variants(self):
        for name,company,other,wrong in [
            ("Ana","Grid","Anaya","GridX"),("Kiran Rao","Blue Bay","Kiran Roy","Blue Bay Labs"),
            ("Liam","Axis Core","Liam Lee","Axis"),("Ava Chen","Cloud","Ava","Cloud Labs"),
            ("Ann","Anna","Anna","Ann")]:
            data=sample(8)
            data["question"]=f"Does {name} qualify for {company}?"
            for record in (f"{name} has CGPA 8", "Official transcript: CGPA 8", "Student has CGPA 8",f"{name}'s CGPA is 8"):
                with self.subTest(record=record,company=company):
                    data['documents']=[dict(id=str(i),content=s) for i,s in enumerate([
                        f"{company} final policy: CGPA 7",record,
                        f"Registrar: {other} has CGPA 4", f"{wrong} final policy: CGPA 9"])]
                    self.assertEqual(solve(data)[0],dict(decision="eligible",evidence=["0","1"]))

    def test_unnamed(self):
        for record in ("Record shows CGPA 8", "Registrar confirms CGPA 8",
                       "Student: CGPA 8", "Official: reported CGPA 8",
                       "Grade sheet CGPA 8", "Candidate: has CGPA 8"):
            with self.subTest(record=record):
                data=sample(8)
                data["documents"]=[dict(id="x",content="Final policy: CGPA 7"),
                                   dict(id="y",content=record)]
                self.assertEqual(solve(data)[0],dict(decision="eligible",evidence=["x","y"]))
