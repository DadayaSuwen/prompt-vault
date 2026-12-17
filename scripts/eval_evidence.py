"""Prompt Vault's versioned human review contract; no model calls."""
import hashlib
import json
from datetime import date
from pathlib import Path

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def digest_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(ok, why):
    if not ok:
        raise ValueError(why)

def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def load_suite(root, name):
    check(name in {"code-explanation", "independent-acceptance"} or
          (nonempty(name) and name.isascii() and all(c.isalnum() or c == "-" for c in name)),
          "评测套件名无效")
    p = root / "evals" / "suites" / (name + ".json")
    suite = json.loads(p.read_text(encoding="utf-8"))
    ids = [x["id"] for x in suite["cases"]]
    check(bool(ids) and len(ids) == len(set(ids)), "用例 ID 不能为空或重复")
    check(all(c["rubric"] and all(nonempty(x) for x in c["rubric"]) for c in suite["cases"]), "用例必须有人工判据")
    return suite, digest_file(p)

def validate_evidence(root, key, body, evidence):
    check(isinstance(evidence, dict) and evidence.get("schema") == 2, "请迁移到 v2 评测记录")
    check(evidence.get("mode") == "live", "回放或试跑不能用于 verified")
    suite, fingerprint = load_suite(root, evidence["suite"])
    check(suite["prompt"] == key and evidence.get("prompt_sha256") == digest(body)
          and evidence.get("suite_sha256") == fingerprint, "评测与当前正文、套件不匹配")
    check(evidence.get("baseline_sha256") == digest(suite["baseline"]), "基线与套件不匹配")
    run = evidence["run"]
    check(all(nonempty(run.get(k)) for k in ("provider", "runner", "run_id", "reviewer"))
          and isinstance(run.get("settings"), dict) and type(run.get("repeat")) is int and run["repeat"] >= 1,
          "记录实际模型、运行配置、重复次数和人工复核人")
    check(nonempty(run.get("runtime_scope")), "缺实测运行范围（例如仅提供文本，无仓库工具）")
    check(date.fromisoformat(run["date"]).isoformat() == run["date"], "评测日期须 YYYY-MM-DD")
    check(nonempty(evidence.get("result_sha256")) and len(evidence["result_sha256"]) == 64 and
          all(c in "0123456789abcdef" for c in evidence["result_sha256"]), "缺真实输出报告哈希")
    expected = {x["id"] for x in suite["cases"]}
    cases = evidence["cases"]
    check(len(cases) == len(expected) and {c["id"] for c in cases} == expected, "实测用例缺漏或重复")
    for c in cases:
        metrics = c.get("candidate_assertions")
        check(isinstance(metrics, dict) and metrics.get("passed") == run["repeat"]
              and metrics.get("total") == run["repeat"] and not metrics.get("errors"),
              f"{c['id']}：候选的自动回归未全部通过")
        check(c.get("human_verdict") == "meets" and c.get("critical_failure") is False
              and type(c.get("reviewed_trials")) is int and c["reviewed_trials"] == run["repeat"]
              and nonempty(c.get("evidence")) and c.get("comparison") in {"win","tie","loss"},
              f"{c['id']}：缺人工复核，或存在硬失败")
