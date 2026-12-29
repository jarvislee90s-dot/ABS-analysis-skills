#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ABS结构分析报告 Word 生成脚本
从 format_config.yaml 读取格式配置，解析 Markdown 内容，生成 Word 文档。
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
    """解析尺寸字符串，返回 docx shared 对象或 float
    '16pt' → Pt(16)
    '5.5in' → Inches(5.5)
    None → None
    """
    if val is None:
        return None
    s = str(val).strip()
    if s.endswith('pt'):
        return Pt(float(s[:-2]))
    if s.endswith('in'):
        return Inches(float(s[:-2]))
    return Pt(float(s))


def apply_format_to_run(run, fmt, bold=None, underline=False, italic=None):
    """将格式配置应用到 run 上（支持加粗/下划线/斜体三样式）"""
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
    """将段落格式配置应用到 paragraph 上"""
    pf = p.paragraph_format
    if fmt.get('align') == 'center':
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif fmt.get('align') == 'right':
        pf.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    if fmt.get('line_spacing') is not None:
        ls = fmt['line_spacing']
        # 数字表示倍数（如1.0, 1.5），带单位表示固定值
        if isinstance(ls, (int, float)) or (isinstance(ls, str) and ls.replace('.','',1).isdigit()):
            pf.line_spacing = float(ls)
        else:
            pf.line_spacing = to_size(ls)

    if fmt.get('space_before') is not None:
        pf.space_before = to_size(fmt['space_before'])
    if fmt.get('space_after') is not None:
        pf.space_after = to_size(fmt['space_after'])


INLINE_RE = re.compile(r'(\*\*[^*\n]+?\*\*|<u>.+?</u>|\*[^*\n]+?\*)')


def _emit_inline_runs(p, text, fmt, bold=False, underline=False, italic=False):
    pos = 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            run = p.add_run(text[pos:m.start()])
            apply_format_to_run(run, fmt, bold=bold, underline=underline, italic=italic)
        tok = m.group(0)
        if tok.startswith('**') and tok.endswith('**'):
            _emit_inline_runs(p, tok[2:-2], fmt, bold=True, underline=underline, italic=italic)
        elif tok.startswith('<u>') and tok.endswith('</u>'):
            _emit_inline_runs(p, tok[3:-4], fmt, bold=bold, underline=True, italic=italic)
        elif tok.startswith('*') and tok.endswith('*'):
            _emit_inline_runs(p, tok[1:-1], fmt, bold=bold, underline=underline, italic=True)
        pos = m.end()
    if pos < len(text):
        run = p.add_run(text[pos:])
        apply_format_to_run(run, fmt, bold=bold, underline=underline, italic=italic)


def add_styled_paragraph(doc, text, fmt):
    """添加带格式的段落，支持行内 **加粗** / <u>下划线</u> / *斜体* 及嵌套组合"""
    p = doc.add_paragraph()
    apply_paragraph_format(p, fmt)
    _emit_inline_runs(
        p,
        text,
        fmt,
        bold=bool(fmt.get('bold', False)),
        underline=False,
        italic=bool(fmt.get('italic', False)),
    )
    return p


def add_table(doc, rows, style_cfg):
    """添加表格"""
    table_cfg = style_cfg.get('table', {})
    header_cfg = table_cfg.get('header', {})
    cell_cfg = table_cfg.get('cell', {})

    table_style = table_cfg.get('style', 'Table Grid')
    table = doc.add_table(rows=len(rows), cols=len(rows[0]), style=table_style)
    table.autofit = False

    ncols = len(rows[0])
    total_w = 5.85
    first_w = 2.05 if ncols <= 4 else 1.2
    rest_w = (total_w - first_w) / max(ncols - 1, 1)
    widths = [first_w] + [rest_w] * (ncols - 1)

    for i, row_data in enumerate(rows):
        for j, cell_text in enumerate(row_data):
            cell = table.cell(i, j)
            cell.text = ''
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = Pt(14)
            cell.width = Inches(widths[j])

            cfg = header_cfg if i == 0 else cell_cfg
            run = p.add_run(cell_text.strip())
            run.font.name = cfg.get('font_name', '微软雅黑')
            run.element.rPr.rFonts.set(qn('w:eastAsia'), cfg.get('font_name', '微软雅黑'))
            run.font.size = to_size(cfg.get('font_size', '10pt'))
            run.bold = cfg.get('bold', False)
            if cfg.get('color'):
                c = cfg['color'].lstrip('#')
                run.font.color.rgb = RGBColor(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))

            # 表头背景色
            if i == 0 and header_cfg.get('bg_color'):
                shading = OxmlElement('w:shd')
                shading.set(qn('w:fill'), header_cfg['bg_color'].lstrip('#'))
                shading.set(qn('w:val'), 'clear')
                cell._tc.get_or_add_tcPr().append(shading)


