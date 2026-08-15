# Submission verification report

Verification date: 2026-08-15 (Asia/Shanghai). The checks below were executed from a generated clean `submission/source_code` tree before the final white-list rebuild.

| Check | Result |
|---|---|
| Strict package preflight | Passed: no credentials, local absolute paths, PDFs, virtual environments, npm modules, caches, or build outputs; SHA-256 list valid |
| Python compile check | Passed |
| Python regression tests | 9/9 passed |
| Solid-electrolyte offline run | 7 retrieved, 7 included, 7 evidence objects, 14 facts, 1 candidate Gap |
| HEA transfer smoke test | 4 retrieved, 4 included, 7 evidence objects, 13 facts, 1 explicitly scoped missing connection |
| Gold-label evaluation | Correctly returned `insufficient_adjudicated_labels`; all measured metrics remain null |
| Viewer dependency install | `npm ci` completed from the exact lockfile (471 packages) |
| Viewer production build | Passed with vinext/Vite |
| Viewer tests | 2/2 passed |
| GitHub Pages export | Passed: one static route, repository subpath assets resolved, 1/1 artifact test passed |
| License scope | Passed: project-authored code is distributed under the MIT License; third-party components, data, publications, evidence excerpts, databases, and model artifacts are excluded |

The sanitized frozen hybrid/MinerU reference output remains 17 retrieved, 14 included, 22 evidence objects, 19 facts or fact candidates, and one evidence-constrained candidate Gap. It is inspected evidence, not a substitute for external-service/PDF-cache reproduction.
