"""HTTP regression for the challenge packets and explanation provenance."""

import json
import unittest
from threading import Thread
from urllib.request import Request, urlopen
from server import Handler, ThreadingHTTPServer
from challenge import load_cases
from engine import solve
from test_scope import sample
from test_engine import score


class WorkspaceChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class QuietHandler(Handler):
            def log_message(self, *args):
                pass

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def check_pair(self, packet):
        outputs = []
        for route in ["context-war", "explain"]:
            req = Request(
                f"http://127.0.0.1:{self.server.server_port}/api/{route}",
                json.dumps(packet).encode(),
                {"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=5) as r:
                self.assertEqual(r.status, 200)
                outputs.append(json.load(r))
        self.assertEqual(tuple(outputs), solve(packet))
        answer, detail = outputs
        self.assertEqual(set(answer), {"decision", "evidence"})
        sources = {
            key
            for rule in detail["checks"]
            for entry in rule["observations"] + rule["requirements"]
            for key in entry["ids"]
        }
        self.assertLessEqual(set(answer["evidence"]), sources)
        return answer

    def test_ten_endpoint_pairs(self):
        for i in range(1, 11):
            with self.subTest(i=i):
                self.check_pair(sample(i))

    def test_challenge_endpoint_pairs(self):
        for row in load_cases():
            data = row["packet"]
            with self.subTest(key=data["case_id"]):
                gold = row["expected"]
                ids = {d["id"] for d in data["documents"]}
                self.assertEqual(
                    score(
                        self.check_pair(data), ids, gold["decision"], *gold["evidence"]
                    ),
                    100,
                )
