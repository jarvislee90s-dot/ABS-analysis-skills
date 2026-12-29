#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
markdown 表格 → PNG 贴图（v3：零误判着色 + 对比表显式优劣标记 + Token级防断行）
着色规则（严格防误伤）：
1. 表头行（i == 0）与第一列维度名（j == 0）永不着色。
2. 模式 A（显式前缀标记，用于对比大表的“本期”列）：
   - `[+]文本` → 剥离标记，浅绿底 #E6F4EA + 深绿加粗 #137333（相对优势）
   - `[-]文本` → 剥离标记，浅红底 #FCE8E6 + 深红加粗 #C5221F（相对劣势）
   - `[=]文本` → 剥离标记，保持素净底色（持平/中性）
3. 模式 B（评价列自动红绿灯）：
   - 仅当表头 rows[0][j] 含“评价/判定/状态/结论/等级”且 j > 0 时启用，绝不误伤普通数据列！
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False

NO_START_PUNCT = set('、，。；：？！）】》”’%,.;:?!)')

TOKEN_RE = re.compile(
    r'[A-Za-z0-9]+(?:[.,~～\-+/×÷:][A-Za-z0-9]+)*%?(?:亿元|万元|元|年|个月|期|日|天|倍|轮|BP|bp)?'
    r'|.'
)

EVAL_HEADER_KW = ('评价', '判定', '状态', '结论', '等级')

GREEN_EXACT = {'优', '优秀', '良好', '稳健', '极高', '扎实', '充裕', '无漏损', '无溢价', '低', '极低', '正', '强', '极强', '高', '无磨损', '平价无溢价', '扎实有效', '较稳健', '较好', '偏强', '偏稳', '稳健偏强', '较强'}
BLUE_EXACT = {'中', '中性', '一般', '可控', '中等', '适中', '常规', '平价', '基本可控', '有限', '中性偏稳'}
RED_EXACT = {'偏弱', '弱', '差', '关注', '偏紧', '偏薄', '偏宽松', '风险', '较高', '偏高', '稀释', '漏损', '溢价', '滞后', '高风险', '不足', '重点关注', '明显偏弱', '需关注', '有稀释', '有漏损', '有溢价', '较弱', '危险'}

GREEN_KW = ('稳健', '无溢价', '0%溢价', '无漏损', '无磨损', '充裕', '扎实')
RED_KW = ('偏弱', '偏紧', '偏薄', '偏高', '稀释', '漏损', '溢价', '滞后', '不足', '高风险', '重点关注', '关注', '风险', '危险')


def char_width(ch):
    return 2 if ord(ch) > 127 else 1


def str_width(s):
    return sum(char_width(ch) for ch in s)


def tokenize(text):
    return TOKEN_RE.findall(text)


def wrap_by_tokens(text, max_units):
    if not text:
        return ''
    out_lines = []
    for para in text.split('\n'):
        tokens = tokenize(para)
        cur = []
        cur_w = 0
        for tok in tokens:
            tw = str_width(tok)
            if not cur:
                if tw > max_units:
                    buf = []
                    bw = 0
                    for ch in tok:
                        cw = char_width(ch)
                        if buf and bw + cw > max_units:
                            out_lines.append(''.join(buf))
                            buf = [ch]
                            bw = cw
                        else:
                            buf.append(ch)
                            bw += cw
                    cur = buf
                    cur_w = bw
                else:
                    cur = [tok]
                    cur_w = tw
            elif cur_w + tw <= max_units or tok in NO_START_PUNCT:
                cur.append(tok)
                cur_w += tw
            else:
                out_lines.append(''.join(cur))
                if tw > max_units:
                    buf = []
                    bw = 0
                    for ch in tok:
                        cw = char_width(ch)
                        if buf and bw + cw > max_units:
                            out_lines.append(''.join(buf))
                            buf = [ch]
                            bw = cw
                        else:
                            buf.append(ch)
                            bw += cw
                    cur = buf
                    cur_w = bw
                else:
                    cur = [tok]
                    cur_w = tw
        if cur:
            out_lines.append(''.join(cur))
    return '\n'.join(out_lines)


def strip_marker(cell_text):
    """提取显式前缀标记 [+]/[-]/[=]，返回 (clean_text, badge_or_None)"""
    s = cell_text.strip()
    if s.startswith('[+]'):
        return s[3:].strip(), ('#E6F4EA', '#137333', True)
    if s.startswith('[-]'):
        return s[3:].strip(), ('#FCE8E6', '#C5221F', True)
    if s.startswith('[=]'):
        return s[3:].strip(), 'neutral'
    return s, None


def classify_badge(raw_text):
    """仅对评价列短标签（≤12字符）判定红绿灯样式"""
    t = re.sub(r'\s+', '', raw_text)
    if not t or len(t) > 12:
        return None
    if t in GREEN_EXACT or any(kw in t for kw in ('0%溢价', '无溢价', '无漏损', '无磨损')):
        return ('#E6F4EA', '#137333', True)
    if t in RED_EXACT:
        return ('#FCE8E6', '#C5221F', True)
    if t in BLUE_EXACT:
        return ('#E8F0FE', '#1967D2', True)
    if any(kw in t for kw in RED_KW):
        return ('#FCE8E6', '#C5221F', True)
    if not any(neg in t for neg in ('不', '未', '缺', '偏')) and any(kw in t for kw in GREEN_KW):
        return ('#E6F4EA', '#137333', True)
    return None


