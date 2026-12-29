# -*- coding: utf-8 -*-
"""
一条命令跑完类REITs报告构建：图件 → 编号 → Word → 自检。

用户无需编辑 JSON：
    python build.py --project-dir . --scores "legal=25,coverage=24,control=10,principal=8"
    python build.py --project-dir . --level 5+

约定（可覆盖）：
    报告正文 报告.md
    图件配置 figures.json
    定级配置 rating.json
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import argparse
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_RATING = HERE.parent / "assets" / "rating.default.json"


def run(cmd):
    print("> " + " ".join(str(c) for c in cmd))
    r = subprocess.run([str(c) for c in cmd], text=True)
    if r.returncode != 0:
        sys.exit(r.returncode)


def parse_scores(text):
    out = {}
    for part in text.split(","):
        k, v = part.split("=")
        out[k.strip()] = float(v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project-dir", default=".")
    ap.add_argument("--md", default="报告.md")
    ap.add_argument("--figures", default="figures.json")
    ap.add_argument("--rating", default="rating.json")
    ap.add_argument("--scores", default=None, help="legal=25,coverage=24,control=10,principal=8")
    ap.add_argument("--level", default=None, help="分析师指定最终级别，如 5+")
    ap.add_argument("--skip-figs", action="store_true")
    ap.add_argument("--no-check", action="store_true")
    args = ap.parse_args()

    proj = Path(args.project_dir).resolve()
    md = proj / args.md
    figs = proj / args.figures
    rating = proj / args.rating
    if not md.exists():
        sys.exit(f"找不到报告：{md}")

    # 1 定级配置：有 --scores/--level 时自动生成或覆盖
    if args.scores or args.level:
        base = {}
        if DEFAULT_RATING.exists():
            base = json.loads(DEFAULT_RATING.read_text(encoding="utf-8"))
        if rating.exists():
            base.update(json.loads(rating.read_text(encoding="utf-8")))
        if args.scores:
            base["scores"] = {**base.get("scores", {}), **parse_scores(args.scores)}
        if args.level:
            base.setdefault("override", {})
            base["override"] = {"level": args.level, "reason": args.level and "分析师指定"}
        rating.write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写入定级配置：{rating}")

    # 2 图件
    if not args.skip_figs:
        if figs.exists():
            run([sys.executable, HERE / "make_figs.py", "--config", figs, "--out", proj / "images"])
        else:
            print(f"[跳过图件] 未找到 {figs}，如需生成请先创建 figures.json")

    # 3 编号
    run([sys.executable, HERE / "renumber.py", "--md", md])

    # 4 Word
    run([sys.executable, HERE / "generate_docx.py", "--md", md, "--output-dir", proj])

    # 5 自检
    if not args.no_check:
        cmd = [sys.executable, HERE / "check_report.py", "--md", md]
        if figs.exists():
            cmd += ["--figures", figs]
        if rating.exists():
            cmd += ["--rating", rating]
        r = subprocess.run([str(c) for c in cmd], text=True)
        if r.returncode != 0:
            sys.exit(r.returncode)
    print("完成")


if __name__ == "__main__":
    main()
