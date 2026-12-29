---
name: npl-report
description: "根据NPL不良资产支持证券信用评级报告PDF生成结构分析Word报告（v3：7章精干版，3,500~5,000字，合并回收测算与增信、双观测指标、5维因果总评、三样式排版、对比表本期红绿标注）。凡底层资产为不良贷款（个人消费贷不良、住房抵押不良、小微或经营贷不良、信用卡不良等）的证券化项目必须使用本技能。边界区分：有证券层差补/担保兜底用 abs-report；正常类无差补小额分散用 retail-abs-report；非标层支持类REITs用 class-reits-report。"
compatibility: "需要 Python 3.10+、python-docx、PyYAML、matplotlib、pymupdf。默认直读 PDF + crop_pdf.py 裁剪；纯扫描件兜底依赖 extract-report-pro（MinerU API）。"
---

# NPL 结构分析报告生成 Skill（v3）

## 功能概述

针对**起算日已全部违约、无外部差额支付承诺人**的 NPL，生成精干 **7 章结构分析 Word 报告（3,500~5,000 字）**：
- **无外部增信合并范式**：原“回收测算”与“内部增信”合并为第四章，采用「极简双观测指标（先定危险线再评本期）」。
- **老生常谈靠贴图瘦身**：交易结构、参与方压缩为「贴图汇总表 + 极简重点短评」。
- **5 维因果递进总评表**：不良资产成色与担保 → 历史回收与趋势表现 → 交易结构与储备机制 → 优先级容错安全垫 → 发起行催收与处置能力；列名统一为 `评估维度 | 核心数据 | 评价 | 综合判断`。
- **结构化分点 + Word 三样式 + 零误判贴图**：`（1）（2）（3）` 独立分点；`**加粗**` 结论/领起句/定级、`<u>下划线</u>` 风险/红线、`*斜体*` 精简出处与局限（严禁冗余页码）；对比表表5仅本期列用 `[+]`/`[-]` 显式标绿红。

## 工作流程

### 步骤 1: 两级 PDF 解析优先级（多份评级报告全部读取做双源交叉）
- **优先级 1（默认首选）**：常规文字型 PDF 直接用 `read_file` 读取全文文本（主口径默认中债资信，双源数字并列标注、禁止平均混用），并用 `scripts/crop_pdf.py` 以 250dpi 高清裁剪原图/原表；静态池回收曲线与历史回收表现图必须用 `read_file`（`ContentLayers: ["page_image"]`）目视读取。
- **优先级 2（纯扫描件兜底）**：若 PDF 无文本层、乱码或跨页复杂表提取失败（单文件 ≤200 页），调用本机 MinerU 管线兜底：
  ```bash
  python <extract-report-pro路径>\scripts\pipeline.py --project-dir <项目目录> --pdf <PDF路径> --step2
  ```

### 步骤 2: 通读方法论与模板，完成双源提取与双指标计算
先读 `references/methodology.md` 与 `references/template.md`，严格按 7 章提取并计算容错幅度与实际/历史回收倍率。若业务条线有最新实际回收数据，主动向用户索取。

### 步骤 3: 原图裁剪与表格贴图（均须 `read_file` 预览）
标配：表1（证券概要）、图1（交易结构阵列图，兜底用参与方贴图）、表2（交易条款汇总）、表3（资产池概况）、图2（回收金额/回收率分布）、图3（历史累计回收率表现，如有）、表4（极简4行容错与安全垫指标）、表5（同类对比大表，仅本期列 `[+]`/`[-]` 标绿红）、表6（主要参与机构）、表7（五维综合评估总表）。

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
