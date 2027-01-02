import json
from pathlib import Path
import tempfile
import unittest

from release_gate import record


class GateTest(unittest.TestCase):
    def test_staged_regressions(self):
        source = Path(__file__).resolve().parents[1]/"docs"/"assurance-load.json"
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp)
            candidate = destination/"test.json"
            reports=destination/"reports"
            self.assertEqual(record(source,source,reports)["decision"],"pass")
            for key,value in [("errors",1),("p95_ms",1900),("p99_ms",9500),
                              ("p95_ms",float("nan")),("routes",{})]:
                payload=json.loads(source.read_bytes())
                payload["stages"][-1][key]=value
                candidate.write_text(json.dumps(payload))
                self.assertEqual(record(source,candidate,reports)["decision"],"hold")
            candidate.write_text("{}")
            self.assertEqual(record(source,candidate,reports)["decision"],"hold")
            self.assertEqual(len(list(reports.glob("*.json"))),7)


if __name__=="__main__":
    unittest.main()
