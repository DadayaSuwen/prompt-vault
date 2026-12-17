"""Generate and run a paired Promptfoo evaluation; never promote a prompt."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import re
import subprocess
from statistics import median
import sys

if __package__:
    from .eval_evidence import check, digest, digest_file, load_suite
else:
    from eval_evidence import check, digest, digest_file, load_suite

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.128.0"
FENCE = re.compile(r"^## 提示词\s*\n\s*(\x60{3,})text\n([\s\S]*?)\n\1[ \t]*$", re.M)
VALID_PROVIDER = re.compile(r"(?:openai:responses|anthropic:messages|google):[a-zA-Z0-9._:/-]+")
VAR = "{{material}}"

def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def prepare(suite_id, directory, provider, repeat, settings):
    suite, suite_hash = load_suite(ROOT, suite_id)
    source = ROOT / "prompts" / (suite["prompt"] + ".md")
    found = FENCE.search(source.read_text(encoding="utf-8"))
    check(found, "找不到被评测的提示词正文")
    body = found[2]
    place = "{{" + suite["placeholder"] + "}}"
    check(body.count(place) == 1, "套件要求正文包含一个指定输入占位符")
    candidate = body.replace(place, VAR)
    baseline = suite["baseline"] + "\n\n材料：" + VAR
    replay = provider is None
    if replay:
        api = [{"id": "file://./replay.cjs"}]
        (directory / "replay.cjs").write_bytes((ROOT / "evals/replay.cjs").read_bytes())
    else:
        check(isinstance(settings, dict) and VALID_PROVIDER.fullmatch(provider), "仅接受已列出的模型 provider ID")
        check(set(settings).issubset({"temperature","max_tokens","max_output_tokens","reasoning_effort","reasoning"}),
              "运行参数不受支持；请勿放入密钥、URL 或请求头")
        for k, v in settings.items():
            if k in {"max_tokens","max_output_tokens"}:
                check(type(v) is int and 1 <= v <= 16000, "输出 token 预算无效")
            elif k == "temperature":
                check(type(v) in (int,float) and 0 <= v <= 2, "temperature 无效")
            elif k == "reasoning":
                check(isinstance(v, dict) and set(v) == {"effort"} and isinstance(v["effort"], str), "reasoning 无效")
            else:
                check(isinstance(v, str), "推理档位无效")
        api = [{"id": provider, "config": settings}]
    tests = []
    for case in suite["cases"]:
        assertions = [{"type": "contains", "value": x} for x in case["must"]]
        assertions += [{"type": "not-contains", "value": x} for x in case["forbid"]]
        assertions += [{"type": "regex", "value": "\\S"}]  # nonempty response
        tests.append({"description": case["id"], "vars": {"material": case["material"]},
                      "metadata": {"case_id": case["id"], "slice": case["slice"],
                                   **({"replay": case["replay"]} if replay else {})},
                      "assert": assertions})
    cfg = {"description": f"Prompt Vault {suite_id}: {'replay' if replay else 'live'}",
           "sharing": False, "prompts": [{"raw": baseline, "label": "baseline"},
                                         {"raw": candidate, "label": "candidate"}],
           "providers": api, "tests": tests}
    manifest = {"schema": 2, "mode": "replay" if replay else "live", "suite": suite_id,
                "suite_sha256": suite_hash, "prompt_sha256": digest(body), "capabilities": suite["capabilities"],
                "baseline_sha256": digest(suite["baseline"]), "candidate_render_template_sha256": digest(candidate),
                "baseline_render_template_sha256": digest(baseline),
                "run": {"provider": provider or "fixture-replay", "settings": settings,
                        "repeat": repeat, "runner": "promptfoo@" + VERSION,
                        "runtime_scope": "仅输入材料；未调用仓库、浏览器或执行工具",
                        "date": datetime.now(timezone.utc).date().isoformat()}}
    dump(directory / "promptfooconfig.json", cfg)
    dump(directory / "manifest.json", manifest)
    return manifest, suite

def summarize(report, manifest, suite, directory):
    expected = {c["id"]: c for c in suite["cases"]}
    rows = report["results"]["results"]
    by_case = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        test = row.get("testCase", {})
        case = test.get("metadata", {}).get("case_id") or test.get("description")
        label = row.get("prompt", {}).get("label")
        check(case in expected and label in {"baseline","candidate"}, "输出行和原始配置不一致")
        repeat_index = row.get("repeatIndex", 0)
        check(type(repeat_index) is int and repeat_index not in by_case[case][label], "重复运行编号无效")
        by_case[case][label][repeat_index] = row
    stats = {}
    blind, reveal, review_rows = [], [], []
    r = manifest["run"]["repeat"]
    for cid, case in expected.items():
        pair = by_case[cid]
        check(set(pair["baseline"]) == set(pair["candidate"]) == set(range(r)), f"{cid} 缺少运行结果")
        stat = {}
        for label, indexed in pair.items():
            group = list(indexed.values())
            counts = Counter("error" if g.get("error") and g.get("response", {}).get("output") is None
                             else "passed" if g.get("success") else "failed" for g in group)
            stat[label] = dict(passed=counts["passed"], failed=counts["failed"], errors=counts["error"], total=len(group))
            if manifest["mode"] == "live":
                latencies = [g["latencyMs"] for g in group if type(g.get("latencyMs")) in (int,float)]
                token_counts = [n for g in group if (n := (g.get("tokenUsage") or {}).get("total")) not in (None,0)]
                stat[label]["latency_ms_median"] = median(latencies) if latencies else None
                stat[label]["latency_samples"] = len(latencies)
                stat[label]["tokens_total"] = sum(token_counts) if token_counts else None
                stat[label]["token_samples"] = len(token_counts)
        stats[cid] = {"slice": case["slice"], **stat}
        for i in range(r):
            attempt = i + 1
            options = [("baseline",pair["baseline"][i]),("candidate",pair["candidate"][i])]
            random.SystemRandom().shuffle(options)
            blind.append({"case": cid, "trial": attempt, "input": case["material"], "rubric": case["rubric"],
                          **{slot: option[1].get("response",{}).get("output") for slot,option in zip(("A","B"),options)}})
            reveal.append({"case":cid,"trial":attempt,"A":options[0][0],"B":options[1][0]})
        review_rows.append({"id":cid, "candidate_assertions":stat["candidate"],
                            "human_verdict":None,"critical_failure":None,"evidence":"","comparison":None,"reviewed_trials":0})
    dump(directory / "summary.json", {"mode":manifest["mode"],"cases":stats})
    dump(directory / "blind-review.json", blind)
    dump(directory / "reveal.json", reveal)
    run = {**manifest["run"], "reviewer":"", "run_id":report.get("evalId") or directory.name}
    dump(directory / "review-record.json", {**manifest, "run":run,
         "result_sha256":digest_file(directory / "raw.json"), "cases":review_rows})
    print(json.dumps({"mode":manifest["mode"],"report_dir":str(directory),"cases":stats},ensure_ascii=False,indent=2))
    if manifest["mode"] == "replay":
        counts = [s[label]["passed"] for s in stats.values() for label in ("candidate","baseline")]
        check(all(s[label]["errors"] == 0 for s in stats.values() for label in ("candidate","baseline")),
              "回放出现执行错误")
        check(all(s["candidate"]["passed"] == r for s in stats.values())
              and any(n == 0 for n in counts), "回放未同时检出预设成功与失败")
    else:
        check(all(s[label]["errors"] == 0 for s in stats.values() for label in ("candidate","baseline")),
              "报告含执行错误，不能晋级")
        check(all(s["candidate"]["passed"] == r for s in stats.values()), "候选未通过自动回归；已保留报告")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("suite")
    p.add_argument("--provider", help="明确指定真实模型；默认离线回放")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--settings", default="{}", help="公开、非敏感的 JSON 模型参数")
    p.add_argument("--prepare-only", action="store_true")
    p.add_argument("--binary", help="已安装的 Promptfoo CLI；默认 npx 固定版本")
    args = p.parse_args()
    try:
        check(1 <= args.repeat <= 10,"重复次数须为 1–10")
        settings = json.loads(args.settings)
        check(not settings or args.provider, "模型参数只用于真实运行")
        suite, _ = load_suite(ROOT, args.suite)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        folder = ROOT / ".eval-runs" / f"{args.suite}-{stamp}"
        folder.mkdir(parents=True)
        manifest,suite = prepare(args.suite, folder, args.provider, args.repeat, settings)
        if args.prepare_only:
            print(folder)
            return 0
        cmd = [args.binary] if args.binary else ["npx.cmd" if os.name=="nt" else "npx","--yes",f"promptfoo@{VERSION}"]
        env = {**os.environ, "PROMPTFOO_DISABLE_TELEMETRY":"1","PROMPTFOO_DISABLE_UPDATE":"1",
               "PROMPTFOO_CONFIG_DIR":str(folder/"state")}
        if not args.provider:
            env = {k:v for k,v in env.items() if k not in {"OPENAI_API_KEY","ANTHROPIC_API_KEY","GOOGLE_API_KEY","GEMINI_API_KEY"}}
        result = subprocess.run(cmd+["eval","-c","promptfooconfig.json","--repeat",str(args.repeat),
                                     "--no-share","--no-cache","-o","raw.json"],cwd=folder,env=env)
        check(result.returncode in (0,100) and (folder/"raw.json").is_file(),
              f"Promptfoo 未生成有效报告（exit {result.returncode}）")
        summarize(json.loads((folder/"raw.json").read_text(encoding="utf-8")),manifest,suite,folder)
        return 0
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(f"评测：{exc}",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
