"""Offline tests of the per-question search loop, including interrupted work."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from install import install
from rounds import plan


def entry(n, phase, track="one", *, gap="missing method", new=None, **updates):
    record = dict(track=track, round=n, phase=phase, date="2026-01-01", status="ok",
                  channel="test", query=f"lookup {n}", note="synthetic result",
                  review=dict(new=[f"s{n}"] if new is None else new, gap=gap))
    record.update(updates)
    return record


class SearchRounds(unittest.TestCase):
    def setUp(self):
        self.config = dict(tracks={"one": "research question"})
        self.base = [entry(i, v) for i, v in enumerate(("map", "trace", "challenge", "verify"), 1)]

    def track(self, log):
        return plan(self.config, log)["tracks"][0]

    def test_default_and_early_answer(self):
        for i, expected in enumerate(("map", "trace", "challenge", "verify")):
            self.base[i]["review"]["gap"] = None
            result = self.track(self.base[:i])
            self.assertEqual((result["phase"], result["round"]), (expected, i + 1))
        self.assertTrue(plan(self.config, self.base)["complete"])

    def test_followup_and_cap(self):
        self.base[-1]["review"]["next"] = "alternate method"
        t = self.track(self.base)
        self.assertEqual((t["phase"], t["next_query"]), ("followup", "alternate method"))
        self.base.extend(entry(i, "followup") for i in range(5, 8))
        self.assertEqual(self.track(self.base)["state"], "limit")
        with self.assertRaises(ValueError):
            self.track(self.base + [entry(8, "followup")])

    def test_duplicate_evidence_does_not_reset_stall(self):
        log = self.base + [entry(5, "followup", new=[]), entry(6, "followup", new=[" S1 "])]
        self.assertEqual(self.track(log)["state"], "stalled")
        log[-1]["review"]["new"] = ["different"]
        self.assertEqual(self.track(log)["state"], "continue")
        log[-1]["review"]["gap"] = None
        self.assertTrue(plan(self.config, log)["complete"])

    def test_successful_no_results_do_not_prove_completion(self):
        log = [entry(i, r["phase"], new=[], gap=None) for i, r in enumerate(self.base, 1)]
        self.assertFalse(plan(self.config, log)["complete"])

    def test_parallel_and_unfinished(self):
        self.config["tracks"]["two"] = "other"
        first = entry(1, "map", query="first query")
        del first["review"]
        log = [first, entry(1, "map", "two"), entry(1, "map")]
        self.assertEqual(self.track(log)["effective"], 1)
        self.assertEqual(self.track(log[:2])["state"], "review")
        self.assertEqual(self.track(log[:2])["round"], 1)
        self.assertEqual(plan(self.config, log[:2])["tracks"][1]["phase"], "trace")
        with self.assertRaisesRegex(ValueError, "missing review"):
            self.track(log[:2] + [entry(2, "trace")])

    def test_retries(self):
        log = [entry(1, "map"), entry(2, "trace", new=[], status="failed"),
               entry(3, "trace", new=[], query="  LOOKUP  1 ")]
        t = self.track(log)
        self.assertEqual((t["effective"], t["attempts"], t["phase"]), (1, 3, "trace"))
        self.assertIn("重复", t["task"])
        self.assertIn("访问条件", self.track(log[:2])["task"])
        log[-1]["channel"] = "alternative"
        self.assertEqual(self.track(log)["phase"], "challenge")
        log[1]["review"]["new"] = ["invented"]
        with self.assertRaisesRegex(ValueError, "failed"):
            self.track(log)

    def test_one_blocked_track(self):
        self.config["tracks"]["two"] = "other"
        first = entry(1, "map", status="restricted", new=[])
        first["review"]["blocked"] = "outside permitted sources"
        result = plan(self.config, [first])
        self.assertFalse(result["complete"])
        self.assertEqual([r["state"] for r in result["tracks"]], ["blocked", "continue"])

    def test_profiles(self):
        self.config["depth"] = "quick"
        self.assertTrue(plan(self.config, [entry(1, "map", gap=None)])["complete"])
        self.config["depth"] = "exhaustive"
        phases = ["map", "trace", "expand", "challenge", "resolve", "verify"]
        log = [entry(i, p, gap=None) for i, p in enumerate(phases, 1)]
        self.assertTrue(plan(self.config, log)["complete"])
        self.config["max_rounds"] = 2
        self.assertEqual(self.track(log[:2])["state"], "limit")

    def test_invalid_logs_and_settings(self):
        for log in ([entry(1, "trace")], [entry(2, "map")], [entry(True, "map")],
                    [entry(1, "map", "bad")], [entry(1, "map")] * 2,
                    [entry(1, "map", review={})], [entry(1, "map", new="string")]):
            with self.subTest(log=log), self.assertRaises(ValueError):
                self.track(log)
        for changes in (dict(depth="fast"), dict(max_rounds=True), dict(max_rounds=0), dict(tracks={})):
            with self.assertRaises(ValueError):
                plan(dict(self.config, **changes), [])

    def test_installed_cli_no_results_needed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install(root / "skills")
            script = root / "skills" / "research" / "rounds.py"
            cfg = dict(mode="general", execution=dict(search=self.config))
            (root / "outline.yaml").write_text(json.dumps(cfg), encoding="utf-8")
            for expected in ("map", "trace"):
                run = subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), "."],
                                     cwd=root, check=True, capture_output=True, encoding="utf-8")
                self.assertEqual(json.loads(run.stdout)["tracks"][0]["phase"], expected)
                log = root / "search.json"
                if expected == "map":
                    self.assertFalse(log.exists())
                    log.write_text(json.dumps(self.base[:1]), encoding="utf-8")
                else:
                    self.assertEqual(json.loads(log.read_text(encoding="utf-8")), self.base[:1])

    def test_documented_example(self):
        root = Path(__file__).parent
        guide = (root / "research.md").read_text(encoding="utf-8")
        steps = (root / "research-deep.md").read_text(encoding="utf-8")
        cfg = yaml.safe_load(guide.split("```yaml")[1].split("```")[0])
        log = json.loads(steps.split("```json")[1].split("```")[0])
        result = plan(cfg["execution"]["search"], log)
        self.assertEqual([t["phase"] for t in result["tracks"]], ["map", "trace"])
