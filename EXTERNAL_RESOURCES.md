# External resources and access disclosure

| Resource | Version/access | Role | Included? |
|---|---|---|---|
| Sciverse API | `https://api.sciverse.space`, authorized account access | Optional online search and evidence locator | No token; sanitized short reference-run records only |
| MinerU | 3.4.4, pipeline backend | Optional high-fidelity PDF parsing | Adapter source only; no environment, model, or cache |
| pypdf | 6.10.0 | PDF text-layer fallback and test | Dependency declaration only |
| PathFlow paper | PMLR v180 publisher page | Openly accessible PDF sample | Metadata/source URL only; PDF excluded |
| IDPP paper | arXiv:1406.1512 | Openly accessible PDF sample | Metadata/source URL only; PDF excluded |
| npm ecosystem | Exact versions and integrity hashes in `viewer/package-lock.json` | Local evidence viewer | Source/lockfile only |

Paper-level DOI, title, venue, URL, and source notes are retained in `data/*.jsonl`, `data/pdfs/sources.json`, and the frozen run. Source access does not automatically grant redistribution rights. Database and service results must be cited and reused under their own terms.
