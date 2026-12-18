import json
import tempfile
import unittest
from pathlib import Path

from document_classifier.evaluation import (
    evaluate_final_test_fixtures,
    evaluate_validation_fixtures,
)
from document_classifier.fixture_generation import generate_fixtures


class ValidationEvaluationTest(unittest.TestCase):
    def test_final_evaluation_uses_locked_rules_threshold_without_training_or_tuning(
        self,
    ):
        with tempfile.TemporaryDirectory() as output:
            output_dir = Path(output)
            final_directory = output_dir / "classification/final_test"
            final_directory.mkdir(parents=True)
            (final_directory / "document-001.txt").write_text("Quotation estimate")
            (final_directory / "document-002.txt").write_text(
                "Quotation and contract agreement terms"
            )
            manifest = {
                "classification": [
                    {
                        "split": "training",
                        "status": "classified",
                        "category": "quote",
                        "path": "missing-training-file.txt",
                        "file_name": "document-000.txt",
                    },
                    {
                        "split": "validation",
                        "status": "classified",
                        "category": "quote",
                        "path": "missing-validation-file.txt",
                        "file_name": "document-000.txt",
                    },
                    {
                        "split": "final_test",
                        "status": "classified",
                        "category": "quote",
                        "path": "classification/final_test/document-001.txt",
                        "file_name": "document-001.txt",
                    },
                    {
                        "split": "final_test",
                        "status": "ambiguous",
                        "category": None,
                        "path": "classification/final_test/document-002.txt",
                        "file_name": "document-002.txt",
                    },
                ],
                "pdf_fixtures": [],
            }
            (output_dir / "manifest.json").write_text(json.dumps(manifest))

            report = evaluate_final_test_fixtures(output_dir)

        self.assertEqual("final_test", report["evaluation_split"])
        self.assertEqual("locked_final_evaluation", report["evaluation_purpose"])
        self.assertEqual(
            report["metrics"]["category_fixture_count"],
            report["evaluation_count"],
        )
        self.assertEqual(64, len(report["manifest_sha256"]))
        self.assertEqual("extraction_enabled_rules", report["selected_approach"])
        self.assertEqual("validation", report["threshold_source_split"])
        self.assertEqual(0.6000000000000001, report["threshold"])
        self.assertEqual(2, report["fixture_count"])
        self.assertEqual(
            1,
            report["metrics"]["confusion_matrix"]["counts"][0][0],
        )
        self.assertEqual(
            0.0,
            report["metrics"]["expected_ambiguous"]["false_acceptance_rate"],
        )

    def test_evaluates_validation_without_opening_final_test_documents(self):
        with tempfile.TemporaryDirectory() as output:
            output_dir = Path(output)
            generate_fixtures(output_dir)
            for fixture in (output_dir / "classification/final_test").iterdir():
                fixture.unlink()

            report = evaluate_validation_fixtures(output_dir)

            self.assertEqual("validation", report["evaluation_split"])
            self.assertFalse(report["final_test_used"])
            self.assertEqual("synthetic-fixtures", report["evidence_type"])
            self.assertEqual(24, report["fixture_count"])
            self.assertEqual(12, report["training_category_fixture_count"])

    def test_reports_abstentions_in_category_metrics_and_expected_ambiguity_separately(
        self,
    ):
        with tempfile.TemporaryDirectory() as output:
            output_dir = Path(output)
            generate_fixtures(output_dir)

            report = evaluate_validation_fixtures(output_dir)

        self.assertEqual(
            {"filename_only", "extraction_enabled", "naive_bayes_candidate"},
            set(report["approaches"]),
        )
        for approach in report["approaches"].values():
            metrics = approach["metrics"]
            matrix = metrics["confusion_matrix"]
            self.assertEqual(6, len(matrix["actual_labels"]))
            self.assertEqual(
                [*matrix["actual_labels"], "ambiguous"],
                matrix["predicted_labels"],
            )
            self.assertEqual(12, sum(sum(row) for row in matrix["counts"]))
            self.assertEqual(12, metrics["expected_ambiguous"]["count"])
            self.assertIn("macro_f1", metrics)
            self.assertEqual(set(matrix["actual_labels"]), set(metrics["per_category"]))
            classified_category_predictions = sum(
                sum(row[:-1]) for row in matrix["counts"]
            )
            expected_coverage = classified_category_predictions / 12
            self.assertEqual(expected_coverage, metrics["coverage"])
            self.assertLessEqual(metrics["coverage"], 1.0)
            self.assertIn("false_acceptance_rate", metrics["expected_ambiguous"])
            self.assertEqual(
                1.0 - metrics["expected_ambiguous"]["correct_abstention_rate"],
                metrics["expected_ambiguous"]["false_acceptance_rate"],
            )
            self.assertIn("threshold_selection", approach)
            self.assertEqual(
                "maximum category macro-F1 minus ambiguous false-acceptance rate; "
                "ties choose the higher threshold",
                approach["threshold_selection"]["criterion"],
            )
            self.assertAlmostEqual(
                metrics["macro_f1"]
                - metrics["expected_ambiguous"]["false_acceptance_rate"],
                approach["threshold_selection"]["selection_score"],
            )
            self.assertIn(
                "not as an unbiased performance estimate",
                approach["threshold_selection"]["interpretation"],
            )
            f1_only = approach["threshold_selection"][
                "category_macro_f1_only_comparison"
            ]
            self.assertFalse(f1_only["used_for_selection"])
            self.assertLessEqual(f1_only["coverage"], 1.0)
            self.assertEqual(
                {"conflicting", "insufficient"},
                set(metrics["expected_ambiguous"]["by_type"]),
            )

        naive_bayes = report["approaches"]["naive_bayes_candidate"]
        self.assertGreater(
            naive_bayes["threshold_selection"][
                "category_macro_f1_only_comparison"
            ]["ambiguous_false_acceptance_rate"],
            naive_bayes["metrics"]["expected_ambiguous"][
                "false_acceptance_rate"
            ],
        )

    def test_reports_retrieval_and_extraction_outcomes_outside_classification_metrics(
        self,
    ):
        with tempfile.TemporaryDirectory() as output:
            output_dir = Path(output)
            generate_fixtures(output_dir)

            report = evaluate_validation_fixtures(output_dir)

        self.assertIn("retrieval", report["processing_outcomes"])
        self.assertIn("extraction", report["processing_outcomes"])
        self.assertNotIn("processing_outcomes", report["approaches"]["extraction_enabled"])
        retrieval = {
            outcome["scenario"]: outcome["outcome"]
            for outcome in report["processing_outcomes"]["retrieval"]
        }
        self.assertEqual(
            {
                "known_fixture": "success",
                "missing_fixture": "DOCUMENT_NOT_FOUND",
                "invalid_url": "INVALID_DOCUMENT_URL",
                "path_traversal": "INVALID_DOCUMENT_URL",
            },
            retrieval,
        )
        self.assertTrue(
            all(
                outcome["matches_expected"]
                for outcome in report["processing_outcomes"]["extraction"]
            )
        )


if __name__ == "__main__":
    unittest.main()
