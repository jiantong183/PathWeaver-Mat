# PathWeaver-Mat source submission

[简体中文](README.md) | [English](README_EN.md)

This is the clean source-code freeze `0.4.0-submission.1` for the PathWeaver-Mat literature Agent Demo. It contains the deterministic literature workflow, PDF parsing adapter, two material-domain profiles, gold-standard evaluation framework, tests, the evidence viewer source, and a sanitized frozen reference run.

## Quick verification

From this directory on Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action preflight
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action test
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action offline
```

`-Action all` additionally runs the HEA transfer smoke test, gold-label evaluator, and viewer build/tests. Viewer dependency installation requires network access only when `node_modules` is absent.

The base offline workflow uses Python 3.10+ standard library only. Full PDF tests need the pinned packages in `requirements-test.txt`. Online Sciverse mode is optional and requires a local `.env` copied from `.env.example`.

## Submission facts

- There is no model-training stage, training code, trained weight, NEB/DFT run, or claimed route-B performance result in this submission.
- The fixed seed and key runtime parameters are in `config/demo.json` and recorded in new run manifests.
- `runs/hybrid-mineru-demo` is a sanitized, inspectable reference output, not a promise that the online/API/PDF-cache run can be repeated without those external resources.
- PDFs, MinerU parse caches, virtual environments, credentials, `node_modules`, and build outputs are intentionally excluded.
- PathWeaver-Mat project code is released under the MIT License; see `LICENSE` and `DATA_AND_LICENSES.md` for scope and third-party boundaries.
- `.github/workflows/pages.yml` publishes the viewer as a static GitHub Pages site; the build derives the repository subpath automatically and does not call Sciverse.

See `REPRODUCIBILITY.md`, `DEPENDENCIES.md`, and `SOURCE_MANIFEST.csv` for the full audit trail. The original detailed Demo guide is preserved as `DEMO_README.md`.
