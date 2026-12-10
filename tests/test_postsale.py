import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import account  # noqa: E402
import faults  # noqa: E402
import generate  # noqa: E402
from checkers import _llm, rules  # noqa: E402

LEAK_WORDS = ("fault", "planted", "inject", "mistake", "wrong", "bug")


class CleanAccounts(unittest.TestCase):
    def test_clean_accounts_pass_rules(self):
        for seed in range(300):
            brief, src, _ = account.make_account(seed)
            self.assertEqual(rules.check(brief, src)["findings"], [], f"seed {seed}")

    def test_deterministic(self):
        a, b = account.make_account(7), account.make_account(7)
        self.assertEqual(a[0], b[0])
        self.assertEqual(a[1], b[1])

    def test_accounts_vary(self):
        names = {account.make_account(s)[0]["account"]["name"] for s in range(40)}
        self.assertGreater(len(names), 8)

    def test_usage_story_holds(self):
        for seed in range(100):
            brief, src, _ = account.make_account(seed)
            self.assertLess(brief["risk"]["change_pct"], -25)
            self.assertEqual(brief["risk"]["health_band"], "Watch")
            self.assertEqual(brief["risk"]["power_users_quiet"], 2)

    def test_task_ids_hide_order(self):
        for seed in range(50):
            ids = [t["id"] for t in account.make_account(seed)[0]["plan"]["tasks"]]
            self.assertEqual(ids, sorted(ids))
            self.assertEqual(len(set(ids)), 5)

    def test_preference_is_in_the_transcript(self):
        for seed in range(20):
            _, src, _ = account.make_account(seed)
            self.assertTrue(any("Not on Mondays" in u["text"] for u in src["transcript"]))


class Faults(unittest.TestCase):
    def test_every_fault_is_visible_and_targets_only_its_objects(self):
        for f in faults.CATALOG:
            for seed in range(25):
                brief, src, facts = account.make_account(seed)
                b, res = faults.apply_faults(brief, src, facts, [f], seed)
                problems = generate.verify(brief, b, src, copy.deepcopy(src), [f], res)
                self.assertEqual(problems, [], f"{f['id']} seed {seed}")
                self.assertNotEqual(b, brief, f"{f['id']} changed nothing")

    def test_structural_faults_fire_exactly_their_checks(self):
        for f in faults.CATALOG:
            if f["kind"] != "structural":
                continue
            brief, src, facts = account.make_account(3)
            b, _ = faults.apply_faults(brief, src, facts, [f], 3)
            fired = {x["check"] for x in rules.structural(b, src)}
            self.assertEqual(fired, set(f["rule_checks"]), f["id"])

    def test_semantic_faults_have_no_structural_signature(self):
        for f in faults.CATALOG:
            if f["kind"] == "semantic":
                self.assertEqual(f["rule_checks"], [], f["id"])
                for seed in range(25):
                    brief, src, facts = account.make_account(seed)
                    b, _ = faults.apply_faults(brief, src, facts, [f], seed)
                    self.assertEqual(rules.structural(b, src), [], f"{f['id']} seed {seed}")

    def test_catalog_shape(self):
        ids = [f["id"] for f in faults.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sum(f["kind"] == "structural" for f in faults.CATALOG), 11)
        self.assertEqual(sum(f["kind"] == "semantic" for f in faults.CATALOG), 13)
        for f in faults.CATALOG:
            self.assertIn(f["category"], _llm.CATEGORIES)


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cases, cls.split = generate.write_all(cls.tmp.name, 42)
        cls.out = Path(cls.tmp.name)
        cls.gt = json.loads((cls.out / "ground_truth.json").read_text())["cases"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        types = [c["type"] for c in self.cases.values()]
        self.assertEqual((types.count("single"), types.count("multi"), types.count("control")), (24, 12, 10))
        self.assertEqual(len(self.split["held_out"]), 12)

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as other:
            generate.write_all(other, 42)
            for p in sorted(self.out.rglob("*.*")):
                self.assertEqual(p.read_bytes(), (Path(other) / p.relative_to(self.out)).read_bytes(), p.name)

    def test_case_files_hold_no_labels(self):
        for cid in self.cases:
            text = ((self.out / cid / "brief.yaml").read_text() + (self.out / cid / "sources.yaml").read_text()).lower()
            for w in LEAK_WORDS:
                self.assertNotIn(w, text, f"{cid} contains '{w}'")

    def test_controls_are_clean_and_faulty_cases_are_not(self):
        for cid, g in self.gt.items():
            d = self.out / cid
            found = rules.run(d)["findings"]
            if g["type"] == "control":
                self.assertEqual(found, [], cid)
            else:
                self.assertEqual(g["faults"] != [], True)

    def test_sources_identical_to_clean_account(self):
        for cid, c in self.cases.items():
            self.assertTrue((self.out / cid / "sources.yaml").exists())

    def test_ground_truth_fields_match_scorer(self):
        for g in self.gt.values():
            for f in g["faults"]:
                for k in ("id", "category", "kind", "severity", "subtle", "targets"):
                    self.assertIn(k, f)


class LlmPlumbing(unittest.TestCase):
    def test_parse_ok(self):
        out = json.dumps({"modelUsage": {_llm.MODEL: {}}, "num_turns": 2,
                          "structured_output": {"findings": [{"object": "risk", "category": "wrong_value",
                                                              "explanation": "x", "confidence": "high"}]}})
        findings, reason, _ = _llm.parse_result(out)
        self.assertIsNone(reason)
        self.assertEqual(len(findings), 1)

    def test_parse_rejects_tool_use_and_wrong_model(self):
        base = {"modelUsage": {_llm.MODEL: {}}, "num_turns": 5, "structured_output": {"findings": []}}
        self.assertIn("turns", _llm.parse_result(json.dumps(base))[1])
        base.update(num_turns=2, modelUsage={"other-model": {}})
        self.assertIn("unexpected model", _llm.parse_result(json.dumps(base))[1])

    def test_prompts_contain_no_answer_key(self):
        from checkers import llm_brief_only, llm_with_sources
        brief, src, _ = account.make_account(1)
        import yaml
        p1 = llm_brief_only.build_prompt(yaml.safe_dump(brief))
        p2 = llm_with_sources.build_prompt(yaml.safe_dump(brief), yaml.safe_dump(src))
        for p in (p1, p2):
            for f in faults.CATALOG:
                self.assertNotIn(f["name"], p)
        self.assertNotIn("transcript", p1.split("=== BRIEF ===")[1])
        self.assertIn("transcript", p2.split("=== SOURCES ===")[1])


if __name__ == "__main__":
    unittest.main()
