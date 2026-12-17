import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import prompt_vault as vault

SCRIPT = Path(vault.__file__)
TICKS = chr(96) * 3

def event(number=21, slug="example", prompt="请给出证据。"):
    fields = ["coding - 编程开发", slug, "排错、排错", "场景 | <示例>", prompt,
              "_No response_", "_No response_", "_No response_", "_No response_"]
    body = "\r\n\r\n".join("### " + key + "\r\n\r\n" + value for key, value in zip(vault.FIELDS, fields))
    return {"issue": {"number": number, "title": "[Prompt] 表单 | 示例", "created_at": "2026-12-17T03:00:00Z", "body": body}}

class VaultTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "README.md").write_text("保留前文\n" + vault.START + "\n" + vault.END + "\n保留后文\n")

    def test_full_cli_roundtrip(self):
        event_path = self.root / "event.json"
        output = self.root / "gh-output"
        prompt = "看这段代码\n\n" + TICKS + "md\n### 来源\n" + TICKS + "\n\n给出结论"
        event_path.write_text(json.dumps(event(prompt=prompt), ensure_ascii=False), encoding="utf-8")
        env = {**os.environ, "GITHUB_EVENT_PATH": str(event_path), "GITHUB_OUTPUT": str(output)}
        for action in ("ingest", "validate", "sync-readme", "ingest", "validate", "sync-readme"):
            subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root), action],
                           check=True, env=env, capture_output=True, text=True)
        entries = vault.entries(self.root)
        self.assertEqual(len(entries), 1)
        path, meta = entries[0]
        self.assertEqual(meta["source_issue"], 21)
        self.assertEqual(meta["tags"], ["排错"])
        self.assertEqual(meta["status"], "draft")
        self.assertIn(vault.prompt_block(prompt), (self.root / path).read_text())
        self.assertEqual(output.read_text().splitlines(), [f"file_path={path}"] * 2)
        readme = (self.root / "README.md").read_text()
        self.assertEqual(readme.count(path), 1)
        self.assertIn("&#124;", readme)
        self.assertTrue(readme.startswith("保留前文"))
        self.assertTrue(readme.endswith("保留后文\n"))
        vault.sync(self.root, check=True)

    def test_distinct_issue_does_not_overwrite_slug(self):
        first = self.root / vault.ingest(self.root, event())
        original = first.read_bytes()
        with self.assertRaisesRegex(ValueError, "防覆盖"):
            vault.ingest(self.root, event(number=22, prompt="另一个内容"))
        self.assertEqual(first.read_bytes(), original)

    def test_three_submissions_with_blank_slug(self):
        for i in (21, 22, 23, 21):
            vault.ingest(self.root, event(i, slug="_No response_"))
        self.assertEqual([m["source_issue"] for _, m in vault.entries(self.root)], [21, 22, 23])

    def test_bad_category_and_missing_prompt(self):
        malformed = event()
        malformed["issue"]["body"] = malformed["issue"]["body"].replace("coding - 编程开发", "unknown")
        with self.assertRaisesRegex(ValueError, "有效分类"):
            vault.ingest(self.root, malformed)
        for bad in ("_No response_", " ", "\n"):
            with self.assertRaisesRegex(ValueError, "原文不能为空"):
                vault.ingest(self.root, event(prompt=bad))
        self.assertEqual(vault.entries(self.root), [])

    def test_verified_requires_evidence_for_exact_prompt(self):
        path = self.root / vault.ingest(self.root, event())
        data = path.read_text().replace('"draft"', '"verified"')
        path.write_text(data)
        with self.assertRaisesRegex(ValueError, "缺评测记录"):
            vault.entries(self.root)
        p = self.root / "evals/coding/example.json"
        p.parent.mkdir(parents=True)
        from scripts.eval_evidence import digest, digest_file
        suite = self.root / "evals/suites/sample.json"
        suite.parent.mkdir(parents=True)
        suite.write_text(json.dumps({"prompt":"coding/example", "baseline":"plain",
                                     "cases":[{"id":"a","rubric":["expected"]}]}))
        evidence = dict(schema=2, mode="live", suite="sample",
                        prompt_sha256=digest("请给出证据。"),
                        baseline_sha256=digest("plain"), suite_sha256=digest_file(suite),
                        result_sha256="a"*64,
                        run=dict(provider="test://example",settings={},runner="test",run_id="test",
                                 reviewer="test",repeat=1,date="2026-12-17",runtime_scope="unit test only"),
                        cases=[dict(id="a",human_verdict="meets",critical_failure=False,
                                    comparison="tie",reviewed_trials=1,evidence="test fixture",
                                    candidate_assertions=dict(passed=1,total=1,errors=0))])
        p.write_text(json.dumps(evidence))
        self.assertEqual(len(vault.entries(self.root)), 1)
        path.write_text(data.replace("请给出证据。", "正文已变更。"))
        with self.assertRaisesRegex(ValueError, "当前正文、套件不匹配"):
            vault.entries(self.root)

    def test_stale_index_is_readonly(self):
        vault.ingest(self.root, event())
        readme = self.root / "README.md"
        original = readme.read_bytes()
        with self.assertRaisesRegex(ValueError, "索引有变化"):
            vault.sync(self.root, check=True)
        self.assertEqual(readme.read_bytes(), original)

    def test_missing_slug_with_non_latin_title_uses_issue_number(self):
        self.assertEqual(vault.ingest(self.root, event(slug=" ")), "prompts/coding/prompt-21.md")

    def test_reject_empty_body_and_extra_category_level(self):
        path = self.root / vault.ingest(self.root, event())
        orig = path.read_text()
        path.write_text(orig.replace("请给出证据。", ""))
        with self.assertRaisesRegex(ValueError, "提示词正文"):
            vault.entries(self.root)
        path.write_text(orig)
        child = path.parent / "nested"
        child.mkdir()
        path.rename(child / path.name)
        with self.assertRaisesRegex(ValueError, "分类和目录不符"):
            vault.entries(self.root)

if __name__ == "__main__":
    unittest.main()
