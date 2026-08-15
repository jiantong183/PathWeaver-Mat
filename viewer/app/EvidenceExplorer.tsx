"use client";

import { useMemo, useState } from "react";
import snapshotData from "./data/evidence-data.json";

type Paper = (typeof snapshotData.papers)[number];
type Evidence = (typeof snapshotData.evidence)[number];
type Fact = (typeof snapshotData.facts)[number];

const kindLabels: Record<string, string> = {
  pdf_fulltext_span: "PDF 全文",
  sciverse_span: "Sciverse",
  curated_primary_excerpt: "人工核对",
};

const initialPaperId =
  snapshotData.papers.find((paper) => paper.docId === "pathflow-2022")?.docId ??
  snapshotData.papers[0]?.docId ??
  "";

function shortHash(value: string) {
  return value.slice(0, 12);
}

function factValue(fact: Fact) {
  const value = typeof fact.object === "string" ? fact.object : JSON.stringify(fact.object);
  return fact.unit ? `${value} ${fact.unit}` : value;
}

function paperOrigin(paper: Paper) {
  if (paper.evidenceIds.some((id) => snapshotData.evidence.find((item) => item.evidenceId === id)?.kind === "pdf_fulltext_span")) {
    return "pdf";
  }
  return paper.sourceKind === "sciverse_api" ? "sciverse" : "seed";
}

