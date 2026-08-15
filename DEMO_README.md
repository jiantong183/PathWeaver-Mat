# PathWeaver-Mat 文献 Agent Demo v0.4

这是一个仅依赖 Python 标准库的最小可运行闭环。它用于验证：

```text
科学问题 → 检索 → 去重/筛选 → 证据与事实抽取 → 规范化
→ 跨文献融合 → 证据约束 Gap → 引用核验 → 调研报告
```

当前离线语料是经过人工核对的少量真实论文种子卡片，只用于流程验证，不构成系统综述或领域查新结论。在线 Sciverse 适配器与离线流程使用同一输出接口。v0.4 将材料领域相关的检索扩展、筛选词、实体别名、单位、事实规则和 Gap 模板下沉为可替换 profile；基础管线不再绑定单一材料主题。

## 1. 环境

- Python 3.10+
- 基础离线闭环无强制第三方依赖
- PDF 文本层回退需要 `pypdf`
- 高保真 PDF 解析可选用独立 MinerU 环境，当前实测版本为 3.4.4

## 2. 运行离线闭环

在项目根目录执行：

```powershell
python demo/run_demo.py run --mode offline --output demo/runs/offline-demo
```

提交版统一入口（运行前检查、测试、主 profile 与迁移 smoke test）为：

```powershell
powershell -ExecutionPolicy Bypass -File demo/scripts/run_submission.ps1 -Action all
```

`demo/config/demo.json` 集中记录固定随机种子、检索数量、在线请求超时、筛选阈值、证据门槛和每篇 PDF 最大证据条数。当前管线没有随机模型推理，但仍在入口固定并在 `run_manifest.json` 中记录随机种子，避免后续分支引入未记录的随机性。

默认问题为：

> LGPS 类硫化物固态电解质中的协同锂离子迁移路径及其 NEB/MLMD 模拟方法存在哪些证据冲突和研究空白？

### 2.1 切换材料领域 profile

默认配置为 `demo/config/profiles/solid_electrolyte_ion_migration.json`。高熵合金迁移性验证使用同一套 Python 管线：

```powershell
python demo/run_demo.py run --mode offline --profile config/profiles/high_entropy_alloy_mechanical_properties.json --output demo/runs/hea-profile-smoke
```

新增领域时复制一个 profile，并填写科学问题、语料路径、检索扩展、筛选词、证据词、材料别名、单位映射、保守事实规则和证据约束 Gap。无需修改 `pipeline.py`、`retrieval.py` 或 `pdf_parser.py`。领域 profile 负责“材料语义”，通用管线负责“检索—解析—证据—审计—报告”。

高熵合金 profile 当前只用于迁移 smoke test：4 篇真实论文种子全部纳入，形成 7 个证据对象、13 条人工整理事实和 1 条小语料缺失连接；它不是高熵合金系统综述或领域级 Research Gap。

输出文件：

- `search_results.jsonl`
- `screening.csv`
- `evidence.jsonl`
- `normalized_facts.jsonl`
- `gaps.json`
- `audit.jsonl`
- `report.md`
- `run_manifest.json`

## 3. 配置 Sciverse

1. 复制 `demo/.env.example` 为 `demo/.env`。
2. 将 `SCIVERSE_API_TOKEN` 的占位值替换为本地真实 Token。
3. 不要把 `.env` 提交到仓库，也不要在日志或聊天中粘贴 Token。

连通性检查：

```powershell
python demo/run_demo.py sciverse-smoke --env-file demo/.env
```

真实检索样例：

```powershell
python demo/run_demo.py run --mode sciverse --env-file demo/.env --output demo/runs/sciverse-smoke
```

推荐的混合闭环（离线种子保证证据门，Sciverse 扩展真实检索）：

```powershell
python demo/run_demo.py run --mode hybrid --env-file demo/.env --output demo/runs/hybrid-demo
```

后续开发可直接重放已保存的候选，不重复消耗在线额度：

```powershell
python demo/run_demo.py run --mode hybrid --replay-search-results demo/runs/hybrid-demo/search_results.jsonl --output demo/runs/hybrid-replay
```

Demo 默认只请求 10 个在线结果，以控制试用额度；可在 `demo/config/demo.json` 的 `sciverse_top_k` 中调整。

