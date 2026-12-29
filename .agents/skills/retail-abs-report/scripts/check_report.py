#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
无外部差补分散资产池 ABS/ABN 结构分析报告自动化校验脚本（v3）。
校验内容：
1. 7 章标题完整性（## 一、 ~ ## 七、）
2. 第一章严禁 Markdown 文字表格；二至七章建议全部贴图
3. 严禁泄露内部场景代号 S1~S4（硬错误）
4. 无 LaTeX 公式残留
5. 无重复分点编号（如“（2）第二、”）
6. 目标总字数 3,500~5,000 中文字；二/五/六章正文 ≤650 字
7. 第四章（三）包含“危险线/警戒线”逻辑；第七章无旧列名“一句话判断”
8. Word .docx 中无原始 ** / <u> / </u> 标签残留，并检查 bold/underline/italic 三种样式均实际生效
9. 图片路径存在且 Word 内嵌图片数一致，每张图附近有标准图题/表题
10. 第七章包含合法定级（5+/5/5-/6+）且不突破 5+ 天花板，含夹层风险提示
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
    pipe_lines = sum(1 for l in lines if l.startswith('|') and l.endswith('|'))
    return pipe_lines >= 2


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

    # 1. 一级标题检查
    if not re.search(r'^#\s+.+', md_text, flags=re.M):
        errors.append('缺少一级标题（# 报告标题）')

    # 2. 七章完整性检查
    expected = ['一', '二', '三', '四', '五', '六', '七']
    chapters = split_chapters(md_text)
    missing = [c for c in expected if c not in chapters]
    if missing:
        errors.append(f'缺少章节：{", ".join(missing)}（v3 标准为七章结构）')
    if '八' in chapters:
        warnings.append('检测到第八章标题（v3 标准为七章结构）')

    # 3. 表格规范检查
    if '一' in chapters and has_md_table(chapters['一']):
        errors.append('第一章违规包含 Markdown 文字表格（AGENTS.md 硬性要求第一章禁用文字表格）')
    for ch in ['二', '三', '四', '五', '六', '七']:
        if ch in chapters and has_md_table(chapters[ch]):
            warnings.append(f'第{ch}章包含 Markdown 文字表格，请改用 table2img.py 渲染为贴图')

    # 4. 严禁泄露内部场景代号 S1~S4
    s_hits = re.findall(r'(?<![A-Za-z0-9])S[1-4](?![A-Za-z0-9])', md_text)
    if s_hits:
        uniq = sorted(set(s_hits))
        errors.append(f'正文或图题泄露未定义内部场景代号：{", ".join(uniq)}（请改为自然语言业务描述）')

    # 5. 重复分点编号检查
    dup_hits = re.findall(r'[（(][1-9][）)]\s*(?:第[一二三四五六七八九十]+|[一二三四五]、)', md_text)
    if dup_hits:
        warnings.append(f'检测到重复分点编号：{", ".join(dup_hits[:5])}（应统一为（1）（2）（3）直接接正文）')

    # 6. LaTeX 残留检查
    if re.search(r'\\frac|\\text|\\times|\\div|\$\$', md_text):
        warnings.append('检测到 LaTeX 公式语法残留，请改用纯文本/Unicode 算符')

    # 7. 第四章危险线与第七章列名检查
    ch4 = chapters.get('四', '')
    if ch4 and not re.search(r'(危险线|警戒线|危险)', ch4):
        warnings.append('第四章未检测到“危险线/警戒线”逻辑（v3 要求先定义危险线再代入本期评价）')
    if '一句话判断' in md_text:
        warnings.append('检测到旧列名“一句话判断”（v3 要求统一改为“综合判断”）')

    # 8. 字数与非重点章瘦身检查
    total_zh = count_zh(md_text)
    if total_zh < 2500:
        warnings.append(f'全篇中文字数偏少（约 {total_zh} 字，目标 3,500~5,000 字）')
    elif total_zh > 5500:
        warnings.append(f'全篇中文字数超出精干目标（约 {total_zh} 字，目标 3,500~5,000 字）')

    for ch, name in [('二', '交易结构'), ('五', '同类对比'), ('六', '参与方')]:
        if ch in chapters:
            ch_zh = count_zh(chapters[ch])
            if ch_zh > 650:
                warnings.append(f'第{ch}章（{name}）正文偏长（约 {ch_zh} 字，建议 ≤650 字）')

    # 9. 图片存在性与图题检查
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

    if len(img_refs) < 5:
        warnings.append(f'图片数量偏少（仅 {len(img_refs)} 张，v3 标配通常为 8~10 张）')

    # 10. 定级合法性与方法论关键词检查
    ch7 = chapters.get('七', '')
    if not re.search(r'(5\+|5-|5|6\+|6-)', ch7):
        errors.append('第七章未检测到内评定级符号（5+ / 5 / 5- / 6+）')
    for m in re.finditer(r'(?:定级|给予|评定为|落定级为?)\s*([1-4][+\-]?)\b', ch7):
        ctx = ch7[max(0, m.start() - 12):m.start()]
        if not any(neg in ctx for neg in ['不', '严禁', '绝不', '非', '主体']):
            errors.append(f'第七章疑似突破 5+ 天花板：{m.group(0)}（本技能严格封顶 5+）')

    if not re.search(r'(净息差|净利差|超额利差|利差)', md_text):
        warnings.append('全文未检测到“净息差/利差”关键词')
    if not re.search(r'(硬分层|硬厚度|分层厚度)', md_text):
        warnings.append('全文未检测到“硬分层/硬厚度”关键词')
    if re.search(r'优先\s*B\s*级|中间级', md_text):
        if not re.search(r'(优先\s*B\s*级|中间级).{0,60}(收窄|降档|容错|薄|弱|审慎)', ch7, flags=re.S):
            warnings.append('第七章未检测到对优先 B 级/中间级（夹层）厚度收窄后的风险/降档提示')

    # 11. Word 文档三样式与内嵌图片校验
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
            tbl_cnt = len(doc.tables)
            if tbl_cnt > 0:
                warnings.append(f'Word 文档含 {tbl_cnt} 个原生文字表格（建议全部改为 table2img.py 贴图）')
            bold_cnt = ul_cnt = it_cnt = 0
            raw_tag_hits = 0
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
                warnings.append('Word 正文未检测到斜体（*）数据出处/口径说明样式')
            style_stats = f' | 样式 runs：加粗{bold_cnt}/下划线{ul_cnt}/斜体{it_cnt}'

    print(f'=== 校验报告：{md_p.name} ===')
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
    parser = argparse.ArgumentParser(description='无外部差补分散资产池 ABS/ABN 报告自检脚本（v3）')
    parser.add_argument('--md', required=True, help='Markdown 报告路径')
    parser.add_argument('--docx', default=None, help='生成的 Word 文档路径')
    args = parser.parse_args()

    errors, _ = check_report(args.md, args.docx)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