export function EvidenceExplorer() {
  const [selectedPaperId, setSelectedPaperId] = useState(initialPaperId);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState(
    snapshotData.evidence.find(
      (item) => item.docId === initialPaperId && item.kind === "pdf_fulltext_span",
    )?.evidenceId ?? "",
  );
  const [query, setQuery] = useState("");
  const [origin, setOrigin] = useState("all");
  const [gapExpanded, setGapExpanded] = useState(false);

  const evidenceMap = useMemo(
    () => new Map(snapshotData.evidence.map((item) => [item.evidenceId, item])),
    [],
  );
  const paperMap = useMemo(
    () => new Map(snapshotData.papers.map((item) => [item.docId, item])),
    [],
  );

  const filteredPapers = useMemo(() => {
    const normalized = query.trim().toLocaleLowerCase();
    return snapshotData.papers.filter((paper) => {
      const matchesOrigin = origin === "all" || paperOrigin(paper) === origin;
      const searchable = [paper.title, paper.venue, paper.authors.join(" "), paper.doi]
        .join(" ")
        .toLocaleLowerCase();
      return matchesOrigin && (!normalized || searchable.includes(normalized));
    });
  }, [origin, query]);

  const selectedPaper = paperMap.get(selectedPaperId) ?? snapshotData.papers[0];
  const selectedEvidence = evidenceMap.get(selectedEvidenceId);
  const paperEvidence = selectedPaper
    ? snapshotData.evidence.filter((item) => item.docId === selectedPaper.docId)
    : [];
  const paperFacts = selectedPaper
    ? snapshotData.facts.filter((item) => item.docId === selectedPaper.docId)
    : [];
  const gap = snapshotData.gaps[0];

  function selectPaper(docId: string, preferredEvidenceId?: string) {
    setSelectedPaperId(docId);
    const nextEvidence = preferredEvidenceId
      ? evidenceMap.get(preferredEvidenceId)
      : snapshotData.evidence.find(
          (item) => item.docId === docId && item.kind === "pdf_fulltext_span",
        ) ?? snapshotData.evidence.find((item) => item.docId === docId);
    setSelectedEvidenceId(nextEvidence?.evidenceId ?? "");
  }

  function followEvidence(evidenceId: string) {
    const evidence = evidenceMap.get(evidenceId);
    if (!evidence) return;
    selectPaper(evidence.docId, evidenceId);
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand-block">
          <span className="brand-mark" aria-hidden="true">PW</span>
          <div>
            <p className="eyebrow">PATHWEAVER-MAT</p>
            <p className="brand-title">文献证据链工作台</p>
          </div>
        </div>
        <div className="run-status">
          <span className="status-dot" aria-hidden="true" />
          离线快照 · 审计通过
        </div>
      </header>

      <section className="hero" aria-labelledby="science-question">
        <div className="hero-copy">
          <p className="eyebrow accent">当前科学问题</p>
          <h1 id="science-question">{snapshotData.question}</h1>
          <p className="profile-line">
            领域配置：{snapshotData.profileName} · <code>{snapshotData.profileId}</code>
          </p>
          <div className="boundary-row" aria-label="结论边界图例">
            <span className="legend fact">文献事实</span>
            <span className="legend review">规则抽取 · 待复核</span>
            <span className="legend hypothesis">待验证假设</span>
          </div>
        </div>
        <div className="hero-aside">
          <p>证据门状态</p>
          <strong>通过</strong>
          <span>{Math.round((gap?.evidenceCompleteness ?? 0) * 100)}% 种子证据覆盖</span>
        </div>
      </section>

      <section className="pipeline-strip" aria-label="文献 Agent 工作流">
        {snapshotData.pipeline.map((node, index) => (
          <div className="pipeline-node" key={node.label}>
            <span className="node-index">{String(index + 1).padStart(2, "0")}</span>
            <div>
              <strong>{node.label}</strong>
              <small>{node.detail}</small>
            </div>
          </div>
        ))}
      </section>

      <section className="metric-grid" aria-label="运行指标">
        <Metric label="检索候选" value={snapshotData.metrics.retrieved} note="离线 + Sciverse" />
        <Metric label="纳入文献" value={snapshotData.metrics.included} note="保留纳排原因" />
        <Metric label="证据对象" value={snapshotData.metrics.evidence} note={`${snapshotData.metrics.pdfEvidence} 条来自 PDF`} />
        <Metric label="事实/候选" value={snapshotData.metrics.facts} note="区分人工与规则抽取" />
        <Metric label="Research Gap" value={snapshotData.metrics.gaps} note="证据约束生成" />
      </section>

      <section className="workbench">
        <aside className="panel library-panel" aria-label="文献库">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">LITERATURE</p>
              <h2>纳入文献</h2>
            </div>
            <span className="count-chip">{filteredPapers.length}</span>
          </div>
          <label className="search-box">
            <span className="sr-only">检索文献</span>
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="标题、作者、DOI…"
            />
          </label>
          <div className="filter-row" aria-label="来源筛选">
            {[
              ["all", "全部"],
              ["pdf", "PDF"],
              ["sciverse", "Sciverse"],
              ["seed", "种子"],
            ].map(([value, label]) => (
              <button
                className={origin === value ? "filter active" : "filter"}
                key={value}
                onClick={() => setOrigin(value)}
                type="button"
              >
                {label}
              </button>
            ))}
          </div>
          <div className="paper-list">
            {filteredPapers.map((paper) => (
              <button
                className={paper.docId === selectedPaper?.docId ? "paper-card selected" : "paper-card"}
                key={paper.docId}
                onClick={() => selectPaper(paper.docId)}
                type="button"
              >
                <span className="ref-number">[{paper.refNumber}]</span>
                <span className="paper-card-body">
                  <strong>{paper.title}</strong>
                  <small>{paper.year ?? "年份未知"} · {paper.venue}</small>
                  <span className="paper-badges">
                    <em>{paper.evidenceIds.length} 证据</em>
                    {paperOrigin(paper) === "pdf" && <em className="pdf">PDF 全文</em>}
                    {paper.sourceKind === "sciverse_api" && <em className="api">Sciverse</em>}
                  </span>
                </span>
              </button>
            ))}
          </div>
        </aside>

        <section className="panel evidence-panel" aria-label="文献事实与证据">
          {selectedPaper && (
            <>
              <div className="paper-detail-head">
                <div>
                  <p className="eyebrow">SELECTED PAPER · [{selectedPaper.refNumber}]</p>
                  <h2>{selectedPaper.title}</h2>
                  <p className="authors">
                    {selectedPaper.authors.length ? selectedPaper.authors.join(", ") : "作者信息待规范化"}
                  </p>
                </div>
                <div className="score-ring" aria-label={`相关性分数 ${selectedPaper.score.toFixed(3)}`}>
                  <strong>{selectedPaper.score.toFixed(2)}</strong>
                  <span>相关性</span>
                </div>
              </div>

              <div className="metadata-row">
                <span>{selectedPaper.year ?? "n.d."}</span>
                <span>{selectedPaper.venue}</span>
                <span>{selectedPaper.doi || "DOI 未提供"}</span>
              </div>

              <div className="section-title-row">
                <div>
                  <p className="eyebrow">EVIDENCE OBJECTS</p>
                  <h3>可回查证据</h3>
                </div>
                <span>{paperEvidence.length} 条</span>
              </div>

              <div className="evidence-stack">
                {paperEvidence.map((item) => (
                  <button
                    className={item.evidenceId === selectedEvidence?.evidenceId ? "evidence-card active" : "evidence-card"}
                    key={item.evidenceId}
                    onClick={() => setSelectedEvidenceId(item.evidenceId)}
                    type="button"
                  >
                    <span className={`kind-badge ${item.kind}`}>{kindLabels[item.kind] ?? item.kind}</span>
                    <strong>{item.locator}</strong>
                    <q>{item.text}</q>
                    <span className="hash-line">SHA-256 · {shortHash(item.contentHash)}</span>
                  </button>
                ))}
              </div>

              <div className="section-title-row facts-heading">
                <div>
                  <p className="eyebrow">STRUCTURED KNOWLEDGE</p>
                  <h3>结构化事实</h3>
                </div>
                <span>{paperFacts.length} 条</span>
              </div>
              <div className="fact-table" role="table" aria-label="结构化事实">
                {paperFacts.length ? paperFacts.map((fact) => (
                  <button
                    className="fact-row"
                    key={fact.factId}
                    onClick={() => followEvidence(fact.evidenceId)}
                    type="button"
                  >
                    <span className={fact.reviewPending ? "fact-state review" : "fact-state verified"}>
                      {fact.reviewPending ? "待复核" : "事实"}
                    </span>
                    <span><b>{fact.subject}</b><small>{fact.predicate}</small></span>
                    <strong>{factValue(fact)}</strong>
                    <code>{shortHash(fact.evidenceId)}</code>
                  </button>
                )) : <p className="empty-state">当前文献尚无通过 Schema 的事实对象，证据片段仍保留。</p>}
              </div>
            </>
          )}
        </section>

        <aside className="panel gap-panel" aria-label="Research Gap 核验">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">RESEARCH GAP</p>
              <h2>缺失连接核验</h2>
            </div>
            <span className="verified-chip">证据门通过</span>
          </div>
          {gap && (
            <>
              <div className="coverage-card">
                <div>
                  <strong>{Math.round(gap.evidenceCompleteness * 100)}%</strong>
                  <span>证据完整度</span>
                </div>
                <div className="coverage-track" aria-hidden="true">
                  <span style={{ width: `${gap.evidenceCompleteness * 100}%` }} />
                </div>
                <small>综合评分：待领域专家评审</small>
              </div>
              <article className="gap-summary">
                <p className="gap-id">{gap.gapId}</p>
                <h3>端点条件多路径生成与分级核验尚缺统一基准</h3>
                <p>{gap.problem}</p>
              </article>

              <div className="support-block">
                <h3>支撑证据链</h3>
                <div className="support-list">
                  {gap.supportingEvidenceIds.map((evidenceId) => {
                    const item = evidenceMap.get(evidenceId) as Evidence | undefined;
                    const paper = item ? paperMap.get(item.docId) : undefined;
                    return (
                      <button key={evidenceId} onClick={() => followEvidence(evidenceId)} type="button">
                        <span>[{paper?.refNumber ?? "?"}]</span>
                        <strong>{item?.locator ?? evidenceId}</strong>
                        {item?.kind === "pdf_fulltext_span" && <em>PDF</em>}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="hypothesis-card">
                <span>H1 · 待验证假设</span>
                <p>{gap.falsifiableHypothesis}</p>
              </div>

              <button
                className="expand-button"
                onClick={() => setGapExpanded((value) => !value)}
                type="button"
                aria-expanded={gapExpanded}
              >
                {gapExpanded ? "收起核验协议" : "展开核验协议"}
                <span aria-hidden="true">{gapExpanded ? "−" : "+"}</span>
              </button>
              {gapExpanded && (
                <div className="gap-details">
                  <Detail label="证据缺失或冲突" value={gap.missingOrConflictingEvidence} />
                  <Detail label="新颖性边界" value={gap.noveltyBasis} />
                  <Detail label="建议验证" value={gap.suggestedValidation} />
                </div>
              )}
            </>
          )}
        </aside>
      </section>

      <footer className="audit-footer">
        <div>
          <span className="status-dot" />
          <strong>证据链完整性检查通过</strong>
          <small>事实与 Gap 均可回指现存 evidence_id</small>
        </div>
        <div className="parser-strip">
          {snapshotData.parserDocuments.map((document) => (
            <span key={document.docId}>
              {document.docId} · {document.pageCount} 页 · {document.backend}
            </span>
          ))}
        </div>
        <code>snapshot {snapshotData.generatedAt.slice(0, 10)}</code>
      </footer>
    </main>
  );
}

function Metric({ label, value, note }: { label: string; value: number; note: string }) {
  return (
    <article className="metric-card">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{note}</small>
    </article>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="detail-row">
      <strong>{label}</strong>
      <p>{value}</p>
    </div>
  );
}