Sciverse 接口实现遵循官方示例：

- Base URL：`https://api.sciverse.space`
- Token 环境变量：`SCIVERSE_API_TOKEN`
- 鉴权：`Authorization: Bearer <token>`
- 检索：`POST /agentic-search`
- 原文：`GET /content?doc_id=...&offset=...&limit=...`

## 4. 测试

```powershell
python -m unittest discover -s demo/tests -v
```

基础离线运行只使用 Python 标准库；完整测试中的 PDF fixture 需要 `pypdf==6.10.0` 与 `reportlab==4.4.9`。MinerU 和查看器依赖分别独立管理，不属于基础离线闭环的强制依赖。

## 5. PDF 全文解析与缓存

下载两篇开放获取样例（PDF 与全文缓存默认不进入 Git）：

```powershell
pwsh -File demo/scripts/download_open_pdfs.ps1
```

生成页码、章节、chunk 和哈希缓存：

```powershell
python demo/run_demo.py parse-pdf --input demo/data/pdfs/pathflow-2022.pdf --doc-id pathflow-2022 --backend auto
python demo/run_demo.py parse-pdf --input demo/data/pdfs/idpp-2014.pdf --doc-id idpp-2014 --backend auto
```

`--backend auto` 会优先调用当前 MinerU CLI：

```text
mineru -p <input_path> -o <output_path> -b pipeline
```

如果未发现 MinerU，则回退到 pypdf 文本层解析，并在 `manifest.json` 中记录真实后端和回退原因。不得把 pypdf 结果描述为 MinerU 结果。每篇论文生成：

- `manifest.json`：PDF 哈希、后端、失败回退、页数和产物路径；
- `pages.jsonl`：逐页文本、章节、字符数和内容哈希；
- `chunks.jsonl`：页码级 chunk、章节、字数和内容哈希；
- `document.md`：仅供本地复核的全文文本缓存。

接入 PDF 证据后的混合闭环：

```powershell
python demo/run_demo.py run --mode hybrid --replay-search-results demo/runs/hybrid-demo/search_results.jsonl --parsed-root demo/data/parsed --output demo/runs/hybrid-pdf-demo
```

### 5.1 MinerU 独立环境

MinerU 安装在 `demo/.venv-mineru`，不修改基础 Demo 的 Python 环境。官方完整依赖安装方式为：

```powershell
python -m venv demo/.venv-mineru
demo/.venv-mineru/Scripts/python.exe -m pip install uv
demo/.venv-mineru/Scripts/uv.exe pip install --python demo/.venv-mineru/Scripts/python.exe --upgrade "mineru[all]"
```

本项目根目录包含中文字符。MinerU pipeline 依赖的原生 FastText 在 Windows 下不能从中文路径打开 `lid.176.ftz`。请使用包装脚本，它会临时映射一个纯 ASCII 盘符、以 Python 模块方式启动 MinerU，并在结束后解除映射：

```powershell
powershell -ExecutionPolicy Bypass -File demo/scripts/run_mineru_demo.ps1
```

包装脚本显式使用 `pipeline` 后端，避免 MinerU 3.4.4 默认的 `hybrid-engine` 带来额外资源和复现差异。默认输出为 `demo/data/parsed-mineru/pathflow-2022`。

接入 MinerU 缓存后的闭环：

```powershell
python demo/run_demo.py run --mode hybrid --replay-search-results demo/runs/hybrid-demo/search_results.jsonl --parsed-root demo/data/parsed-mineru --output demo/runs/hybrid-mineru-demo
```

当前两篇样例均已由 MinerU 3.4.4 pipeline 实际解析：PathFlow 为 11/11 页非空、56,190 字符、85 个页级 chunk，结构化列表包含 47 个公式、3 个 chart 和 1 个 table；IDPP 为 14/14 页非空、26,778 字符、35 个页级 chunk，结构化列表包含 5 个公式、4 个 image、2 个 chart 和 1 个 table。解析适配器会纳入图注、表注、脚注和列表，并排除页码与页脚；比较性图表证据会获得排序加分。IDPP FIG. 3 已进入最终证据链，摘录明确保留“IDPP path…continuous…equal spacing”。抽查两篇的首页、公式或全图页和参考文献末页，阅读顺序与版面框无明显错位。该结果是解析可行性记录，不等同于系统性抽取准确率评测。

