#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
无外部差补分散资产池 ABS/ABN 结构分析报告 Word 生成脚本（v3）
核心特性：
- 标题 keep_with_next，避免章标题孤悬页底
- 图片居中且 keep_with_next，确保与紧邻的图题/表题同页
- 自动识别图题/表题（如 图1 ... / 表1 ...），居中、小号灰黑微软雅黑
- 支持三种 Word 行内富文本样式及嵌套组合：
  - **...**  → 加粗（核心结论、分点领起句、最终定级符号）
  - <u>...</u> → 下划线（关键风险警示、条款漏洞、量化降档警戒线）
  - *...*    → 斜体（数据/条款出处、口径说明、局限提示）
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
import argparse
import yaml
import re


def to_size(val):
    if val is None:
        return None
    s = str(val).strip()
    if s.endswith('pt'):
        return Pt(float(s[:-2]))
    if s.endswith('in'):
        return Inches(float(s[:-2]))
    return Pt(float(s))


def apply_format_to_run(run, fmt, bold=None, underline=False, italic=None):
    if fmt.get('font_name'):
        run.font.name = fmt['font_name']
        run.element.rPr.rFonts.set(qn('w:eastAsia'), fmt['font_name'])
    if fmt.get('font_size'):
        run.font.size = to_size(fmt['font_size'])
    if bold is not None:
        run.bold = bold
    elif fmt.get('bold') is not None:
        run.bold = fmt['bold']
    if italic is not None:
        run.italic = italic
    elif fmt.get('italic') is not None:
        run.italic = fmt['italic']
    if underline:
        run.underline = True
    if fmt.get('color'):
        c = fmt['color'].lstrip('#')
        run.font.color.rgb = RGBColor(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def apply_paragraph_format(p, fmt):
    pf = p.paragraph_format
    if fmt.get('align') == 'center':
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif fmt.get('align') == 'right':
        pf.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if fmt.get('line_spacing') is not None:
        ls = fmt['line_spacing']
        if isinstance(ls, (int, float)) or (isinstance(ls, str) and ls.replace('.', '', 1).isdigit()):
            pf.line_spacing = float(ls)
        else:
            pf.line_spacing = to_size(ls)
    if fmt.get('space_before') is not None:
        pf.space_before = to_size(fmt['space_before'])
    if fmt.get('space_after') is not None:
        pf.space_after = to_size(fmt['space_after'])


# 匹配 **bold** / <u>underline</u> / *italic*（优先长标记，避免 * 吞掉 **）
INLINE_RE = re.compile(r'(\*\*[^*\n]+?\*\*|<u>.+?</u>|\*[^*\n]+?\*)')


def emit_inline_runs(p, text, fmt, bold=False, underline=False, italic=False):
    pos = 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            plain = text[pos:m.start()]
            run = p.add_run(plain)
            apply_format_to_run(run, fmt, bold=bold, underline=underline, italic=italic)
        tok = m.group(0)
        if tok.startswith('**') and tok.endswith('**'):
            emit_inline_runs(p, tok[2:-2], fmt, bold=True, underline=underline, italic=italic)
        elif tok.startswith('<u>') and tok.endswith('</u>'):
            emit_inline_runs(p, tok[3:-4], fmt, bold=bold, underline=True, italic=italic)
        elif tok.startswith('*') and tok.endswith('*'):
            emit_inline_runs(p, tok[1:-1], fmt, bold=bold, underline=underline, italic=True)
        pos = m.end()
    if pos < len(text):
        run = p.add_run(text[pos:])
        apply_format_to_run(run, fmt, bold=bold, underline=underline, italic=italic)


def add_styled_paragraph(doc, text, fmt):
    p = doc.add_paragraph()
    apply_paragraph_format(p, fmt)
    emit_inline_runs(
        p,
        text,
        fmt,
        bold=bool(fmt.get('bold', False)),
        underline=False,
        italic=bool(fmt.get('italic', False)),
    )
    return p


def add_table(doc, rows, style_cfg):
    table_cfg = style_cfg.get('table', {})
    header_cfg = table_cfg.get('header', {})
    cell_cfg = table_cfg.get('cell', {})
    table_style = table_cfg.get('style', 'Table Grid')
    n_cols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=n_cols, style=table_style)
    for i, row_data in enumerate(rows):
        for j in range(n_cols):
            cell_text = row_data[j] if j < len(row_data) else ''
            cell = table.cell(i, j)
            cell.text = ''
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = Pt(14)
            cfg = header_cfg if i == 0 else cell_cfg
            run = p.add_run(cell_text.strip())
            run.font.name = cfg.get('font_name', '微软雅黑')
            run.element.rPr.rFonts.set(qn('w:eastAsia'), cfg.get('font_name', '微软雅黑'))
            run.font.size = to_size(cfg.get('font_size', '10pt'))
            run.bold = cfg.get('bold', False)
            if cfg.get('color'):
                c = cfg['color'].lstrip('#')
                run.font.color.rgb = RGBColor(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
            if i == 0 and header_cfg.get('bg_color'):
                shading = OxmlElement('w:shd')
                shading.set(qn('w:fill'), header_cfg['bg_color'].lstrip('#'))
                shading.set(qn('w:val'), 'clear')
                cell._tc.get_or_add_tcPr().append(shading)


def is_caption(text):
    return bool(re.match(r'^(图|表)\s*[0-9一二三四五六七八九十]+(?:[：:.\s、\-—])', text.strip()))


def parse_markdown(md_text):
    lines = md_text.split('\n')
    paragraphs = []
    i = 0
    while i < len(lines):
        line = lines[i]

        m = re.match(r'^(#{1,3})\s+(.+)', line)
        if m:
            paragraphs.append(('heading', len(m.group(1)), m.group(2).strip()))
            i += 1
            continue

        m = re.match(r'^!\[(.*?)\]\((.+?)\)', line.strip())
        if m:
            paragraphs.append(('image', m.group(2).strip(), m.group(1).strip()))
            i += 1
            continue

        if line.strip().startswith('|'):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                raw = lines[i].strip()
                if re.match(r'^\|[\s\-:|]+\|$', raw):
                    i += 1
                    continue
                cells = [c.strip() for c in raw.split('|')[1:-1]]
                table_lines.append(cells)
                i += 1
            if table_lines:
                paragraphs.append(('table', table_lines))
            continue

        if line.strip():
            paragraphs.append(('paragraph', line.strip()))
        i += 1
    return paragraphs


HEADING_MAP = {
    1: 'report_title',
    2: 'chapter_heading',
    3: 'sub_heading',
}


def clean_title_for_filename(title):
    t = re.sub(r'[「」""\'\'\\/:*?"<>|]', '', title).strip()
    t = re.sub(r'结构分析报告$', '', t).strip()
    t = re.sub(r'结构分析$', '', t).strip()
    return t


def generate_report(md_path, config_path, output_dir='.'):
    with open(config_path, 'r', encoding='utf-8') as f:
        style_cfg = yaml.safe_load(f)
    with open(md_path, 'r', encoding='utf-8-sig') as f:
        md_text = f.read()

    elements = parse_markdown(md_text)
    doc = Document()

    page_cfg = style_cfg.get('page', {})
    for section in doc.sections:
        for key in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
            val = page_cfg.get(key)
            if val:
                setattr(section, key, to_size(val))

    types_cfg = style_cfg.get('types', {})
    image_cfg = style_cfg.get('image', {})
    caption_cfg = types_cfg.get('caption', {
        'font_name': '微软雅黑',
        'font_size': '10pt',
        'bold': False,
        'color': '444444',
        'align': 'center',
        'line_spacing': 1.2,
        'space_before': '2pt',
        'space_after': '10pt',
    })

    for idx, elem in enumerate(elements):
        etype = elem[0]

        if etype == 'heading':
            type_name = HEADING_MAP.get(elem[1], 'body')
            fmt = types_cfg.get(type_name, types_cfg.get('body', {}))
            p = add_styled_paragraph(doc, elem[2], fmt)
            p.paragraph_format.keep_with_next = True

        elif etype == 'paragraph':
            text = elem[1]
            prev_is_img = (idx > 0 and elements[idx - 1][0] == 'image')
            next_is_img = (idx + 1 < len(elements) and elements[idx + 1][0] == 'image')
            if is_caption(text) and (prev_is_img or next_is_img):
                p = add_styled_paragraph(doc, text, caption_cfg)
                if next_is_img:
                    p.paragraph_format.keep_with_next = True
            else:
                add_styled_paragraph(doc, text, types_cfg.get('body', {}))

        elif etype == 'image':
            path = elem[1]
            if not Path(path).is_absolute():
                md_dir = Path(md_path).parent
                path = str(md_dir / path)
            if Path(path).exists():
                p = doc.add_paragraph()
                apply_paragraph_format(p, image_cfg)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if idx + 1 < len(elements) and elements[idx + 1][0] == 'paragraph' and is_caption(elements[idx + 1][1]):
                    p.paragraph_format.keep_with_next = True
                run = p.add_run()
                width = image_cfg.get('width')
                if width:
                    run.add_picture(path, width=to_size(width))
                else:
                    run.add_picture(path)
            else:
                print(f'[警告] 图片不存在，已跳过：{path}')

        elif etype == 'table':
            add_table(doc, elem[1], style_cfg)

    title = 'ABS结构分析报告'
    for elem in elements:
        if elem[0] == 'heading' and elem[1] == 1:
            title = elem[2]
            break

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_title = clean_title_for_filename(title)
    output_path = out_dir / f'「{clean_title}」结构分析.docx'
    doc.save(str(output_path))
    return str(output_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='无外部差补分散资产池 ABS/ABN 结构分析报告 Word 生成（v3）')
    parser.add_argument('--md', required=True, help='Markdown 文件路径')
    parser.add_argument('--config', default=None, help='格式配置文件路径（默认同目录 format_config.yaml）')
    parser.add_argument('--output-dir', default='.', help='输出目录')
    args = parser.parse_args()

    config_path = args.config
    if config_path is None:
        config_path = str(Path(__file__).parent / 'format_config.yaml')

    output_path = generate_report(args.md, config_path, args.output_dir)
    print(f'报告已生成：{output_path}')
