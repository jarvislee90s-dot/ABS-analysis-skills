---
name: retail-abs-report
description: "根据信用评级报告 PDF（及可选的募集说明书）生成无外部差补、正常类小额分散资产池 ABS/ABN 结构分析 Word 报告（v3：7章精干版，3,500~5,000字，5维因果总评+极简双指标+三样式排版+对比表本期红绿标注）。覆盖个人消费贷、电商消费分期（白条/花呗）、汽车贷款、个人住房抵押贷款（RMBS）、小微经营贷、分散型融资租赁等正常类小额分散资产。边界区分：有证券层差补/担保兜底用 abs-report；起算日已全部违约用 npl-report；非标层履约支持类REITs用 class-reits-report。"
compatibility: "需要 Python 3.10+、python-docx、PyYAML、matplotlib、pymupdf。PDF 解析直接用 read_file（文本+高清页面图）配合技能自带 scripts/crop_pdf.py 裁剪原图原表。"
---

# 无外部差补分散资产池 ABS/ABN 结构分析报告生成 Skill（v3）

## 功能概述

生成投研级精干 **7 章结构分析 Word 报告（3,500~5,000 字）**：
- **5 维因果递进总评表（与正文严密一一对应）**：基础资产与场景 → 历史逾期走势 → 交易结构与循环摩擦 → 安全垫保护（硬分层与利差） → 核心平台与履职意愿；列名统一为 `评估维度 | 核心数据 | 评价 | 综合判断`。
- **零黑箱极简双观测指标**：第四章（三）废弃黑箱滚动估算，仅保留「硬分层安全倍数」与「净息差覆盖余量」，**先定危险线再代入本期评价**。
- **结构化分点 + Word 三样式分工**：并列要点一律用 `（1）（2）（3）` 独立分点；`**加粗**` = 核心结论/领起句/定级，`<u>下划线</u>` = 风险警示/漏洞/红线，`*斜体*` = 精简关键出处（仅目视读图纠偏、特殊条款来源与口径局限；常规要素严禁凑页码引用）。
- **零误判贴图**：`table2img.py` 表头与首列永不着色；对比大表仅在“本期”列用 `[+]`/`[-]` 显式标绿/红；评价列按表头精准自动红绿灯。

## 工作流程

### 步骤 0: 准入闸门
有证券层差补/担保 → `abs-report`；起算日已违约 → `npl-report`；类 REITs → `class-reits-report`；无外部差补、正常类小额分散 → 本技能。

### 步骤 1: 资料读取与强制目视读图（两级 PDF 解析优先级）
- **优先级 1（默认首选）**：常规文字型 PDF 直接使用 `read_file` 读取全文文本（主材料：信用评级报告；辅材料如《募集说明书》**严禁全本通读**，仅定向翻查封面、主承销商、预期到期日、次级收益、风险自留等缺失项），并用 `scripts/crop_pdf.py` 以 250dpi 高清裁剪原图原表。
- **优先级 2（纯扫描件兜底）**：若 PDF 无文本层、乱码或跨页复杂表提取失败（单文件 ≤200 页），自动调用本机 MinerU 管线兜底：
  `python <extract-report-pro路径>\scripts\pipeline.py --project-dir <项目目录> --pdf <PDF路径> --step2`
1. 先通读 `references/methodology.md` 与 `references/template.md`。
2. **强制目视读图**：静态池历史逾期曲线图与现金流回收分布图必须用 `read_file`（`ContentLayers: ["page_image"]`）目视读取。

### 步骤 2: 评估与标配 10 张图表（均须 `read_file` 预览）
严禁在正文/表格出现 `S1~S4` 内部代号！标配图表：
1. 表1 证券概要与分层安排（`crop_pdf.py` 或 `table2img.py`）
2. 图1 交易结构图（`crop_pdf.py`，250dpi）
3. 表2 核心交易条款与风控机制汇总表（`table2img.py`）
4. 表3 模拟资产池核心特征汇总表（`table2img.py`）
5. 图2 静态池历史逾期表现曲线图（`crop_pdf.py`，250dpi 含图例）
6. 图3 静态池现金流回收分布图（`crop_pdf.py`，250dpi）
7. 表4 核心安全垫观测指标表（`table2img.py`，极简 4 行）
8. 表5 同系列与跨场景核心指标对比大表（`table2img.py`，**仅本期列用 `[+]`/`[-]` 显式标绿红**）
9. 表6 主要参与机构及核心资质一览表（`table2img.py`）
10. 表7 五维综合评估总表（`table2img.py`，固定 5 维 + `综合判断` 列）

工具命令：
```bash
# PDF 预览定位（带 0~1 网格）与高清裁剪
python <本技能目录>\scripts\crop_pdf.py render --pdf <PDF> --page <页> --out <预览.png> --grid
python <本技能目录>\scripts\crop_pdf.py crop --pdf <PDF> --page <页> --rect x0,y0,x1,y1 --out <输出.png> --dpi 250 --trim

# Markdown 表格转高清贴图（v3：Token 防断行 + 表头/首列零误伤 + [+]/[-] 显式对比着色）
python <本技能目录>\scripts\table2img.py --table-file <表格.md> --out <输出.png>

# Markdown 转 Word（v3：支持 **加粗** / <u>下划线</u> / *斜体* 三样式）
python <本技能目录>\scripts\generate_docx.py --md <报告.md> --output-dir <输出目录>

# 自动化校验（v3：检查 7章 / S1~S4 / 重复编号 / 危险线 / 综合判断列 / 三样式渲染 / 图片与字数）
python <本技能目录>\scripts\check_report.py --md <报告.md> --docx <输出.docx>
```

## 输出

`「产品名称」结构分析.docx`，同目录保留 `报告.md` 与 `images/` 文件夹。
