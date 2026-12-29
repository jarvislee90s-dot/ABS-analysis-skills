#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
PDF 页面预览（可选归一化网格标尺）与高精度裁剪工具（基于 PyMuPDF）。
用法：
  python crop_pdf.py render --pdf xxx.pdf --page 13 --out preview.png [--dpi 150] [--grid]
  python crop_pdf.py crop   --pdf xxx.pdf --page 13 --rect 0.10,0.34,0.88,0.82 --out out.png [--dpi 250] [--trim]
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import argparse
from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw, ImageChops


def render_page(pdf_path, page_num, out_path, dpi=150, grid=False):
    doc = pymupdf.open(pdf_path)
    if page_num < 1 or page_num > len(doc):
        raise ValueError(f'页码越界：{page_num}（共 {len(doc)} 页）')
    page = doc[page_num - 1]
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)

    if grid:
        draw = ImageDraw.Draw(img)
        w, h = img.size
        for step in range(1, 10):
            f = step / 10.0
            x = int(w * f)
            y = int(h * f)
            draw.line([(x, 0), (x, h)], fill=(220, 60, 60), width=1)
            draw.line([(0, y), (w, y)], fill=(220, 60, 60), width=1)
            draw.text((x + 3, 4), f'{f:.1f}', fill=(200, 0, 0))
            draw.text((4, y + 2), f'{f:.1f}', fill=(200, 0, 0))

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    doc.close()
    print(f'预览图已生成：{out_path}（{img.width}×{img.height}px）')


def trim_whitespace(img, pad=10, threshold=245):
    bg = Image.new(img.mode, img.size, (255, 255, 255))
    diff = ImageChops.difference(img, bg)
    gray = diff.convert('L')
    mask = gray.point(lambda p: 255 if p > (255 - threshold) else 0)
    bbox = mask.getbbox()
    if not bbox:
        return img
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(img.width, bbox[2] + pad)
    y1 = min(img.height, bbox[3] + pad)
    return img.crop((x0, y0, x1, y1))


def crop_page(pdf_path, page_num, rect_str, out_path, dpi=250, trim=False):
    parts = [float(x.strip()) for x in rect_str.split(',')]
    if len(parts) != 4:
        raise ValueError('--rect 需提供 4 个归一化坐标：x0,y0,x1,y1')
    x0, y0, x1, y1 = parts
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise ValueError(f'归一化坐标非法：{parts}，须满足 0 <= x0 < x1 <= 1 且 0 <= y0 < y1 <= 1')

    doc = pymupdf.open(pdf_path)
    if page_num < 1 or page_num > len(doc):
        raise ValueError(f'页码越界：{page_num}（共 {len(doc)} 页）')
    page = doc[page_num - 1]
    pr = page.rect
    clip = pymupdf.Rect(pr.x0 + pr.width * x0, pr.y0 + pr.height * y0,
                        pr.x0 + pr.width * x1, pr.y0 + pr.height * y1)
    pix = page.get_pixmap(dpi=dpi, clip=clip, alpha=False)
    img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)

    if trim:
        img = trim_whitespace(img, pad=12)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    doc.close()
    print(f'裁剪图已生成：{out_path}（{img.width}×{img.height}px，dpi={dpi}）')


def main():
    parser = argparse.ArgumentParser(description='PDF 页面预览与归一化高精度裁剪工具')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_ren = sub.add_parser('render', help='渲染指定 PDF 页为 PNG（可选网格标尺）')
    p_ren.add_argument('--pdf', required=True)
    p_ren.add_argument('--page', type=int, required=True)
    p_ren.add_argument('--out', required=True)
    p_ren.add_argument('--dpi', type=int, default=150)
    p_ren.add_argument('--grid', action='store_true')

    p_crp = sub.add_parser('crop', help='按归一化坐标裁剪 PDF 页面')
    p_crp.add_argument('--pdf', required=True)
    p_crp.add_argument('--page', type=int, required=True)
    p_crp.add_argument('--rect', required=True, help='归一化坐标 x0,y0,x1,y1')
    p_crp.add_argument('--out', required=True)
    p_crp.add_argument('--dpi', type=int, default=250)
    p_crp.add_argument('--trim', action='store_true')

    args = parser.parse_args()
    if args.cmd == 'render':
        render_page(args.pdf, args.page, args.out, dpi=args.dpi, grid=args.grid)
    else:
        crop_page(args.pdf, args.page, args.rect, args.out, dpi=args.dpi, trim=args.trim)


if __name__ == '__main__':
    main()
