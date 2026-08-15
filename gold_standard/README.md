# PathWeaver-Mat 人工金标准 v0.1

本目录用于构建固态电解质主案例的人工金标准。系统筛选、规则抽取和证据定位结果只作为预标注；只有 `label_status=adjudicated` 的记录才进入正式指标。

## 1. 标注范围

| 数据表 | 标注对象 | 当前预标注池 | 主要指标 |
|---|---|---:|---|
| `retrieval_annotations.csv` | 去重后的候选文献 | 15 篇 | Precision、Recall、F1、Recall@K、nDCG@K |
| `fact_annotations.csv` | 系统输出的事实/事实候选 | 19 条 | 候选事实 Precision、字段准确率、证据蕴含率 |
| `missing_fact_annotations.csv` | 人工发现但系统漏抽的事实 | 空表，人工补录 | 抽取 Recall、F1 |
| `evidence_annotations.csv` | 可回查证据对象 | 22 条 | 定位准确率、摘录支持率、页码准确率 |

指标的样本数必须随结果一起报告。人工标注尚未完成时，评测脚本只报告覆盖率和 `insufficient_adjudicated_labels`，不得将预标注当作金标准。

## 2. 双人标注与仲裁

1. 标注员 A、B 独立填写各自标签和理由，不读取对方结果。
2. 对不一致项由领域专家填写 `adjudicated_*` 字段，并将 `label_status` 改为 `adjudicated`。
3. `uncertain` 不强制二分类；仲裁前不计分。
4. 证据必须回到原始页面、PDF 页码或 Sciverse 定位符核对，不能只看系统报告。
5. 每轮冻结运行目录、profile 哈希、语料哈希和本版本标注文件。

## 3. 标签定义

### 检索相关性

- `relevant`：直接回答科学问题的材料体系、迁移机制或模拟方法，能够进入证据综合。
- `partially_relevant`：提供方法或材料背景，但不能直接支撑核心问题；计分时默认按相关处理，同时单独报告数量。
- `not_relevant`：仅词面命中，不能支撑问题。
- `uncertain`：摘要/片段不足，必须取得全文或专家判断。

### 事实正确性

- `correct`：主语、谓词、宾语、单位、条件和证据均足以支持该事实。
- `partial`：核心关系成立，但字段或条件缺失/过度泛化。
- `incorrect`：原文不支持或字段错误。
- `uncertain`：当前证据不足。

漏抽事实必须在 `missing_fact_annotations.csv` 新增，提供可回查 evidence_id 或原文定位；否则不能宣称抽取 Recall/F1。

### 证据定位

- `locator_correct`：定位符能到达包含该摘录的原文位置。
- `excerpt_supported`：摘录没有改变原意，且足以支持其关联事实或 Gap 用法。
- `page_correct`：仅对 PDF 全文证据必填；其他证据填 `not_applicable`。

## 4. 生成与评测

在项目根目录运行：

```powershell
python demo/gold_standard/prepare_gold_set.py
python demo/gold_standard/evaluate_gold_set.py
```

可编辑工作簿为 `PathWeaver-Mat_人工金标准标注工作簿.xlsx`。CSV/JSONL 是程序评测的规范输入；若在 Excel 中标注，请将三个标注工作表另存为对应 UTF-8 CSV 后再运行评测。

## 5. 当前边界

- 当前文件是标注框架与预标注池，不是已完成的人工金标准。
- 19 条已有事实中包含人工整理种子事实和规则抽取候选，必须分别核对。
- 22 个证据对象包含人工核对短摘录、Sciverse 片段和 MinerU PDF 全文片段，三类来源应分层报告。
- 高熵合金 profile 仅用于迁移 smoke test，暂不计入正式指标。

