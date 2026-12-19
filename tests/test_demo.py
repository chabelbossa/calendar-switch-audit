"""Every displayed write and verdict must trace back to the synthetic records."""

import base64
import hashlib
import json
import unittest

from audit.replay import ROOT, load
from audit.scorer import score


class Demo(unittest.TestCase):
    def test_embedded_traces(self):
        html = (ROOT / "demo.html").read_text(encoding="utf-8")
        code = html.split("<script>")[1].split("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", html)
        payload = html.split('id="records">')[1].split("</script>")[0]
        items = json.loads(payload)
        source = {
            r["key"]: (r["case"], r["trace"])
            for r in load("primary") + load("pilot")
            if r["key"].startswith("primary-") or r["key"] in ("pilot-026", "pilot-078")
        }
        fixture = json.loads((ROOT / "data/first.json").read_text(encoding="utf-8"))[1]
        source["fixture-redundant"] = (fixture, fixture["trace"])
        self.assertEqual(len(items), 67)
        self.assertEqual({r["key"] for r in items}, set(source))
        self.assertEqual(source["pilot-026"][0], source["pilot-078"][0])
        for item in items:
            c, trace = source[item["key"]]
            self.assertEqual(item["initial"], c["initial"])
            self.assertEqual(item["goal"], c["goal"])
            self.assertEqual(item["request"], c.get("request", c.get("input")))
            self.assertEqual(item["cell"], c.get("cell"))
            self.assertEqual(item["family"], c.get("family"))
            result = score(c["initial"], c["goal"], trace)
            self.assertEqual(item["state"], result["final_ok"])
            self.assertEqual(item["strict"], result["strict"])
            for key in ("final", "reply", "terminal"):
                self.assertEqual(item[key], trace[key])
            for seen, logged in zip(item["attempts"], trace["attempts"], strict=True):
                for key in ("tx", "call", "error"):
                    self.assertEqual(seen[key], logged[key])
                self.assertEqual(
                    seen["same"], logged["committed"] and logged["before"] == logged["after"]
                )
                call = seen["call"]
                self.assertEqual(
                    seen["correct"],
                    logged["committed"] and c["goal"].get(call["id"]) == call["date"],
                )
