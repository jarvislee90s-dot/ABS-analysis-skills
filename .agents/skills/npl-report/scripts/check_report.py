#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
NPL 不良资产支持证券结构分析报告自动化校验脚本（v3：7章精干版）。
校验内容：
1. 7 章标题完整性（## 一、 ~ ## 七、）
2. 第一章严禁 Markdown 文字表格；二至七章建议全部贴图
3. 无 LaTeX 公式残留、无重复分点编号（如“（2）第二、”）、无旧列名“一句话判断”
4. 目标总字数 3,500~5,000 中文字；非重点章（二、六）正文 ≤650 字
5. 第四章含“危险线/警戒线/容错”逻辑；第七章含合法定级（5+/5/5-/6+）且不突破 5+ 天花板、含催收尽调局限声明
6. 图片路径存在且 Word 内嵌图片数一致，每张图附近有图题/表题
7. Word 文档三样式（加粗/下划线/斜体）生效且无 **/<u>/</u> 残留标记
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import argparse
import re
from pathlib import Path
from docx import Document


def split_chapters(md_text):
    chapters = {}
    cur = None
    buf = []
    for line in md_text.splitlines():
        m = re.match(r'^##\s+([一二三四五六七八九十]+)、\s*(.+)', line)
        if m:
            if cur is not None:
                chapters[cur] = '\n'.join(buf)
            cur = m.group(1)
            buf = [line]
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        chapters[cur] = '\n'.join(buf)
    return chapters


def has_md_table(text):
    lines = [l.strip() for l in text.splitlines()]
    return sum(1 for l in lines if l.startswith('|') and l.endswith('|')) >= 2


def count_zh(text):
    cleaned = re.sub(r'^!\[.*?\]\(.*?\)\s*$', '', text, flags=re.M)
    return len(re.findall(r'[\u4e00-\u9fff]', cleaned))


