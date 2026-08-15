# PathWeaver-Mat：材料科学文献驱动的科学发现智能体

[简体中文](README.md) | [English](README_EN.md)

> 将材料科学问题转化为可定位、可核验、可审计的文献证据链，并在证据约束下生成候选 Research Gap。

**[在线体验证据查看器](https://jiantong183.github.io/PathWeaver-Mat/)** · [快速开始](#快速开始) · [详细 Demo 指南](DEMO_README.md) · [MIT License](LICENSE)

PathWeaver-Mat 不是一次性生成答案的通用问答机器人。它把材料文献调研拆解为可追踪的 Agent 工作流：定义科学问题、检索与筛选文献、解析 PDF、抽取证据与事实、规范化材料术语和数值、融合跨文献信息、生成候选研究空白，最后回到原文定位进行引用核验。每个阶段都会保存结构化中间对象和审计记录。

当前开源版本实现赛题基本任务的可运行闭环，并提供硫化物固态电解质主案例、高熵合金领域迁移冒烟测试、人工金标准框架和静态证据查看器。模拟验证闭环（路线 B）属于后续实验路线，不作为当前已完成结果。

## 为什么需要 PathWeaver-Mat

材料文献调研的困难通常不只是“找到论文”，还包括：

- 同一材料、结构或计算方法存在不同命名方式，难以直接对齐；
- 结论散落在正文、图注、表格和补充信息中，缺少稳定定位；
- 不同论文的温度、单位、结构和计算条件不可直接比较；
- 自动生成的总结容易失去出处，候选 Research Gap 也可能缺乏证据支撑；
- 检索、排除、抽取和判断过程难以复查或复现。

PathWeaver-Mat 用“证据对象—事实对象—候选 Gap—核验协议”连接这些环节，并以不可绕过的证据门约束输出。

## Agent 系统如何工作

![PathWeaver-Mat 文献智能体四阶段工作流](docs/assets/literature-agent-workflow.png)

| 阶段 | Agent 任务 | 可保存输出 |
|---|---|---|
| 定义与检索 | 明确问题边界、生成检索式、多源检索、去重和筛选 | 候选文献、筛选记录 |
| 解析与结构化 | 解析 PDF，保留页码、章节、chunk 和哈希，抽取材料、条件与数值 | 证据对象、规范化事实对象 |
| 融合与 Gap | 对齐跨文献实体和实验条件，识别共识、冲突与缺失连接 | 候选 Gap、支撑证据链、证据不足状态 |
| 核验与报告 | 回跳原文反查，检查数值、单位与表述，冻结人工复核状态 | 文献报告、引用清单、审计记录、运行清单 |

基础管线采用确定性的排序、规则匹配、规范化和证据门逻辑，不调用生成模型。材料领域语义由可替换 profile 提供，因此可以在不修改主流程代码的情况下更换科学问题、术语映射、检索扩展、事实规则和 Gap 模板。

## 核心能力

| 能力 | 当前实现 |
|---|---|
| 文献检索 | 支持离线种子语料、可选 Sciverse 在线检索，以及可重放的混合模式 |
| 去重与筛选 | 记录 DOI/标题去重、纳入或排除状态及原因 |
| PDF 全文解析 | MinerU 优先、pypdf 文本层回退；记录实际后端、页码、章节、chunk 和内容哈希 |
| 证据与事实抽取 | 保存短证据、原文定位、来源类型和结构化事实，并支持事实回跳证据 |
| 跨文献融合 | 规范化材料名称、单位和字段，区分共识、冲突与缺失连接 |
| Research Gap | 只生成当前证据集内的候选 Gap；证据不足时保留待复核状态 |
| 领域迁移 | 已用同一管线完成固态电解质主案例和高熵合金 profile 冒烟测试 |
| 审计与复现 | 固定参数、随机种子、运行清单、审计日志和 SHA-256 完整性检查 |
| 交互查看 | 静态网页支持文献搜索、来源筛选、证据定位、事实回跳和 Gap 证据联动 |

## 在线 Demo

打开 **[PathWeaver-Mat 证据查看器](https://jiantong183.github.io/PathWeaver-Mat/)** 即可浏览冻结的参考运行结果，无需安装 Python、Node.js 或配置 Token。

在线页面发布的是静态快照，运行时不会调用 Sciverse，也不会读取本地 `.env`。查看器支持：

- 按文献标题、作者和 DOI 搜索；
- 筛选 PDF、Sciverse 和人工种子证据；
- 查看 PDF 页码、章节、chunk ID 与内容哈希；
- 从结构化事实回跳到对应 `evidence_id`；
- 展开候选 Research Gap 的支撑证据和核验协议；
- 区分文献事实、待人工复核的规则抽取项和待验证假设。

## 示例科学问题与冻结运行

主案例关注以下问题：

> LGPS 类硫化物固态电解质中的协同锂离子迁移路径及其 NEB/MLMD 模拟方法存在哪些证据冲突和研究空白？

![PathWeaver-Mat 冻结主运行对象数量、已完成验证和事实边界](docs/assets/frozen-run-status.png)

冻结的混合检索/MinerU 参考运行包含 17 条检索候选、14 篇纳入文献、22 个证据对象、19 条事实或事实候选，以及 1 个受证据约束的候选 Gap。这些数字是可检查的**对象数量**，不是准确率或性能指标。

人工金标准框架已经建立，但当前人工仲裁完成数为 0，因此 Precision、Recall、F1、nDCG 和证据定位准确率保持为空，不作为实验结果。详细边界见 [TEST_REPORT.md](TEST_REPORT.md) 和 [REPRODUCIBILITY.md](REPRODUCIBILITY.md)。

## 快速开始

### 1. 运行最小离线闭环

要求 Python 3.10 或更高版本。基础离线工作流只使用 Python 标准库。

```powershell
git clone https://github.com/jiantong183/PathWeaver-Mat.git
cd PathWeaver-Mat
python run_demo.py run --mode offline --output runs/local-offline
```

运行完成后，`runs/local-offline` 中会生成：

```text
search_results.jsonl      检索候选
screening.csv             纳入、排除与原因
evidence.jsonl            可定位的证据对象
normalized_facts.jsonl    规范化事实对象
gaps.json                 候选 Gap 与支撑证据
audit.jsonl               阶段审计日志
report.md                 文献调研报告
run_manifest.json         参数、来源与哈希清单
```

### 2. 运行提交版验证

```powershell
python scripts\preflight_submission.py --root .
python -m pip install -r requirements-test.txt
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action test
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action offline
```

对于不含 `.git` 目录的正式导出源码包，可以运行 `run_submission.ps1 -Action preflight` 执行严格包检查。`-Action all` 还会运行高熵合金迁移测试、金标准评测和查看器构建/测试。查看器测试需要 Node.js 22.13 或更高版本；仅当 `node_modules` 不存在时才需要联网安装依赖。

### 3. 切换材料领域 profile

```powershell
python run_demo.py run `
  --mode offline `
  --profile config/profiles/high_entropy_alloy_mechanical_properties.json `
  --output runs/hea-profile-smoke
```

新增领域时，可复制 `config/profiles` 中的 profile 并配置科学问题、语料、检索扩展、筛选词、材料别名、单位映射、事实规则和 Gap 模板；无需修改 `pipeline.py`、`retrieval.py` 或 `pdf_parser.py`。

## 可选的在线检索与 PDF 解析

Sciverse 在线模式不是运行离线 Demo 的必要条件。需要在线检索时，将 `.env.example` 复制为本地 `.env`，填入授权的 `SCIVERSE_API_TOKEN`，并确保 `.env` 不进入 Git：

```powershell
python run_demo.py sciverse-smoke --env-file .env
python run_demo.py run --mode hybrid --env-file .env --output runs/hybrid-local
```

PDF 原文和 MinerU 缓存因版权、体积与复现边界未包含在仓库中。获得合法 PDF 后，可使用 `parse-pdf` 命令生成页级文本、chunk、定位信息和哈希缓存。完整说明见 [DEMO_README.md](DEMO_README.md)。

## 仓库结构

```text
PathWeaver-Mat/
├─ pathweaver_demo/       通用检索、解析、证据、融合与报告管线
├─ config/profiles/       可替换的材料领域 profile
├─ data/                  经核对的最小离线种子语料和来源说明
├─ runs/hybrid-mineru-demo/
│                         脱敏的冻结参考运行
├─ gold_standard/         人工标注池、协议与评测脚本
├─ viewer/                证据查看器源码和静态发布配置
├─ scripts/               预检、运行、解析与数据构建脚本
├─ tests/                 Python 回归测试
└─ docs/assets/           README 图示
```

## 验证状态

提交包于 2026-08-15 完成以下检查：

| 检查 | 结果 |
|---|---|
| 严格预检与凭据扫描 | 通过 |
| Python 回归测试 | 9/9 通过 |
| 固态电解质离线闭环 | 7 条候选、7 篇纳入、7 个证据对象、14 条事实、1 个候选 Gap |
| 高熵合金迁移冒烟测试 | 4 条候选、4 篇纳入、7 个证据对象、13 条事实、1 个限定范围的缺失连接 |
| 金标准状态保护 | 正确返回 `insufficient_adjudicated_labels`，所有指标保持为空 |
| 查看器测试 | 2/2 通过 |
| GitHub Pages 静态导出 | 通过 |

完整环境、依赖和复现层级分别见 [DEPENDENCIES.md](DEPENDENCIES.md)、[REPRODUCIBILITY.md](REPRODUCIBILITY.md) 和 [TEST_REPORT.md](TEST_REPORT.md)。

## 路线图与事实边界

![PathWeaver-Mat 文献证据闭环与模拟验证路线图](docs/assets/dual-loop-roadmap.png)

上图左侧“文献证据闭环”是当前已实现的基本任务；右侧“模拟验证闭环（路线 B）”是后续实验方案，尚未形成团队实验结果。当前版本还需遵守以下边界：

- 离线种子语料只用于验证工作流，不构成系统综述或领域查新结论；
- 当前在线事实抽取以保守的确定性规则为主，并明确标记待人工复核项；
- MinerU 结构元素统计是解析器输出，尚未逐项对照人工金标准；
- 候选 Gap 只描述当前证据集内的缺失连接，必须经扩展检索和领域专家复核；
- 本仓库不包含模型训练、模型权重、NEB、机器学习势或 DFT 计算结果；
- PDF 原文、访问凭据、解析缓存、虚拟环境、`node_modules` 和构建产物均未纳入仓库。

## 文档索引

| 文档 | 内容 |
|---|---|
| [DEMO_README.md](DEMO_README.md) | 完整运行、Sciverse、PDF/MinerU 与查看器说明 |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | 固定参数、复现层级与冻结运行说明 |
| [TEST_REPORT.md](TEST_REPORT.md) | 提交前实际验证结果 |
| [DEPENDENCIES.md](DEPENDENCIES.md) | 各层依赖与实测环境 |
| [DATA_AND_LICENSES.md](DATA_AND_LICENSES.md) | 代码、数据和第三方资源的许可边界 |
| [SOURCE_MANIFEST.csv](SOURCE_MANIFEST.csv) | 源文件清单和 SHA-256 审计信息 |

## 许可证

PathWeaver-Mat 团队自研代码采用 [MIT License](LICENSE) 发布。该许可证不覆盖论文原文、证据摘录、Sciverse 数据、MinerU、第三方依赖或外部数据库内容；这些资源仍服从各自的许可证和服务条款。
