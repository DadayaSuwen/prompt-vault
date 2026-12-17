import copy
import json
from pathlib import Path
import tempfile
import unittest

from scripts import eval_evidence as e
from scripts import run_prompt_eval as r

class EvalArchitectureTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def test_both_suites_prepare_paired_offline_by_default(self):
        for name in ("code-explanation","independent-acceptance"):
            manifest, suite = r.prepare(name, self.folder, None, 2, {})
            cfg = json.loads((self.folder/"promptfooconfig.json").read_text())
            self.assertEqual(manifest["mode"], "replay")
            self.assertEqual(manifest["run"]["repeat"], 2)
            self.assertEqual(len(cfg["tests"]), 4)
            self.assertFalse(cfg["sharing"])
            self.assertEqual(set(p["label"] for p in cfg["prompts"]), {"baseline","candidate"})
            self.assertTrue(all(p["raw"].count("{{material}}")==1 for p in cfg["prompts"]))
            self.assertEqual(cfg["providers"][0]["id"], "file://./replay.cjs")

    def test_live_payload_does_not_have_replay_or_human_answers(self):
        manifest, _ = r.prepare("code-explanation",self.folder,"openai:responses:gpt-example",1,{"max_output_tokens":512})
        cfg = json.loads((self.folder/"promptfooconfig.json").read_text())
        self.assertEqual(manifest["mode"],"live")
        self.assertTrue(all(set(t["vars"])=={"material"} and "replay" not in t["metadata"] for t in cfg["tests"]))
        for provider, config in [("exec:unexpected",{}),("openai:responses:example",{"apiKey":"x"})]:
            with self.assertRaises(ValueError):
                r.prepare("code-explanation",self.folder,provider,1,config)

    def evidence_fixture(self):
        record, suite = r.prepare("code-explanation",self.folder,"openai:responses:gpt-example",1,{})
        record.update(result_sha256="9"*64, cases=[dict(id=c["id"],human_verdict="meets",critical_failure=False,
            comparison="tie",reviewed_trials=1,evidence="synthetic review shape",candidate_assertions=dict(passed=1,total=1,errors=0))
            for c in suite["cases"]])
        record["run"].update(reviewer="synthetic",run_id="synthetic-test")
        body = r.FENCE.search((r.ROOT/"prompts/coding/explain-changes-with-analogy.md").read_text())[2]
        return body, record

    def test_gate_rejects_replay_stale_suite_hard_failure_and_missing_reviews(self):
        body, record = self.evidence_fixture()
        key = "coding/explain-changes-with-analogy"
        e.validate_evidence(r.ROOT,key,body,record)
        for change in ("replay","stale","hard-failure","missing","unreviewed","assertion-error","old-schema"):
            with self.subTest(change=change):
                bad=copy.deepcopy(record)
                if change=="replay": bad["mode"]="replay"
                if change=="stale": bad["suite_sha256"]="outdated"
                if change=="hard-failure": bad["cases"][0]["critical_failure"]=True
                if change=="missing": bad["cases"].pop()
                if change=="unreviewed": bad["cases"][0]["human_verdict"]=None
                if change=="assertion-error": bad["cases"][0]["candidate_assertions"]["errors"]=1
                if change=="old-schema": bad["schema"]=1
                with self.assertRaises(ValueError):
                    e.validate_evidence(r.ROOT,key,body,bad)
