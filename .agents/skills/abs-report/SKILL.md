---
name: abs-report
description: "根据信用评级报告PDF生成主体穿透型（有证券层外部差补/担保）ABS/ABN结构分析Word报告（v3：Markdown全流程，7章精干版，3,500~5,000字，重外部增信与差补方主体、简写现金流测算、5维穿透总评表、三样式排版）。边界区分：无外部差补正常类小额分散资产池用 retail-abs-report；起算日已违约不良资产用 npl-report；仅非标层履约支持的类REITs用 class-reits-report。"
compatibility: "需要 Python 3.10+、python-docx、PyYAML、matplotlib、pymupdf。默认直读 PDF + crop_pdf.py 裁剪；纯扫描件兜底依赖 extract-report-pro（MinerU API）。"
---

# 主体穿透型 ABS/ABN 结构分析报告生成 Skill（v3）

## 功能概述

本技能已彻底告别旧版 JSON 驱动模式，升级为 **Markdown + v3 全套脚本** 精干 **7 章工作流（3,500~5,000 字）**，专用于**存在证券层外部差额补足/保证担保、最终穿透至差补方主体信用**的 ABS/ABN：
- **有外部增信的篇幅分工**：交易结构与现金流测算极简（贴图汇总 + 结论），**重笔放在第五章增信效力审计与第六章差补方主体信用**；
- **5 维穿透综合评估总表**：增信层级与条款刚性 → 差补方主体信用 → 底层资产自持成色 → 交易结构与混同隔离 → 流动性与续发风险；列名 `评估维度 | 核心数据 | 评价 | 综合判断`；
- **结构化分点 + Word 三样式 + 防断行红绿灯贴图**：`（1）（2）（3）` 独立分点；`**加粗**` 结论/领起句/定级、`<u>下划线</u>` 风险/红线、`*斜体*` 精简出处与口径说明（严禁冗余页码）。

## 工作流程

### 步骤 1: 两级 PDF 解析优先级
- **优先级 1（默认首选）**：常规文字型 PDF 直接用 `read_file` 读取全文文本（主材料：信用评级报告；超长募集说明书仅定向翻查封面、条款、差补函原文等缺失项），并用 `scripts/crop_pdf.py` 以 250dpi 高清裁剪原图/原表。
- **优先级 2（纯扫描件兜底）**：若 PDF 无文本层、乱码或跨页复杂表提取失败（单文件 ≤200 页），调用本机 MinerU 管线兜底：
  ```bash
  python <extract-report-pro路径>\scripts\pipeline.py --project-dir <项目目录> --pdf <PDF路径> --step2
  ```

### 步骤 2: 通读方法论与模板，完成核心提取
先读 `references/methodology.md` 与 `references/template.md`，重点核实第五章增信效力“四必查”（作用层级、触发刚性、到位时点、放弃抗辩与股权关联）与第六章差补方财务/偿债锚点。

### 步骤 3: 原图裁剪与表格贴图（均须 `read_file` 预览）
标配：表1（证券概要与分层）、图1（交易结构图）、表2（核心条款汇总）、表3（资产池特征/明细）、表4（增信效力层级与条款审计表，带红绿灯）、表5（主要参与机构）、表6（差补方核心财务与偿债指标）、表7（五维穿透综合评估总表，带红绿灯）。

工具命令：
```bash
python <本技能目录>\scripts\crop_pdf.py render --pdf <PDF> --page <页> --out <预览.png> --grid
python <本技能目录>\scripts\crop_pdf.py crop --pdf <PDF> --page <页> --rect x0,y0,x1,y1 --out <输出.png> --dpi 250 --trim
python <本技能目录>\scripts\table2img.py --table-file <表格.md> --out <输出.png>
```

### 步骤 4: 撰写 7 章 Markdown 并生成 Word、自检
```bash
python <本技能目录>\scripts\generate_docx.py --md <报告.md> --output-dir <输出目录>
python <本技能目录>\scripts\check_report.py --md <报告.md> --docx <输出.docx>
```

## 输出

`「专项计划名称」结构分析.docx`，同目录保留 `报告.md` 与 `images/` 文件夹。
