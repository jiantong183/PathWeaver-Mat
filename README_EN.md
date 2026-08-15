# PathWeaver-Mat: An Evidence-First Materials Literature Agent

[简体中文](README.md) | [English](README_EN.md)

> Turn materials-science questions into traceable, verifiable, and auditable literature evidence chains, then identify candidate Research Gaps under explicit evidence constraints.

**[Open the evidence viewer](https://jiantong183.github.io/PathWeaver-Mat/)** · [Quick start](#quick-start) · [Detailed Demo guide](DEMO_README.md) · [MIT License](LICENSE)

PathWeaver-Mat is not a general-purpose chatbot that produces a one-shot answer. It decomposes materials literature research into a traceable Agent workflow: define the scientific question, retrieve and screen papers, parse PDFs, extract evidence and facts, normalize materials terminology and values, fuse information across papers, generate candidate gaps, and return to the original source for citation verification. Every stage writes structured intermediate objects and audit records.

The open-source release implements an executable loop for the competition's basic task. It includes a sulfide solid-electrolyte case study, a high-entropy-alloy transfer smoke test, a human gold-standard framework, and a static evidence viewer. The simulation-validation loop (Route B) is a future experimental route, not a completed result.

## Why PathWeaver-Mat

The hard part of materials literature research is not merely finding papers:

- the same material, structure, or computational method can appear under different names;
- claims are scattered across body text, captions, tables, and supplementary material;
- temperatures, units, structures, and computational conditions are often not directly comparable;
- generated summaries can lose provenance, while proposed Research Gaps may lack evidence;
- retrieval, exclusion, extraction, and judgment steps are difficult to reproduce or audit.

PathWeaver-Mat connects these steps through evidence objects, fact objects, candidate gaps, and verification protocols, with an evidence gate that cannot be bypassed.

## How the Agent system works

![Four-stage PathWeaver-Mat literature Agent workflow](docs/assets/literature-agent-workflow.png)

| Stage | Agent task | Persisted outputs |
|---|---|---|
| Define and retrieve | Scope the question, build queries, retrieve from multiple sources, deduplicate, and screen | Candidate papers and screening records |
| Parse and structure | Parse PDFs, preserve page/section/chunk/hash locators, and extract materials, conditions, and values | Evidence objects and normalized fact objects |
| Fuse and identify gaps | Align entities and conditions across papers; detect consensus, conflicts, and missing links | Candidate gaps, supporting evidence chains, and insufficient-evidence states |
| Verify and report | Return to source passages, check values, units, and wording, and freeze review status | Literature report, citations, audit log, and run manifest |

The base pipeline uses deterministic sorting, rule matching, normalization, and evidence-gate logic; it does not invoke a generative model. Domain semantics live in replaceable profiles, so the scientific question, terminology, retrieval expansion, fact rules, and gap templates can change without modifying the main pipeline.

## Core capabilities

| Capability | Current implementation |
|---|---|
| Literature retrieval | Offline seed corpus, optional Sciverse retrieval, and replayable hybrid mode |
| Deduplication and screening | DOI/title deduplication with inclusion/exclusion status and reasons |
| Full-text PDF parsing | MinerU-first with pypdf fallback; records the actual backend, pages, sections, chunks, and content hashes |
| Evidence and fact extraction | Short evidence snippets with provenance and locators, plus structured facts linked back to evidence |
| Cross-paper fusion | Normalizes material names, units, and fields; separates consensus, conflicts, and missing links |
| Research Gap handling | Produces candidate gaps only within the current evidence set and retains review states when evidence is insufficient |
| Domain transfer | The same pipeline runs the solid-electrolyte case and a high-entropy-alloy profile smoke test |
| Audit and reproducibility | Fixed parameters and seed, run manifests, audit logs, and SHA-256 integrity checks |
| Interactive inspection | Static viewer for search, source filters, evidence locators, fact-to-evidence jumps, and gap evidence links |

## Online Demo

Open the **[PathWeaver-Mat evidence viewer](https://jiantong183.github.io/PathWeaver-Mat/)** to inspect the frozen reference run without installing Python or Node.js and without configuring a token.

The deployed site is a static snapshot. It does not call Sciverse or read a local `.env` at runtime. The viewer supports:

- search by paper title, author, or DOI;
- filtering PDF, Sciverse, and manually curated seed evidence;
- inspection of PDF page, section, chunk ID, and content hash;
- jumps from structured facts to their `evidence_id` records;
- expansion of supporting evidence and verification protocols for candidate gaps;
- visual distinction between literature facts, rule-extracted items awaiting review, and hypotheses awaiting validation.

## Example question and frozen run

The primary case asks:

> What evidence conflicts and research gaps exist in concerted lithium-ion migration pathways and their NEB/MLMD simulation methods for LGPS-type sulfide solid electrolytes?

![Object counts, completed verification, and factual boundaries of the frozen PathWeaver-Mat run](docs/assets/frozen-run-status.png)

The frozen hybrid/MinerU reference run contains 17 retrieved candidates, 14 included papers, 22 evidence objects, 19 facts or fact candidates, and one evidence-constrained candidate gap. These are inspectable **object counts**, not accuracy or performance metrics.

The human gold-standard framework is present, but no item has completed adjudication. Precision, Recall, F1, nDCG, and evidence-location accuracy therefore remain null and are not reported as experimental results. See [TEST_REPORT.md](TEST_REPORT.md) and [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## Quick start

### 1. Run the minimal offline loop

Python 3.10 or newer is required. The base offline workflow uses only the Python standard library.

```powershell
git clone https://github.com/jiantong183/PathWeaver-Mat.git
cd PathWeaver-Mat
python run_demo.py run --mode offline --output runs/local-offline
```

The run writes the following files to `runs/local-offline`:

```text
search_results.jsonl      retrieved candidates
screening.csv             inclusion/exclusion decisions and reasons
evidence.jsonl            traceable evidence objects
normalized_facts.jsonl    normalized fact objects
gaps.json                 candidate gaps and supporting evidence
audit.jsonl               stage-level audit records
report.md                 literature research report
run_manifest.json         parameters, sources, and hashes
```

### 2. Run submission verification

```powershell
python scripts\preflight_submission.py --root .
python -m pip install -r requirements-test.txt
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action test
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action offline
```

For a formally exported source package that does not contain `.git`, run `run_submission.ps1 -Action preflight` for strict package checks. `-Action all` also runs the high-entropy-alloy transfer test, gold-standard evaluation, and viewer build/tests. Viewer testing requires Node.js 22.13 or newer and needs network access only when `node_modules` is absent.

### 3. Switch the materials-domain profile

```powershell
python run_demo.py run `
  --mode offline `
  --profile config/profiles/high_entropy_alloy_mechanical_properties.json `
  --output runs/hea-profile-smoke
```

To add a domain, copy a profile under `config/profiles` and configure the question, corpus, retrieval expansion, screening terms, material aliases, unit mapping, fact rules, and gap templates. No change to `pipeline.py`, `retrieval.py`, or `pdf_parser.py` is required.

## Optional online retrieval and PDF parsing

Sciverse is not required for the offline Demo. For authorized online retrieval, copy `.env.example` to a local `.env`, add `SCIVERSE_API_TOKEN`, and keep `.env` out of Git:

```powershell
python run_demo.py sciverse-smoke --env-file .env
python run_demo.py run --mode hybrid --env-file .env --output runs/hybrid-local
```

Source PDFs and MinerU caches are excluded for copyright, size, and reproducibility-boundary reasons. After obtaining PDFs legally, use the `parse-pdf` command to generate page text, chunks, locators, and hashes. See [DEMO_README.md](DEMO_README.md) for details.

## Repository layout

```text
PathWeaver-Mat/
├─ pathweaver_demo/       generic retrieval, parsing, evidence, fusion, and reporting pipeline
├─ config/profiles/       replaceable materials-domain profiles
├─ data/                  reviewed minimal offline seed corpora and source notes
├─ runs/hybrid-mineru-demo/
│                         sanitized frozen reference run
├─ gold_standard/         annotation pool, protocol, and evaluator
├─ viewer/                evidence-viewer source and static deployment setup
├─ scripts/               preflight, execution, parsing, and data-build scripts
├─ tests/                 Python regression tests
└─ docs/assets/           README figures
```

## Verification status

The submission package passed the following checks on 2026-08-15:

| Check | Result |
|---|---|
| Strict preflight and credential scan | Passed |
| Python regression tests | 9/9 passed |
| Solid-electrolyte offline loop | 7 retrieved, 7 included, 7 evidence objects, 14 facts, 1 candidate gap |
| HEA transfer smoke test | 4 retrieved, 4 included, 7 evidence objects, 13 facts, 1 explicitly scoped missing link |
| Gold-standard state guard | Correctly returned `insufficient_adjudicated_labels`; all metrics remain null |
| Viewer tests | 2/2 passed |
| GitHub Pages static export | Passed |

See [DEPENDENCIES.md](DEPENDENCIES.md), [REPRODUCIBILITY.md](REPRODUCIBILITY.md), and [TEST_REPORT.md](TEST_REPORT.md) for the environment, reproduction levels, and full verification record.

## Roadmap and factual boundaries

![PathWeaver-Mat literature-evidence loop and simulation-validation roadmap](docs/assets/dual-loop-roadmap.png)

The literature-evidence loop on the left is the implemented basic task. The simulation-validation loop (Route B) on the right is a future experimental plan and has not produced team experimental results. Additional boundaries are:

- the offline seed corpus validates the workflow but is not a systematic review or field-wide novelty search;
- online fact extraction currently relies on conservative deterministic rules and marks items for human review;
- MinerU structure counts are parser outputs and have not been compared item by item with a human gold standard;
- candidate gaps describe missing links within the current evidence set and require broader retrieval and expert review;
- the repository contains no model training, trained weights, NEB, machine-learning potential, or DFT results;
- source PDFs, credentials, parse caches, virtual environments, `node_modules`, and build outputs are excluded.

## Documentation

| Document | Contents |
|---|---|
| [DEMO_README.md](DEMO_README.md) | Full execution, Sciverse, PDF/MinerU, and viewer guide |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | Fixed controls, reproduction levels, and frozen-run notes |
| [TEST_REPORT.md](TEST_REPORT.md) | Actual pre-submission verification results |
| [DEPENDENCIES.md](DEPENDENCIES.md) | Dependencies by layer and observed environment |
| [DATA_AND_LICENSES.md](DATA_AND_LICENSES.md) | License boundaries for code, data, and external resources |
| [SOURCE_MANIFEST.csv](SOURCE_MANIFEST.csv) | Source-file inventory and SHA-256 audit data |

## License

Project-authored PathWeaver-Mat code is released under the [MIT License](LICENSE). The license does not cover source publications, evidence excerpts, Sciverse data, MinerU, third-party dependencies, or external databases; those resources remain subject to their own licenses and terms.
