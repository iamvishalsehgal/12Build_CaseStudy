import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader

from document_classifier.errors import ProcessingError
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.fixture_generation import generate_fixtures


EXPECTED_CATEGORIES = {
    "quote",
    "drawing",
    "specification",
    "bill_of_quantities",
    "contract",
    "other",
}
EXPECTED_SPLITS = {"training", "validation", "final_test"}


class FixtureGenerationTest(unittest.TestCase):
    def test_fixture_ids_are_unique_across_all_splits(self):
        with tempfile.TemporaryDirectory() as output:
            manifest = generate_fixtures(Path(output))

        fixture_ids = [
            record["fixture_id"] for record in manifest["classification"]
        ]
        self.assertEqual(len(fixture_ids), len(set(fixture_ids)))

    def test_validation_ambiguity_cases_cover_conflict_and_insufficient_evidence(self):
        with tempfile.TemporaryDirectory() as output:
            output_dir = Path(output)
            manifest = generate_fixtures(output_dir)
            validation_ambiguous = [
                record
                for record in manifest["classification"]
                if record["split"] == "validation"
                and record["status"] == "ambiguous"
            ]
            self.assertEqual(12, len(validation_ambiguous))
            self.assertEqual(
                {"conflicting", "insufficient"},
                {record["ambiguity_type"] for record in validation_ambiguous},
            )
            self.assertEqual(
                {"conflicting": 6, "insufficient": 6},
                {
                    ambiguity_type: sum(
                        record["ambiguity_type"] == ambiguity_type
                        for record in validation_ambiguous
                    )
                    for ambiguity_type in ("conflicting", "insufficient")
                },
            )
            strong_signals = {
                "quote": ("quotation", "quote", "estimate", "quoted"),
                "drawing": (
                    "technical drawing",
                    "floor plan",
                    "site plan",
                    "blueprint",
                ),
                "specification": (
                    "technical specification",
                    "material specification",
                ),
                "bill_of_quantities": ("bill of quantities", "quantity schedule"),
                "contract": ("contract", "agreement", "terms and conditions"),
            }
            for record in validation_ambiguous:
                if record["ambiguity_type"] != "conflicting":
                    continue
                text = (output_dir / record["path"]).read_text().lower()
                signalled_categories = {
                    category
                    for category, phrases in strong_signals.items()
                    if any(phrase in text for phrase in phrases)
                }
                self.assertGreaterEqual(
                    len(signalled_categories),
                    2,
                    msg=record["fixture_id"],
                )

    def test_expanding_validation_does_not_change_final_test_fixture_ids(self):
        with tempfile.TemporaryDirectory() as output:
            manifest = generate_fixtures(Path(output))

        final_test_ids = {
            record["fixture_id"]
            for record in manifest["classification"]
            if record["split"] == "final_test"
        }
        self.assertEqual(
            {
                "fixture-final_test-{0:03d}".format(sequence)
                for sequence in range(29, 43)
            },
            final_test_ids,
        )

    def test_ambiguous_fixture_text_is_disjoint_across_splits(self):
        with tempfile.TemporaryDirectory() as output:
            output_dir = Path(output)
            manifest = generate_fixtures(output_dir)
            texts_by_split = {
                split: {
                    (output_dir / record["path"]).read_text().strip()
                    for record in manifest["classification"]
                    if record["split"] == split
                    and record["status"] == "ambiguous"
                }
                for split in EXPECTED_SPLITS
            }

            self.assertTrue(
                texts_by_split["training"].isdisjoint(texts_by_split["validation"])
            )
            self.assertTrue(
                texts_by_split["training"].isdisjoint(texts_by_split["final_test"])
            )
            self.assertTrue(
                texts_by_split["validation"].isdisjoint(texts_by_split["final_test"])
            )

    def test_generates_all_categories_and_ambiguous_outcomes_for_each_split(self):
        with tempfile.TemporaryDirectory() as output:
            manifest = generate_fixtures(Path(output))
            classification = manifest["classification"]
            self.assertEqual(
                EXPECTED_SPLITS,
                {record["split"] for record in classification},
            )

            for split in EXPECTED_SPLITS:
                records = [
                    record for record in classification if record["split"] == split
                ]
                self.assertEqual(
                    EXPECTED_CATEGORIES,
                    {
                        record["category"]
                        for record in records
                        if record["status"] == "classified"
                    },
                )
                self.assertGreaterEqual(
                    sum(record["status"] == "ambiguous" for record in records),
                    2,
                )
                for category in EXPECTED_CATEGORIES:
                    self.assertGreaterEqual(
                        sum(record["category"] == category for record in records),
                        2,
                    )
                self.assertTrue(
                    all(
                        record["category"] is None
                        for record in records
                        if record["status"] == "ambiguous"
                    )
                )

    def test_project_family_and_template_identifiers_do_not_leak_between_splits(self):
        with tempfile.TemporaryDirectory() as output:
            manifest = generate_fixtures(Path(output))

            for field in ("project_id", "document_family", "template_id"):
                identifiers_by_split = {
                    split: {
                        record[field]
                        for record in manifest["classification"]
                        if record["split"] == split
                    }
                    for split in EXPECTED_SPLITS
                }
                self.assertTrue(
                    identifiers_by_split["training"].isdisjoint(
                        identifiers_by_split["validation"]
                    )
                )
                self.assertTrue(
                    identifiers_by_split["training"].isdisjoint(
                        identifiers_by_split["final_test"]
                    )
                )
                self.assertTrue(
                    identifiers_by_split["validation"].isdisjoint(
                        identifiers_by_split["final_test"]
                    )
                )

    def test_generating_twice_produces_identical_files_and_manifest(self):
        with tempfile.TemporaryDirectory() as first_dir, tempfile.TemporaryDirectory() as second_dir:
            first_manifest = generate_fixtures(Path(first_dir))
            second_manifest = generate_fixtures(Path(second_dir))

            self.assertEqual(first_manifest, second_manifest)
            self.assertEqual(
                _file_digests(Path(first_dir)),
                _file_digests(Path(second_dir)),
            )

    def test_classification_manifest_records_fixture_paths_and_labels(self):
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output)
            manifest = generate_fixtures(output_path)
            written_manifest = json.loads(
                (output_path / "manifest.json").read_text()
            )

            self.assertEqual(manifest, written_manifest)
            for record in manifest["classification"]:
                fixture = output_path / record["path"]
                self.assertTrue(fixture.is_file())
                self.assertTrue(fixture.read_text().strip())
                self.assertEqual("text/plain", record["mime_type"])
                self.assertIn(record["status"], ("classified", "ambiguous"))
                if record["category"] is not None:
                    metadata_values = (
                        record["fixture_id"],
                        record["project_id"],
                        record["document_family"],
                        record["template_id"],
                        record["document_id"],
                        record["tenant_id"],
                        record["file_name"],
                        record["path"],
                    )
                    self.assertTrue(
                        all(
                            record["category"] not in value.lower()
                            for value in metadata_values
                        )
                    )

    def test_pdf_fixture_manifest_separates_extraction_cases_from_classification(self):
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output)
            manifest = generate_fixtures(output_path)

            pdf_records = manifest["pdf_fixtures"]
            self.assertEqual(
                {"valid", "sparse", "empty", "corrupt", "end_to_end"},
                {record["scenario"] for record in pdf_records},
            )
            self.assertTrue(all("category" not in record for record in pdf_records))

            by_scenario = {record["scenario"]: record for record in pdf_records}
            valid_reader = PdfReader(str(output_path / by_scenario["valid"]["path"]))
            sparse_reader = PdfReader(str(output_path / by_scenario["sparse"]["path"]))
            empty_reader = PdfReader(str(output_path / by_scenario["empty"]["path"]))
            self.assertTrue(valid_reader.pages[0].extract_text().strip())
            self.assertTrue(sparse_reader.pages[0].extract_text().strip())
            self.assertEqual("", (empty_reader.pages[0].extract_text() or "").strip())

            corrupt_bytes = (
                output_path / by_scenario["corrupt"]["path"]
            ).read_bytes()
            with self.assertRaises(ProcessingError) as raised:
                PypdfTextExtractor().extract(corrupt_bytes, "application/pdf")
            self.assertEqual("PDF_UNREADABLE", raised.exception.code)
            self.assertEqual(
                "PDF_UNREADABLE",
                by_scenario["corrupt"]["expected_error_code"],
            )


def _file_digests(directory):
    return {
        str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in directory.rglob("*")
        if path.is_file()
    }


if __name__ == "__main__":
    unittest.main()
