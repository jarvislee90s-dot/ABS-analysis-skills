# -*- coding: utf-8 -*-
"""
类REITs 固定图件生成器（配置驱动，不改代码换项目）。

用法:
    python make_figs.py --config figures.json --out images/

支持四类图:
    structure  交易结构图（主体 + SPV + 底层资产 + 资金/信用箭头）
    spv        SPV 穿透图（股权线 / 债权线，enabled=false 时自动跳过）
    cashflow   现金流路径与分配顺序图
    valves     N 道闸门图（每个环节标注"可不付"情形）

约定: 坐标系统 0-100（x 向右、y 向上），节点用左上角 (x, y) 与宽高 (w, h) 定位。
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

NAVY = "#1F3864"
BLUE = "#2E75B6"
LBLUE = "#DEEBF7"
GREY = "#F2F2F2"
RED = "#C00000"
ORANGE = "#ED7D31"

STYLES = {
    "holder": ("#FBE5D6", ORANGE),
    "carrier": (LBLUE, BLUE),
    "spv": ("#E2EFDA", "#548235"),
    "asset": ("#FFF2CC", "#BF9000"),
    "support": ("#FBE5D6", ORANGE),
    "neutral": (GREY, "#7F7F7F"),
}

KIND_COLOR = {"setup": BLUE, "cash": RED, "support": ORANGE, "neutral": "#7F7F7F"}
KIND_STYLE = {"setup": "-", "cash": "-", "support": "-", "neutral": "-"}


def _box(ax, node, default_fc=None, default_ec=None):
    st = node.get("style", "neutral")
    fc, ec = STYLES.get(st, (default_fc or LBLUE, default_ec or BLUE))
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    p = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.9",
        linewidth=1.2, edgecolor=ec, facecolor=fc, zorder=2,
    )
    ax.add_patch(p)
    tfs = node.get("title_size", 10.8)
    fs = node.get("font_size", 8.8)
    label = node.get("label", "")
    sub = node.get("sub", "")
    if sub:
        ax.text(x + w / 2, y + h - 2.6, label, ha="center", va="center",
                fontsize=tfs, fontweight="bold", color=NAVY, zorder=3)
        ax.text(x + w / 2, y + 2.9, sub, ha="center", va="center",
                fontsize=fs, color="#333333", zorder=3)
    else:
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center",
                fontsize=tfs, fontweight="bold", color=NAVY, zorder=3)
    return {"x": x, "y": y, "w": w, "h": h}


def _anchor(a, b, pad=0.4, offset=0.0):
    """按相对方向选择矩形边框中点；offset 为垂直方向偏移（数据单位）。"""
    acx, acy = a["x"] + a["w"] / 2, a["y"] + a["h"] / 2
    bcx, bcy = b["x"] + b["w"] / 2, b["y"] + b["h"] / 2
    dx, dy = bcx - acx, bcy - acy
    if abs(dx) >= abs(dy):
        if dx >= 0:
            p1 = (a["x"] + a["w"] + pad, acy + offset); p2 = (b["x"] - pad, bcy + offset)
        else:
            p1 = (a["x"] - pad, acy + offset); p2 = (b["x"] + b["w"] + pad, bcy + offset)
    else:
        if dy >= 0:
            p1 = (acx + offset, a["y"] + a["h"] + pad); p2 = (bcx + offset, b["y"] - pad)
        else:
            p1 = (acx + offset, a["y"] - pad); p2 = (bcx + offset, b["y"] + b["h"] + pad)
    return p1, p2


def _arrow(ax, p1, p2, edge):
    kind = edge.get("kind", "setup")
    color = edge.get("color", KIND_COLOR.get(kind, BLUE))
    ls = edge.get("ls", KIND_STYLE.get(kind, "-"))
    if edge.get("dashed"):
        ls = (0, (3, 2))
    a = FancyArrowPatch(
        p1, p2, arrowstyle="-|>", mutation_scale=13, linewidth=1.4,
        color=color, linestyle=ls,
        connectionstyle=f"arc3,rad={edge.get('curve', 0)}", zorder=1,
    )
    ax.add_patch(a)
    label = edge.get("label", "")
    if label:
        frac = edge.get("label_pos", 0.5)
        mx = p1[0] + (p2[0] - p1[0]) * frac
        my = p1[1] + (p2[1] - p1[1]) * frac + edge.get("label_dy", 0)
        ax.text(mx, my, label, ha=edge.get("ha", "center"), va="center",
                fontsize=edge.get("font_size", 8.4), color=color, zorder=4,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.95))


def auto_layout(cfg):
    """未给坐标时按配置顺序做网格布局（3列，逐行），保证不重叠。"""
    nodes = cfg.get("nodes", [])
    if not nodes:
        return cfg
    if not any("x" not in n for n in nodes):
        return cfg
    n = len(nodes)
    cols = 3 if n <= 9 else 4
    rows = (n + cols - 1) // cols
    w = min(28.0, (92.0 - 6.0 * (cols - 1)) / cols)
    h = min(12.0, (76.0 - 6.0 * (rows - 1)) / rows)
    for i, node in enumerate(nodes):
        r, c = divmod(i, cols)
        node["w"] = node.get("w", w)
        node["h"] = node.get("h", h)
        node["x"] = 5.0 + c * (w + 6.0)
        node["y"] = 86.0 - h - r * (h + 6.0)
    return cfg


def render_box(cfg, out_path, figsize=(8.0, 5.0)):
    cfg = auto_layout(cfg)
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    nodes = {n["id"]: _box(ax, n) for n in cfg.get("nodes", [])}
    for e in cfg.get("edges", []):
        if e["from"] not in nodes or e["to"] not in nodes:
            raise ValueError(f"边引用了不存在的节点: {e}")
        p1, p2 = _anchor(nodes[e["from"]], nodes[e["to"]], e.get("pad", 0.4), e.get("offset", 0.0))
        _arrow(ax, p1, p2, e)
    note = cfg.get("note")
    if note:
        ax.text(50, 2.6, note, ha="center", va="center", fontsize=7.8, color="#595959")

    # 债权管道图：自动计算并显示被保障债权本息 / ABS应付本息
    covered = float(cfg.get("covered_total") or 0)
    payable = float(cfg.get("abs_total") or 0)
    if covered > 0 and payable > 0:
        cov = covered / payable
        if cov >= 1.0:
            msg = (f"被保障债权本息 {covered:.2f}亿 / ABS应付本息 {payable:.2f}亿 "
                   f"= 覆盖 {cov:.2f}倍｜金额保障充足")
            color = "#548235"
        else:
            msg = (f"被保障债权本息 {covered:.2f}亿 / ABS应付本息 {payable:.2f}亿 "
                   f"= 覆盖 {cov:.2f}倍｜缺口 {payable - covered:.2f}亿，依赖资产处置")
            color = RED
        ax.text(50, 7.2, msg, ha="center", va="center", fontsize=8.6,
                color=color, fontweight="bold", zorder=5)
    fig.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def render_cashflow(cfg, out_path, figsize=(7.4, 5.8)):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 100); ax.set_ylim(-5, 100); ax.axis("off")
    steps = cfg.get("steps", [])
    n = max(len(steps), 1)
    top, bottom = 88.0, 9.0
    pitch = (top - bottom) / max(n - 1, 1)
    h = min(13.0, pitch * 0.80)
    for i, s in enumerate(steps):
        center = top - i * pitch
        y = center - h / 2
        p = FancyBboxPatch((8, y), 88, h, boxstyle="round,pad=0.25,rounding_size=0.9",
                           linewidth=1.2, edgecolor=BLUE, facecolor=LBLUE, zorder=2)
        ax.add_patch(p)
        ax.add_patch(Circle((4.0, center), 2.6, facecolor=NAVY, edgecolor="white", zorder=4))
        ax.text(4.0, center, str(i + 1), ha="center", va="center", fontsize=9,
                color="white", fontweight="bold", zorder=5)
        ax.text(11, y + h - 3.0, s.get("actor", ""), ha="left", va="center",
                fontsize=10.5, fontweight="bold", color=NAVY, zorder=3)
        ax.text(11, y + 3.2, s.get("desc", ""), ha="left", va="center",
                fontsize=8.6, color="#333333", zorder=3)
        tag = s.get("tag")
        if tag:
            ax.text(94, center, tag, ha="right", va="center", fontsize=8.2,
                    color=RED, zorder=3)
        if i < len(steps) - 1:
            ax.annotate("", xy=(52, center - h / 2 - 0.6), xytext=(52, center - pitch + h / 2 + 0.6),
                        arrowprops=dict(arrowstyle="-|>", color="#7F7F7F", lw=1.3))
    note = cfg.get("note")
    if note:
        ax.text(8, -2.6, note, ha="left", va="center", fontsize=7.8, color="#595959")
    fig.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def render_valves(cfg, out_path, figsize=(7.4, 6.4)):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    items = cfg.get("items", [])
    n = max(len(items), 1)
    top, bottom = 80.0, 20.0
    pitch = (top - bottom) / max(n - 1, 1)
    h = min(12.0, pitch * 0.82)
    for i, it in enumerate(items):
        center = top - i * pitch
        y = center - h / 2
        p = FancyBboxPatch((2, y), 58, h, boxstyle="round,pad=0.25,rounding_size=0.9",
                           linewidth=1.2, edgecolor=BLUE, facecolor=LBLUE, zorder=2)
        ax.add_patch(p)
        ax.text(31, y + h - 2.8, it.get("actor", ""), ha="center", va="center",
                fontsize=10.8, fontweight="bold", color=NAVY, zorder=3)
        ax.text(31, y + 3.0, it.get("duty", ""), ha="center", va="center",
                fontsize=8.6, color="#333333", zorder=3)
        nopay = it.get("nopay", [])
        if nopay:
            q = FancyBboxPatch((61, y), 37, h, boxstyle="round,pad=0.25,rounding_size=0.8",
                               linewidth=1.2, edgecolor=RED, facecolor="#FDECEA",
                               linestyle=(0, (3, 2)), zorder=2)
            ax.add_patch(q)
            ax.text(63, y + h - 2.6, "可不付", ha="left", va="center", fontsize=8.4,
                    color=RED, fontweight="bold", zorder=3)
            ax.text(63, y + 3.2, "\n".join(nopay), ha="left", va="center", fontsize=8.2,
                    color="#7F2020", zorder=3, linespacing=1.55)
        if i < len(items) - 1:
            ax.annotate("", xy=(31, center - h / 2 - 0.8), xytext=(31, center - pitch + h / 2 + 0.8),
                        arrowprops=dict(arrowstyle="-|>", color="#7F7F7F", lw=1.3))
    result = cfg.get("result")
    if result:
        p = FancyBboxPatch((2, 4), 96, 8, boxstyle="round,pad=0.25,rounding_size=0.8",
                           linewidth=1.2, edgecolor="#7F7F7F", facecolor=GREY, zorder=2)
        ax.add_patch(p)
        ax.text(50, 8.0, result, ha="center", va="center", fontsize=9.2,
                color="#404040", zorder=3)
    note = cfg.get("note")
    if note:
        ax.text(2, 1.0, note, ha="left", va="center", fontsize=7.6, color="#595959")
    fig.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default="images")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    made = []

    if cfg.get("structure"):
        render_box(cfg["structure"], out / "structure.png",
                   tuple(cfg["structure"].get("figsize", [8.0, 5.0])))
        made.append("structure.png")
    if cfg.get("spv", {}).get("enabled"):
        render_box(cfg["spv"], out / "spv.png",
                   tuple(cfg["spv"].get("figsize", [8.0, 5.0])))
        made.append("spv.png")
    if cfg.get("channel"):
        render_box(cfg["channel"], out / "channel.png",
                   tuple(cfg["channel"].get("figsize", [8.0, 4.6])))
        made.append("channel.png")
    if cfg.get("cashflow"):
        render_cashflow(cfg["cashflow"], out / "cashflow.png",
                        tuple(cfg["cashflow"].get("figsize", [7.4, 5.8])))
        made.append("cashflow.png")
    if cfg.get("valves"):
        render_valves(cfg["valves"], out / "valves.png",
                      tuple(cfg["valves"].get("figsize", [7.4, 6.4])))
        made.append("valves.png")

    print("已生成: " + ", ".join(made) if made else "配置为空，未生成图片")


if __name__ == "__main__":
    main()