def is_eval_col(header_text):
    return any(kw in header_text for kw in EVAL_HEADER_KW)


def parse_markdown_table(text):
    rows = []
    for raw in text.strip().splitlines():
        line = raw.strip()
        if not line.startswith('|'):
            continue
        if re.match(r'^\|[\s\-:|]+\|$', line):
            continue
        cells = [c.strip() for c in line.split('|')[1:-1]]
        cells = [re.sub(r'\*\*(.*?)\*\*', r'\1', c) for c in cells]
        rows.append(cells)
    if not rows:
        raise ValueError('未解析到表格行：输入应为以 | 分隔的 markdown 表格')
    width = max(len(r) for r in rows)
    rows = [r + [''] * (width - len(r)) for r in rows]
    return rows


def compute_col_units(rows, max_col_units=38, pad=4.5):
    n_cols = len(rows[0])
    units = []
    for j in range(n_cols):
        raw_max = max(max((str_width(p) for p in r[j].split('\n')), default=4) for r in rows)
        capped = min(max(raw_max, 6), max_col_units)
        units.append(capped + pad)
    return units


def render(rows, out_path, font_size=10.5, header_bg='#D9E2F3', max_col_units=38, max_fig_w=11.5, enable_badges=True):
    # 先剥离 [+]/[-]/[=] 显式标记，保证宽度计算准确
    clean_rows = []
    explicit_badges = {}
    for i, r in enumerate(rows):
        cr = []
        for j, cell in enumerate(r):
            if i == 0 or j == 0:
                cr.append(cell)
            else:
                txt, badge = strip_marker(cell)
                cr.append(txt)
                if badge is not None:
                    explicit_badges[(i, j)] = badge
        clean_rows.append(cr)

    col_units = compute_col_units(clean_rows, max_col_units=max_col_units, pad=4.5)
    total_units = sum(col_units)

    wrapped_rows = []
    row_line_counts = []
    for r in clean_rows:
        wr = []
        max_lines = 1
        for j, cell in enumerate(r):
            inner_max = max(col_units[j] - 3.0, 8.0)
            wt = wrap_by_tokens(cell, inner_max)
            wr.append(wt)
            max_lines = max(max_lines, wt.count('\n') + 1)
        wrapped_rows.append(wr)
        row_line_counts.append(max_lines)

    col_w = [u / total_units for u in col_units]
    unit_in = font_size / 72.0 / 2.0 * 1.24
    fig_w = min(max(total_units * unit_in, 5.8), max_fig_w)

    base_line_h = font_size / 72.0 * 1.60
    row_heights_in = [max(lc * base_line_h + 0.14, 0.36) for lc in row_line_counts]
    total_h = sum(row_heights_in)

    fig, ax = plt.subplots(figsize=(fig_w, total_h + 0.12))
    ax.axis('off')
    ax.set_position([0.01, 0.01, 0.98, 0.98])

    tbl = ax.table(
        cellText=wrapped_rows[1:],
        colLabels=wrapped_rows[0],
        cellLoc='center',
        colLoc='center',
        colWidths=col_w,
        loc='center',
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(font_size)

    eval_cols = {j for j, h in enumerate(clean_rows[0]) if j > 0 and is_eval_col(h)}

    for (i, j), cell in tbl.get_celld().items():
        cell.set_edgecolor('#555555')
        cell.set_linewidth(0.75)
        cell.set_height(row_heights_in[i] / total_h)
        cell.PAD = 0.06
        if i == 0:
            cell.set_facecolor(header_bg)
            cell.set_text_props(weight='bold', color='#1a1a1a')
        elif j == 0:
            cell.set_facecolor('#FFFFFF' if i % 2 == 1 else '#F8FAFD')
            cell.set_text_props(color='#222222')
        else:
            badge = None
            if enable_badges:
                exp = explicit_badges.get((i, j))
                if exp == 'neutral':
                    badge = None
                elif exp is not None:
                    badge = exp
                elif j in eval_cols:
                    badge = classify_badge(clean_rows[i][j])
            if badge:
                bg, fg, is_bold = badge
                cell.set_facecolor(bg)
                cell.set_text_props(weight='bold' if is_bold else 'normal', color=fg)
            else:
                cell.set_facecolor('#FFFFFF' if i % 2 == 1 else '#F8FAFD')
                cell.set_text_props(color='#222222')

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220, bbox_inches='tight', facecolor='white', pad_inches=0.06)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description='markdown 表格 → PNG 贴图（v3：零误判着色 + 显式对比标注）')
    parser.add_argument('--table-file', required=True, help='markdown 表格文件路径')
    parser.add_argument('--out', required=True, help='输出 PNG 路径')
    parser.add_argument('--font-size', type=float, default=10.5, help='字号（默认10.5）')
    parser.add_argument('--max-col-units', type=int, default=38, help='单列最大半角宽度（默认38）')
    parser.add_argument('--no-badges', action='store_true', help='禁用着色')
    args = parser.parse_args()

    text = Path(args.table_file).read_text(encoding='utf-8-sig')
    rows = parse_markdown_table(text)
    render(rows, args.out, font_size=args.font_size, max_col_units=args.max_col_units, enable_badges=not args.no_badges)
    print(f'表格贴图已生成：{args.out}（{len(rows)}行 × {len(rows[0])}列）')


if __name__ == '__main__':
    main()
