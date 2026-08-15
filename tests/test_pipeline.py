from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import sys


DEMO_ROOT = Path(__file__).resolve().parents[1]
if str(DEMO_ROOT) not in sys.path:
    sys.path.insert(0, str(DEMO_ROOT))

from pathweaver_demo.io_utils import read_json
from pathweaver_demo.pipeline import deduplicate, extract_evidence_and_facts, run_pipeline
from pathweaver_demo.pdf_parser import (
    _page_texts_from_mineru_records,
    _score_pdf_chunk,
    _short_pdf_excerpt,
    parse_pdf,
)
from pathweaver_demo.retrieval import OfflineRetriever, SciverseClient
from pathweaver_demo.profiles import corpus_path_for_profile, load_profile


class OfflinePipelineTest(unittest.TestCase):
    def test_offline_pipeline_produces_auditable_outputs(self) -> None:
        config_path = DEMO_ROOT / "config" / "demo.json"
        config = read_json(config_path)
        profile, profile_path = load_profile(config["default_profile"])
        corpus_path = corpus_path_for_profile(profile)
        retriever = OfflineRetriever(corpus_path, profile["query_expansion"])
        papers = retriever.search(profile["default_question"], top_k=config["top_k"])

        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            manifest = run_pipeline(
                question=profile["default_question"],
                mode="offline",
                output_dir=output_dir,
                papers=papers,
                screening_threshold=config["screening_threshold"],
                evidence_gate=config["evidence_gate"],
                config_path=config_path,
                corpus_path=corpus_path,
                profile=profile,
                profile_path=profile_path,
            )
            required = {
                "search_results.jsonl",
                "screening.csv",
                "evidence.jsonl",
                "normalized_facts.jsonl",
                "gaps.json",
                "audit.jsonl",
                "report.md",
                "run_manifest.json",
            }
            self.assertTrue(required.issubset({path.name for path in output_dir.iterdir()}))
            self.assertGreaterEqual(manifest["counts"]["included"], 5)
            self.assertGreaterEqual(manifest["counts"]["evidence"], 5)
            gaps = json.loads((output_dir / "gaps.json").read_text(encoding="utf-8"))
            self.assertEqual(gaps[0]["status"], "candidate_supported_in_seed_corpus")
            report = (output_dir / "report.md").read_text(encoding="utf-8")
            self.assertIn("候选 Research Gap", report)
            self.assertIn("重要边界", report)
            self.assertEqual(manifest["profile_id"], "solid_electrolyte_ion_migration")
            self.assertEqual(manifest["parameters"]["random_seed"], config["random_seed"])
            self.assertEqual(
                manifest["parameters"]["pdf_max_chunks_per_paper"],
                config["pdf_max_chunks_per_paper"],
            )

    def test_high_entropy_alloy_profile_runs_without_pipeline_code_changes(self) -> None:
        config_path = DEMO_ROOT / "config" / "demo.json"
        config = read_json(config_path)
        profile, profile_path = load_profile(
            DEMO_ROOT / "config" / "profiles" / "high_entropy_alloy_mechanical_properties.json"
        )
        corpus_path = corpus_path_for_profile(profile)
        retriever = OfflineRetriever(corpus_path, profile["query_expansion"])
        papers = retriever.search(profile["default_question"], top_k=config["top_k"])

        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            manifest = run_pipeline(
                question=profile["default_question"],
                mode="offline",
                output_dir=output_dir,
                papers=papers,
                screening_threshold=config["screening_threshold"],
                evidence_gate=config["evidence_gate"],
                config_path=config_path,
                corpus_path=corpus_path,
                profile=profile,
                profile_path=profile_path,
            )
            self.assertEqual(manifest["profile_id"], "high_entropy_alloy_mechanical_properties")
            self.assertEqual(manifest["counts"]["included"], 4)
            self.assertGreaterEqual(manifest["counts"]["evidence"], 4)
            gaps = json.loads((output_dir / "gaps.json").read_text(encoding="utf-8"))
            self.assertEqual(gaps[0]["status"], "smoke_test_supported_missing_connection")
            self.assertIn("迁移性验证报告", (output_dir / "report.md").read_text(encoding="utf-8"))

    def test_sciverse_chunk_mapping_and_duplicate_merge(self) -> None:
        client = SciverseClient(token="unit-test-token")
        client.agentic_search = lambda question, top_k: {
            "hits": [
                {
                    "doc_id": "doc-1",
                    "chunk_id": "chunk-1",
                    "title": "LGPS migration study",
                    "author": ["A. Author"],
                    "publication_published_year": 2024,
                    "publication_venue_name_unified": "Test Journal",
                    "chunk": "LGPS concerted migration was evaluated using CI-NEB in this study.",
                    "offset": 10,
                    "page_no": 2,
                    "score": 0.9,
                },
                {
                    "doc_id": "doc-1",
                    "chunk_id": "chunk-2",
                    "title": "LGPS migration study",
                    "author": ["A. Author"],
                    "chunk": "Molecular dynamics was used to examine lithium transport in LGPS.",
                    "offset": 20,
                    "page_no": 3,
                    "score": 0.8,
                },
            ]
        }
        papers = client.search_as_papers("LGPS migration", top_k=2)
        self.assertEqual(len(papers), 2)
        self.assertTrue(papers[0].evidence[0]["text"])
        self.assertNotIn("chunk", papers[0].raw)
        self.assertIn("chunk_sha256", papers[0].raw)
        unique, rows = deduplicate(papers)
        self.assertEqual(len(unique), 1)
        self.assertEqual(len(unique[0].evidence), 2)
        self.assertIn("merged 2", rows[0]["reason"])
        evidence, facts = extract_evidence_and_facts(unique)
        self.assertEqual(len(evidence), 2)
        self.assertGreaterEqual(len(facts), 3)

    def test_pdf_parser_creates_page_and_chunk_cache(self) -> None:
        from reportlab.pdfgen import canvas

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf_path = tmp_path / "fixture.pdf"
            drawing = canvas.Canvas(str(pdf_path))
            drawing.drawString(72, 760, "1 INTRODUCTION")
            drawing.drawString(72, 730, "We present an IDPP method for a minimum energy path and NEB initialization.")
            drawing.showPage()
            drawing.drawString(72, 760, "2 RESULTS")
            drawing.drawString(72, 730, "The method reduces convergence iterations compared with linear interpolation.")
            drawing.save()

            manifest = parse_pdf(
                pdf_path=pdf_path,
                doc_id="fixture-doc",
                output_root=tmp_path / "parsed",
                backend="pypdf",
                source_url="https://example.invalid/fixture",
                license_note="test fixture",
                chunk_words=40,
                overlap_words=5,
            )
            output_dir = tmp_path / "parsed" / "fixture-doc"
            self.assertEqual(manifest["backend_used"], "pypdf")
            self.assertEqual(manifest["page_count"], 2)
            self.assertEqual(manifest["nonempty_page_count"], 2)
            self.assertGreaterEqual(manifest["chunk_count"], 2)
            self.assertTrue((output_dir / "pages.jsonl").exists())
            self.assertTrue((output_dir / "chunks.jsonl").exists())
            self.assertTrue((output_dir / "document.md").exists())

    def test_mineru_structured_captions_are_included_in_page_text(self) -> None:
        records = [
            {"type": "text", "page_idx": 0, "text": "Introduction"},
            {"type": "page_number", "page_idx": 0, "text": "1"},
            {
                "type": "image",
                "page_idx": 1,
                "image_caption": ["FIG. 3. IDPP produces a continuous path."],
                "image_footnote": [],
            },
            {
                "type": "table",
                "page_idx": 2,
                "table_caption": ["TABLE I. Barrier comparison."],
                "table_body": "<table><tr><td>IDPP</td></tr></table>",
                "table_footnote": ["Values are reported in eV."],
            },
        ]
        pages, content_types = _page_texts_from_mineru_records(records)
        self.assertEqual(len(pages), 3)
        self.assertEqual(pages[0], "Introduction")
        self.assertIn("FIG. 3", pages[1])
        self.assertIn("TABLE I", pages[2])
        self.assertIn("IDPP", pages[2])
        self.assertEqual(content_types["image"], 1)

    def test_comparative_figure_caption_is_evidence_rich(self) -> None:
        caption_chunk = {
            "page_start": 10,
            "section": "III. APPLICATIONS",
            "text": (
                "FIG. 3. Linear interpolation gives a discontinuous path and divergence, "
                "while the IDPP path is continuous with equal spacing before NEB using atomic forces obtained from DFT."
            ),
        }
        generic_intro = {
            "page_start": 2,
            "section": "I. INTRODUCTION",
            "text": "The nudged elastic band method is frequently used to find a minimum energy path.",
        }
        self.assertGreater(_score_pdf_chunk(caption_chunk), _score_pdf_chunk(generic_intro))

        excerpt = _short_pdf_excerpt(
            "FIG. 3. (b) The LST path is discontinuous. "
            "(c) The IDPP path was generated by NEB on the objective surface given by eqn. 3. "
            "The path is continuous and has equal spacing. "
            "(d) The minimum energy path was found using <sup>atomic</sup> forces obtained from DFT."
        )
        self.assertIn("IDPP", excerpt)
        self.assertIn("equal spacing", excerpt)
        self.assertNotIn("<sup>", excerpt)


if __name__ == "__main__":
    unittest.main()
