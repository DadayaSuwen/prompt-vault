"""Validate the Markdown vault, generate its index, and ingest GitHub Issues."""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

CATEGORIES = {"coding", "learning", "writing", "analysis", "workflow", "other"}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FIELDS = ["分类", "英文标识", "标签", "一句话场景", "提示词原文", "适用场景", "为什么好用", "可选变体", "来源"]
START, END = "<!-- PROMPTS:START -->", "<!-- PROMPTS:END -->"
TICK = chr(96)
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def get_fields(body):
    values, seen, field, fence = {}, [], None, None
    for line in body.splitlines():
        marker = FENCE.fullmatch(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
        elif line.startswith("### ") and line[4:] in FIELDS:
            name = line[4:]
            require(name not in values and (not seen or FIELDS.index(seen[-1]) < FIELDS.index(name)),
                    f"Issue 字段重复或顺序不符：{name}")
            values[name], field = [], name
            seen.append(name)
            continue
        if field is not None:
            values[field].append(line)
    return {k: clean("\n".join(v)) for k, v in values.items()}

def clean(s):
    return "" if s.strip() == "_No response_" else s.strip("\n").strip("\r")

def single(s):
    return " ".join(s.split())

def tag_list(s):
    return list(dict.fromkeys(t.strip() for t in re.split(r"[,，、]", s) if t.strip()))

def prompt_block(text):
    longest = max((len(x) for x in re.findall(TICK + "+", text)), default=0)
    fence = TICK * max(3, longest + 1)
    return f"{fence}text\n{text}\n{fence}"

def write_entry(path, meta, prompt, sections):
    parts = ["---\n" + json.dumps(meta, ensure_ascii=False, indent=2) + "\n---",
             "# " + meta["title"], "## 提示词\n\n" + prompt_block(prompt)]
    parts += [f"## {key}\n\n{value.strip()}" for key, value in sections if value.strip()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n\n".join(parts) + "\n", encoding="utf-8")

def entry(path, root):
    raw = path.read_text(encoding="utf-8")
    require(raw.startswith("---\n") and "\n---\n" in raw[4:], f"{path.name}: 缺元数据")
    header, body = raw[4:].split("\n---\n", 1)
    meta = json.loads(header)
    require(isinstance(meta, dict), f"{path.name}: 元数据须是对象")
    for k in ("title", "category", "summary", "added", "status"):
        require(isinstance(meta.get(k), str) and bool(single(meta[k])), f"{path.name}: 缺少 {k}")
    require(meta["category"] in CATEGORIES and meta["category"] == path.parent.name and
            len(path.relative_to(root / "prompts").parts) == 2, f"{path.name}: 分类和目录不符")
    require(SLUG.fullmatch(path.stem), f"{path.name}: 文件名须为 kebab-case")
    d = date.fromisoformat(meta["added"])
    require(d.isoformat() == meta["added"], f"{path.name}: 日期须 YYYY-MM-DD")
    tags = meta.get("tags", [])
    require(isinstance(tags, list) and all(isinstance(x, str) and x.strip() for x in tags),
            f"{path.name}: tags 须为字符串数组")
    source = meta.get("source_issue")
    require(source is None or (type(source) is int and source > 0), f"{path.name}: 无效 Issue 编号")
    require(meta["status"] in ("draft", "verified"), f"{path.name}: 无效状态")
    block = re.search(r"^## 提示词\s*\n\s*(\x60{3,})text\n([\s\S]*?)\n\1[ \t]*$", body, re.M)
    require(block and block[2].strip(), f"{path.name}: 缺少可复制的提示词正文")
    if meta["status"] == "verified":
        record = root / "evals" / meta["category"] / f"{path.stem}.json"
        require(record.is_file(), f"{path.name}: verified 缺评测记录")
        evidence = json.loads(record.read_text(encoding="utf-8"))
        require(isinstance(evidence, dict) and evidence.get("prompt_sha256") ==
                hashlib.sha256(block[2].encode()).hexdigest(), f"{path.name}: 评测与当前正文不匹配")
        require(all(isinstance(evidence.get(k), str) and evidence[k].strip()
                    for k in ("model", "tested_at", "fixture", "observed_output", "reviewer")) and
                evidence.get("passed") is True, f"{path.name}: 评测证据不完整或未通过")
        date.fromisoformat(evidence["tested_at"])
    return meta

def entries(root):
    rows, seen = [], set()
    for p in sorted((root / "prompts").rglob("*.md")):
        meta = entry(p, root)
        issue = meta.get("source_issue")
        require(not issue or issue not in seen, f"重复来源 Issue #{issue}")
        if issue:
            seen.add(issue)
        rows.append((p.relative_to(root).as_posix(), meta))
    return rows

def ingest(root, event):
    issue = event["issue"]
    number = issue["number"]
    require(type(number) is int and number > 0, "无效 Issue 编号")
    for path, meta in entries(root):
        if meta.get("source_issue") == number:
            return path
    fields = get_fields(issue.get("body") or "")
    prompt = fields.get("提示词原文", "")
    require(prompt.strip(), "提示词原文不能为空")
    category = fields.get("分类", "").strip().split(" - ", 1)[0]
    require(category in CATEGORIES, "选择一个有效分类")
    title = single(re.sub(r"^\[Prompt\]\s*", "", issue["title"], count=1))
    require(title, "Issue 标题不能为空")
    slug = fields.get("英文标识", "").strip() or f"prompt-{number}"
    require(SLUG.fullmatch(slug) and len(slug) <= 100, "英文标识须为不超过 100 字符的 kebab-case")
    path = root / "prompts" / category / (slug + ".md")
    require(not path.exists(), f"已存在 {slug}；为防覆盖，请改用另一个英文标识")
    scenarios = fields.get("适用场景", "")
    summary = single(fields.get("一句话场景") or next(iter(scenarios.splitlines()), "") or title)
    added = date.fromisoformat(issue["created_at"][:10]).isoformat()
    meta = {"title": title, "category": category, "status": "draft", "tags": tag_list(fields.get("标签", "")),
            "summary": summary, "added": added, "source_issue": number}
    sections = [(k, fields.get(k, "")) for k in ("适用场景", "为什么好用", "可选变体")]
    sections.append(("来源", fields.get("来源") or f"Issue #{number}"))
    write_entry(path, meta, prompt, sections)
    return path.relative_to(root).as_posix()

def cell(s):
    # Render user-provided text as text, not index markup.
    s = single(s)
    return re.sub(r"[&<>&\\|\[\]*_~\x60]", lambda m: f"&#{ord(m[0])};", s)

def sync(root, check=False):
    rows = entries(root)
    p = root / "README.md"
    old = p.read_text(encoding="utf-8")
    require(old.count(START) == old.count(END) == 1 and old.index(START) < old.index(END), "README 索引标记错误")
    prefix, rest = old.split(START, 1)
    _, suffix = rest.split(END, 1)
    lines = [START, "| 标题 | 分类 | 状态 | 标签 | 适用场景 | 收录日期 |",
             "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    for path, m in sorted(rows, key=lambda row: (row[1]["category"], row[0])):
        status = "✅ verified" if m["status"] == "verified" else "📝 draft"
        lines.append(f"| [{cell(m['title'])}](./{path}) | {m['category']} | {status} | "
                     f"{cell('、'.join(m.get('tags', [])))} | {cell(m['summary'])} | {m['added']} |")
    lines.append(END)
    new = prefix + "\n".join(lines) + suffix
    if check:
        require(new == old, "README 索引有变化：先运行 sync-readme 再提交")
    elif new != old:
        p.write_text(new, encoding="utf-8")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("action", choices=("ingest", "validate", "sync-readme"))
    p.add_argument("--event", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    try:
        if args.action == "ingest":
            event_file = args.event or Path(os.environ["GITHUB_EVENT_PATH"])
            path = ingest(args.root, json.loads(event_file.read_text(encoding="utf-8")))
            print(path)
            if os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                    f.write(f"file_path={path}\n")
        elif args.action == "validate":
            print(f"已校验 {len(entries(args.root))} 条提示词")
        else:
            sync(args.root, args.check)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"提示词库：{exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
