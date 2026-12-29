# -*- coding: utf-8 -*-
"""
图表自动编号（可重复运行）。

约定:
    图题: 图 [structure] 本交易结构与现金流路径
    表题: 表 [layers] 证券分层情况
    正文引用: {{fig:structure}} / {{tab:layers}}

脚本按出现顺序统一编号（图、表各自从 1 开始），并回填正文引用。
没有出现的图/表自然不占号，实现"缺图自动顺位"。

编号完成后会把 key→序号 记到同目录的 `<md>.figmap.json`；再次运行时先据此
把已编号的题注还原成 token 再重排，因此新增/删除图后重跑一次即可重新顺位。
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import argparse
import json
import re
from pathlib import Path

CAP = re.compile(r"^(图|表)\s*\[([A-Za-z0-9_-]+)\]\s*(.*)$")
TOK = re.compile(r"\{\{(fig|tab):([A-Za-z0-9_-]+)\}\}")
NUMCAP = re.compile(r"^(图|表)(\d+)\s+(.+)$")
NUMREF = re.compile(r"(图|表)(\d+)")


def load_map(path):
    p = Path(path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def restore(text, mapping):
    """把上一轮写下的 图N/表N 还原成 token，便于重新顺位。"""
    rev = {}
    for kind in ("图", "表"):
        rev[kind] = {v: k for k, v in (mapping.get(kind) or {}).items()}
    if not rev["图"] and not rev["表"]:
        return text

    out = []
    for line in text.split("\n"):
        m = NUMCAP.match(line.strip())
        if m and int(m.group(2)) in rev[m.group(1)]:
            key = rev[m.group(1)][int(m.group(2))]
            out.append(f"{m.group(1)} [{key}] {m.group(3)}")
        else:
            out.append(line)
    body = "\n".join(out)

    def repl(m):
        kind = m.group(1)
        key = rev[kind].get(int(m.group(2)))
        if not key:
            return m.group(0)
        return "{{%s:%s}}" % ("fig" if kind == "图" else "tab", key)

    return NUMREF.sub(repl, body)


def renumber(text):
    lines = text.split("\n")
    numbers = {"图": {}, "表": {}}
    counters = {"图": 0, "表": 0}
    out = []
    for line in lines:
        m = CAP.match(line.strip())
        if m:
            kind, key, rest = m.group(1), m.group(2), m.group(3).strip()
            if key in numbers[kind]:
                raise ValueError(f"{kind} [{key}] 重复定义")
            counters[kind] += 1
            numbers[kind][key] = counters[kind]
            out.append(f"{kind}{counters[kind]} {rest}".rstrip())
        else:
            out.append(line)

    missing = set()

    def repl(m):
        kind, key = m.group(1), m.group(2)
        mp = numbers["图" if kind == "fig" else "表"]
        if key not in mp:
            missing.add(f"{kind}:{key}")
            return m.group(0)
        return ("图" if kind == "fig" else "表") + str(mp[key])

    body = "\n".join(out)
    body = TOK.sub(repl, body)
    if missing:
        raise ValueError("引用了未定义图表的编号: " + ", ".join(sorted(missing)))
    return body, numbers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    p = Path(args.md)
    text = p.read_text(encoding="utf-8")

    map_path = p.with_suffix(p.suffix + ".figmap.json")
    mapping = load_map(map_path)
    if mapping:
        text = restore(text, mapping)

    body, numbers = renumber(text)
    target = Path(args.out) if args.out else p
    target.write_text(body, encoding="utf-8")
    map_path.write_text(json.dumps(numbers, ensure_ascii=False, indent=2), encoding="utf-8")
    print("图: " + ", ".join(f"{k}={v}" for k, v in numbers["图"].items()))
    print("表: " + ", ".join(f"{k}={v}" for k, v in numbers["表"].items()))
    print(f"已写入 {target}")


if __name__ == "__main__":
    main()
