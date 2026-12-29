# -*- coding: utf-8 -*-
"""
交付前自检。

用法:
    python check_report.py --md 报告.md [--figures figures.json] [--rating rating.json]

检查项:
    1. 七章齐全（## 一、…## 七、）
    2. 第一章不含文字表格
    3. 每张图/表都有题注，图下有资料来源或注
    4. 无未替换的 {{fig:…}} / {{tab:…}} 占位符
    5. 无 ** / $ / 残留 markdown 标记
    6. figures.json 中的图片文件存在；闸门图每个环节至少一条"可不付"
    7. rating.json 可复算，且与正文结论一致（不一致仅告警，允许分析师越级）
    8. 正文字数在 6000–13000 区间（告警）
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import argparse
import json
import re
from pathlib import Path

CHAPTERS = ["一、", "二、", "三、", "四、", "五、", "六、", "七、"]


def load_json(p):
    if not p:
        return None
    path = Path(p)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def compute_rating(r):
    maxs = r.get("max") or {}
    s = r.get("scores") or {}
    total = sum(maxs.values()) or 0
    if not total:
        return None
    coef = sum(min(s.get(k, 0), maxs.get(k, 0)) for k in maxs) / total * 100
    level = None
    for item in sorted(r.get("mapping", []), key=lambda x: x["min"], reverse=True):
        if coef >= item["min"]:
            level = item["level"]
            break
    return coef, level


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True)
    ap.add_argument("--figures", default=None)
    ap.add_argument("--rating", default=None)
    args = ap.parse_args()

    text = Path(args.md).read_text(encoding="utf-8")
    lines = text.split("\n")
    errors, warns = [], []

    # 1 章节
    for c in CHAPTERS:
        if not any(l.strip().startswith("## " + c) for l in lines):
            errors.append(f"缺少章节: {c}")

    # 2 第一章无表格
    try:
        i1 = next(i for i, l in enumerate(lines) if l.strip().startswith("## 一、"))
        i2 = next(i for i, l in enumerate(lines) if l.strip().startswith("## 二、"))
        ch1 = lines[i1:i2]
        if any(l.strip().startswith("|") for l in ch1):
            errors.append("第一章出现文字表格（规范要求：第一章只用段落，分层表用贴图）")
    except StopIteration:
        pass

    # 3 图题与来源
    for i, l in enumerate(lines):
        if l.strip().startswith("!["):
            back = [x.strip() for x in lines[max(0, i - 3):i] if x.strip()]
            if not back or not re.match(r"^(图|表)\s*\d+", back[-1]):
                errors.append(f"第{i + 1}行图片上方缺少题注（图N … / 表N …）")
            forward = [x.strip() for x in lines[i + 1:i + 5] if x.strip()]
            if not any(x.startswith(("资料来源", "注：", "注:")) for x in forward):
                warns.append(f"第{i + 1}行图片下方缺少“资料来源/注”")

    # 4 占位符
    if "{{" in text:
        left = re.findall(r"\{\{[^}]+\}\}", text)
        errors.append("存在未替换占位符: " + ", ".join(sorted(set(left))))

    # 5 残留标记与重复编号（v3 允许 ** / <u> / * 三样式）
    if re.search(r"\$[^$\n]+\$", text):
        errors.append("正文残留 LaTeX 公式（$…$）")
    dup_hits = re.findall(r"[（(][1-9][）)]\s*(?:第[一二三四五六七八九十]+|[一二三四五]、)", text)
    if dup_hits:
        warns.append("存在重复分点编号：" + ", ".join(dup_hits[:5]))
    if re.search(r"^#{4,}\s", text, flags=re.M):
        warns.append("存在四级及以下标题，脚本只映射到三级，可能丢失层级")

    # 6 图件配置
    fig = load_json(args.figures)
    if fig:
        out = Path(args.md).parent / "images"
        for key in ("structure", "cashflow", "valves"):
            if fig.get(key) and not (out / f"{key}.png").exists():
                errors.append(f"缺少图片 images/{key}.png（请先运行 make_figs.py）")
        if fig.get("spv", {}).get("enabled") and not (out / "spv.png").exists():
            errors.append("缺少图片 images/spv.png")
        if fig.get("channel") and not (out / "channel.png").exists():
            errors.append("缺少图片 images/channel.png")
        items = (fig.get("valves") or {}).get("items", [])
        for idx, it in enumerate(items[:-1], 1):
            if not it.get("nopay"):
                errors.append(f"闸门图第{idx}个环节“{it.get('actor', '')}”未标注可不付情形")
        if items and not (fig.get("valves") or {}).get("result"):
            warns.append("闸门图未配置 result（底部结论条）")

    # 7 定级一致性
    rating = load_json(args.rating)
    if rating:
        if rating.get("gate") in ("L3", "L4"):
            errors.append(f"准入判定为 {rating['gate']}：不属于本技能覆盖范围（应给 6- 及以下或不承接）")
        calc = compute_rating(rating)
        if calc:
            coef, level = calc
            override = (rating.get("override") or {}).get("level")
            final = override or level
            tail = text[-2500:]
            m = re.findall(r"定级\s*([0-9]+[+-]?)", tail)
            if not m:
                warns.append("结论段未出现“定级X”表述")
            elif final and m[-1] != final:
                ov = rating.get("override") or {}
                if ov.get("level") and ov.get("reason"):
                    warns.append(f"正文结论 {m[-1]} 与最终级别 {final} 不同（已按分析师调整处理）")
                else:
                    errors.append(f"正文结论 {m[-1]} 与 rating.json 计算级别 {final} 不一致（如为分析师调整，请在 override 中注明理由）")
            print(f"定级复算：系数 {coef:.1f}% → {level}（最终 {final}）")

    # 7b 债权管道图与被保障债权清单一致性
    ch = (fig or {}).get("channel") if fig else None
    if ch:
        covered = float(ch.get("covered_total") or 0)
        payable = float(ch.get("abs_total") or 0)
        if covered <= 0 or payable <= 0:
            errors.append("channel 必须填写 covered_total 与 abs_total（被保障债权本息 / ABS应付本息）")
        else:
            cov = covered / payable
            print(f"被保障债权覆盖倍数：{covered:.2f}亿 / {payable:.2f}亿 = {cov:.2f}倍")
            loans = ch.get("loan_principals") or []
            principal = float(ch.get("principal_total") or 0)
            if loans and principal and abs(sum(loans) - principal) > 0.02:
                errors.append(
                    f"channel 三笔债权本金之和 {sum(loans):.3f}亿 与 principal_total {principal:.3f}亿 不一致")
            if cov < 1.0:
                if "处置" not in text or "折价" not in text:
                    errors.append("覆盖倍数<1：正文必须写明缺口依赖资产处置并按70%/80%折价测算")
                score = float((rating or {}).get("scores", {}).get("coverage", 0))
                if score >= 24:
                    errors.append(f"覆盖倍数<1，但 rating.json 覆盖完整性得分 {score:.0f}≥24，打分与事实矛盾")
            elif "穿透" not in text and "结构" not in text:
                warns.append("金额保障充足：正文应说明不确定性主要在穿透结构而非金额")

    # 8 字数（v3 适度瘦身至 4500–6500）
    plain = re.sub(r"[#|\-*`>!\s]", "", text)
    if len(plain) < 4500:
        warns.append(f"正文约 {len(plain)} 字，低于建议区间 4500–6500")
    elif len(plain) > 6500:
        warns.append(f"正文约 {len(plain)} 字，高于建议区间 4500–6500")

    for w in warns:
        print("[警告] " + w)
    for e in errors:
        print("[错误] " + e)
    if errors:
        sys.exit(1)
    print("自检通过")


if __name__ == "__main__":
    main()