def parse_markdown(md_text):
    """解析 Markdown 为结构化段落列表"""
    lines = md_text.split('\n')
    paragraphs = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # 标题
        m = re.match(r'^(#{1,3})\s+(.+)', line)
        if m:
            level = len(m.group(1))
            title_text = m.group(2).strip()
            paragraphs.append(('heading', level, title_text))
            i += 1
            continue

        # 图片
        m = re.match(r'^!\[(.*?)\]\((.+?)\)', line)
        if m:
            paragraphs.append(('image', m.group(2), m.group(1)))
            i += 1
            continue

        # 图表标题与注释
        if re.match(r'^图\s*\d+', line.strip()):
            paragraphs.append(('caption', line.strip()))
            i += 1
            continue
        if line.strip().startswith('资料来源') or line.strip().startswith('注：'):
            paragraphs.append(('note', line.strip()))
            i += 1
            continue

        # 表格
        if line.strip().startswith('|'):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                raw = lines[i].strip()
                # 跳过分隔行 |---|---|
                if re.match(r'^\|[\s\-:|]+\|$', raw):
                    i += 1
                    continue
                # 解析单元格
                cells = [c.strip() for c in raw.split('|')[1:-1]]
                table_lines.append(cells)
                i += 1
            if table_lines:
                paragraphs.append(('table', table_lines))
            continue

        # 普通段落
        if line.strip():
            paragraphs.append(('paragraph', line.strip()))
        i += 1

    return paragraphs


HEADING_MAP = {
    1: 'report_title',
    2: 'chapter_heading',
    3: 'sub_heading',
}


def generate_report(md_path, config_path, output_dir='.'):
    """主函数：读取配置 + Markdown，生成 Word"""
    # 读取格式配置
    with open(config_path, 'r', encoding='utf-8') as f:
        style_cfg = yaml.safe_load(f)

    # 读取 Markdown
    with open(md_path, 'r', encoding='utf-8-sig') as f:
        md_text = f.read()

    # 解析 Markdown
    elements = parse_markdown(md_text)

    # 创建文档
    doc = Document()

    # 页面设置
    page_cfg = style_cfg.get('page', {})
    for section in doc.sections:
        for key in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
            val = page_cfg.get(key)
            if val:
                setattr(section, key, to_size(val))

    types_cfg = style_cfg.get('types', {})
    image_cfg = style_cfg.get('image', {})

    for elem in elements:
        etype = elem[0]

        if etype == 'heading':
            level = elem[1]
            text = elem[2]
            type_name = HEADING_MAP.get(level, 'body')
            fmt = types_cfg.get(type_name, types_cfg.get('body', {}))
            add_styled_paragraph(doc, text, fmt)

        elif etype == 'paragraph':
            text = elem[1]
            fmt = types_cfg.get('body', {})
            add_styled_paragraph(doc, text, fmt)

        elif etype == 'caption':
            text = elem[1]
            fmt = types_cfg.get('caption', types_cfg.get('body', {}))
            p = add_styled_paragraph(doc, text, fmt)
            p.paragraph_format.keep_with_next = True

        elif etype == 'note':
            text = elem[1]
            fmt = types_cfg.get('note', types_cfg.get('body', {}))
            add_styled_paragraph(doc, text, fmt)

        elif etype == 'image':
            path = elem[1]
            # 相对路径从 Markdown 所在目录解析
            if not Path(path).is_absolute():
                md_dir = Path(md_path).parent
                path = str(md_dir / path)

            if Path(path).exists():
                p = doc.add_paragraph()
                apply_paragraph_format(p, image_cfg)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.keep_with_next = True
                run = p.add_run()
                width = image_cfg.get('width')
                if width:
                    run.add_picture(path, width=to_size(width))
                else:
                    run.add_picture(path)

        elif etype == 'table':
            rows = elem[1]
            add_table(doc, rows, style_cfg)

    # 保存
    title = 'ABS结构分析报告'
    for elem in elements:
        if elem[0] == 'heading' and elem[1] == 1:
            title = elem[2]
            break

    clean_title = re.sub(r'[「」""]', '', title).strip()
    clean_title = clean_title.rstrip('结构分析').strip()
    output_path = Path(output_dir) / f'「{clean_title}」结构分析.docx'
    doc.save(str(output_path))
    return str(output_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='ABS结构分析报告生成')
    parser.add_argument('--md', required=True, help='Markdown 文件路径')
    parser.add_argument('--config', default=str(Path(__file__).parent / 'format_config.yaml'), help='格式配置文件路径')
    parser.add_argument('--output-dir', default='.', help='输出目录')
    args = parser.parse_args()

    output_path = generate_report(args.md, args.config, args.output_dir)
    print(f'报告已生成：{output_path}')