样例 PDF 的来源与再分发说明见 `demo/data/pdfs/sources.json`。两篇均保留早期 pypdf 基线缓存和当前 MinerU 缓存；manifest 必须用于区分实际后端。

## 6. 当前边界

- 离线语料使用人工核对的结构化种子卡片，不冒充 MinerU 的真实解析结果。
- 基础管线可迁移到不同材料主题，但每个新领域仍需配置术语、本体映射、事实规则、Gap 证据集合并完成专家验证；“可配置”不等于“无需校准即可覆盖所有材料文献”。
- Sciverse 在线模式已适配 `chunk`、`chunk_id`、`offset` 和 `page_no`；同文多片段会合并。运行产物只保留短摘录、定位信息和原片段哈希。
- 当前在线事实抽取仅使用保守的确定性术语匹配，并标记“待人工复核”。
- PDF 全文节点已经支持 MinerU 优先、哈希匹配缓存复用和 pypdf 回退；PathFlow 与 IDPP 均已完成 MinerU 实测和代表页视觉抽检。
- MinerU 的结构元素计数是解析器输出统计，尚未与人工金标准逐项比对，不能表述为公式、表格或阅读顺序准确率。
- LLM/规则联合抽取、更多全文样本和解析质量指标仍是后续里程碑。
- Gap 是“当前证据集内的候选空白”，必须经扩展检索和领域专家复核后才能升级为领域 Research Gap。
- 当前版本不包含生成模型训练、NEB、机器学习势或 DFT 计算结果。

## 7. 启动可视化证据查看器

查看器读取 `hybrid-mineru-demo` 和 `data/parsed-mineru` 生成的静态快照，不会在页面运行时调用 Sciverse：

```powershell
pwsh -File demo/scripts/start_viewer.ps1
```

默认本地地址为 `http://localhost:3000`。界面支持：

- 文献标题、作者和 DOI 搜索；
- PDF 全文、Sciverse 与人工种子证据筛选；
- PDF 页码、章节、chunk_id 与哈希查看；
- 结构化事实回跳至 evidence_id；
- Research Gap 支撑证据联动与核验协议展开；
- 文献事实、规则抽取待复核项和待验证假设的视觉区分。

详细说明见 `demo/viewer/README.md`。

源码提交包同时提供 GitHub Pages 静态发布工作流。将 `submission/source_code` 作为公开仓库根目录推送后，在仓库 Pages 设置中选择 GitHub Actions，即可由 `main` 分支自动发布查看器；该过程只发布冻结静态快照，不调用 Sciverse。

## 8. 人工金标准与真实指标

固态电解质主案例已经生成第一版人工标注池：15 篇去重候选文献、19 条事实/事实候选和 22 个证据对象。运行：

```powershell
python demo/gold_standard/prepare_gold_set.py
python demo/gold_standard/evaluate_gold_set.py
```

标注协议、CSV/JSONL 和可编辑 Excel 工作簿见 `demo/gold_standard` 与项目根目录 `outputs/gold-standard-v01`。系统结果只作为预标注；仅 `label_status=adjudicated` 的记录参与指标。当前尚无人工仲裁结果，因此评测输出为 `insufficient_adjudicated_labels`，Precision、Recall、F1、nDCG 和证据定位准确率均保持空值，不作为实验结果。

## 9. 训练与提交边界

- 当前基本任务 Demo 没有模型训练步骤，不包含训练代码、权重或训练指标；不得将路线 B Proposal 描述成已训练模型。
- `submission/source_code` 由白名单脚本生成，排除 `.env`、虚拟环境、`node_modules`、PDF、解析缓存和构建产物。
- 提交包保留一份脱敏的冻结运行样例，供检查 17/14/22/19/1 的主案例结果；离线复现不依赖 Sciverse Token。
- PathWeaver-Mat 团队自研代码采用 MIT License（Copyright (c) 2026 PathWeaver-Mat Contributors）。该许可证不覆盖论文原文、证据摘录、Sciverse 数据、MinerU、第三方依赖或外部数据库内容；相关资源仍服从各自许可证和服务条款。