def check_report(md_path, docx_path=None):
    errors = []
    warnings = []

    md_p = Path(md_path)
    if not md_p.exists():
        return [f'Markdown 文件不存在：{md_path}'], []
    md_text = md_p.read_text(encoding='utf-8-sig')
    lines = md_text.splitlines()

    if not re.search(r'^#\s+.+', md_text, flags=re.M):
        errors.append('缺少一级标题（# 报告标题）')

    expected = ['一', '二', '三', '四', '五', '六', '七']
    chapters = split_chapters(md_text)
    missing = [c for c in expected if c not in chapters]
    if missing:
        errors.append(f'缺少章节：{", ".join(missing)}（v3 标准为七章结构）')
    if '八' in chapters:
        warnings.append('检测到第八章标题（v3 标准已合并测算与增信，精简为七章）')

    if '一' in chapters and has_md_table(chapters['一']):
        errors.append('第一章违规包含 Markdown 文字表格（AGENTS.md 硬性要求第一章禁用文字表格）')
    for ch in ['二', '三', '四', '五', '六', '七']:
        if ch in chapters and has_md_table(chapters[ch]):
            warnings.append(f'第{ch}章包含 Markdown 文字表格，请改用 table2img.py 渲染为贴图')

    dup_hits = re.findall(r'[（(][1-9][）)]\s*(?:第[一二三四五六七八九十]+|[一二三四五]、)', md_text)
    if dup_hits:
        warnings.append(f'检测到重复分点编号：{", ".join(dup_hits[:5])}（应统一为（1）（2）（3）直接接正文）')

    if re.search(r'\\frac|\\text|\\times|\\div|\$\$', md_text):
        warnings.append('检测到 LaTeX 公式语法残留，请改用纯文本/Unicode 算符')

    ch4 = chapters.get('四', '')
    if ch4 and not re.search(r'(危险线|警戒线|容错幅度|容忍度)', ch4):
        warnings.append('第四章未检测到“危险线/警戒线/容错幅度”关键词')
    if '一句话判断' in md_text:
        warnings.append('检测到旧列名“一句话判断”（请统一改为“综合判断”）')

    total_zh = count_zh(md_text)
    if total_zh < 2500:
        warnings.append(f'全篇中文字数偏少（约 {total_zh} 字，目标 3,500~5,000 字）')
    elif total_zh > 5500:
        warnings.append(f'全篇中文字数超出精干目标（约 {total_zh} 字，目标 3,500~5,000 字）')

    for ch, name in [('二', '交易结构'), ('六', '参与方与催收')]:
        if ch in chapters:
            ch_zh = count_zh(chapters[ch])
            if ch_zh > 650:
                warnings.append(f'第{ch}章（{name}）正文偏长（约 {ch_zh} 字，建议 ≤650 字）')

    img_refs = []
    for i, line in enumerate(lines):
        m = re.match(r'^!\[(.*?)\]\((.+?)\)', line.strip())
        if m:
            raw_path = m.group(2).strip()
            p = Path(raw_path) if Path(raw_path).is_absolute() else md_p.parent / raw_path
            img_refs.append((i, raw_path, p.exists()))
            if not p.exists():
                errors.append(f'第 {i+1} 行引用图片不存在：{raw_path}')
            adj = []
            for j in (i - 1, i - 2, i + 1, i + 2):
                if 0 <= j < len(lines) and lines[j].strip():
                    adj.append(lines[j].strip())
            if not any(re.match(r'^(?:\*\*)?(图|表)\s*[0-9一二三四五六七八九十]+', a) for a in adj):
                warnings.append(f'图片 {raw_path} 附近未检测到标准图题/表题（图X / 表X）')

    if len(img_refs) < 4:
        warnings.append(f'图片数量偏少（仅 {len(img_refs)} 张，标配通常为 7~9 张）')

    ch7 = chapters.get('七', '')
    if not re.search(r'(5\+|5-|5|6\+|6-)', ch7):
        errors.append('第七章未检测到内评定级符号（5+ / 5 / 5- / 6+）')
    for m in re.finditer(r'(?:定级|给予|评定为|落定级为?)\s*([1-4][+\-]?)\b', ch7):
        ctx = ch7[max(0, m.start() - 12):m.start()]
        if not any(neg in ctx for neg in ['不', '严禁', '绝不', '非', '主体']):
            errors.append(f'第七章疑似突破 5+ 天花板：{m.group(0)}（NPL 无外部差补严格封顶 5+）')
    if ch7 and '催收' not in ch7:
        warnings.append('第七章未检测到催收能力局限声明')

    style_stats = ''
    if docx_path:
        dp = Path(docx_path)
        if not dp.exists():
            errors.append(f'Word 文件不存在：{docx_path}')
        else:
            doc = Document(str(dp))
            inline_cnt = len(doc.inline_shapes)
            existing_imgs = sum(1 for _, _, ok in img_refs if ok)
            if inline_cnt != existing_imgs:
                warnings.append(f'Word 内嵌图片数（{inline_cnt}）与 Markdown 有效图片数（{existing_imgs}）不一致')
            if len(doc.tables) > 0:
                warnings.append(f'Word 文档含 {len(doc.tables)} 个原生文字表格（建议全部改为 table2img.py 贴图）')
            bold_cnt = ul_cnt = it_cnt = raw_tag_hits = 0
            for p in doc.paragraphs:
                if re.search(r'\*\*|<u>|</u>', p.text):
                    raw_tag_hits += 1
                for r in p.runs:
                    if r.text.strip():
                        if r.bold:
                            bold_cnt += 1
                        if r.underline:
                            ul_cnt += 1
                        if r.italic:
                            it_cnt += 1
            if raw_tag_hits > 0:
                errors.append(f'Word 正文存在 {raw_tag_hits} 个段落残留未解析的 **/<u>/</u> 标记')
            if ul_cnt == 0:
                warnings.append('Word 正文未检测到下划线（<u>）风险警示样式')
            if it_cnt == 0:
                warnings.append('Word 正文未检测到斜体（*）精简出处/口径说明样式')
            style_stats = f' | 样式 runs：加粗{bold_cnt}/下划线{ul_cnt}/斜体{it_cnt}'

    print(f'=== NPL 校验报告：{md_p.name} ===')
    print(f'章节数：{len(chapters)}/7 | 有效图片：{sum(1 for _,_,ok in img_refs if ok)}/{len(img_refs)} | 中文字数：约 {total_zh}{style_stats}')
    if errors:
        print(f'\n[错误 {len(errors)}]')
        for e in errors:
            print(f'  ✗ {e}')
    if warnings:
        print(f'\n[告警 {len(warnings)}]')
        for w in warnings:
            print(f'  ! {w}')
    if not errors and not warnings:
        print('\n✓ 全部校验通过，无错误无告警。')
    elif not errors:
        print('\n✓ 无硬性错误（存在告警项供参考优化）。')

    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description='NPL 结构分析报告自检脚本（v3）')
    parser.add_argument('--md', required=True, help='Markdown 报告路径')
    parser.add_argument('--docx', default=None, help='生成的 Word 文档路径')
    args = parser.parse_args()

    errors, _ = check_report(args.md, args.docx)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
