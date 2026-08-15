# Reproducibility record

## Deterministic controls

The authoritative parameters are `config/demo.json`: random seed `20260811`, offline `top_k=20`, Sciverse `top_k=10`, Sciverse timeout `30 s`, screening threshold `0.01`, evidence gate `0.75`, and at most `3` PDF evidence chunks per paper. The pipeline seeds Python's `random` module at entry and writes these pipeline parameters into each new `run_manifest.json`.

The current algorithms are deterministic sorting, rule matching, normalization, and evidence gates. The seed is fixed defensively; no generative model is invoked by the base workflow.

## Reproduction levels

1. `preflight`: checks required files, forbidden artifacts, placeholder credentials, local absolute paths, and SHA-256 integrity.
2. `test`: runs the nine Python regression tests.
3. `offline`: runs the solid-electrolyte profile without external APIs.
4. `hea`: runs the four-paper high-entropy-alloy transfer smoke test through the same pipeline.
5. `gold-eval`: confirms that metrics remain unavailable until adjudicated labels exist.
6. `viewer-test`: performs the production build and two HTML/data tests.

The frozen hybrid/MinerU reference run contains 17 retrieved candidates, 14 included papers, 22 evidence objects, 19 facts or fact candidates, and one evidence-constrained candidate Gap. Its absolute local paths have been replaced with submission-relative paths. The source run itself was completed on 2026-08-11; its recorded content hashes remain historical run evidence.

The offline run does not reproduce the additional Sciverse and MinerU evidence because credentials, copyrighted PDFs, and parser caches are excluded. It reproduces the executable workflow and output schemas. Exact external-run reproduction requires legally obtained source PDFs, MinerU 3.4.4, and authorized Sciverse access.
