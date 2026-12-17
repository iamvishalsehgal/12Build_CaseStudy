import tempfile
import unittest
from pathlib import Path

from document_classifier.evaluation import evaluate_validation_fixtures
from document_classifier.fixture_generation import generate_fixtures


class ValidationEvaluationTest(unittest.TestCase):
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
            self.assertEqual(14, report["fixture_count"])

    def test_reports_abstentions_in_category_metrics_and_expected_ambiguity_separately(
        self,
    ):
        with tempfile.TemporaryDirectory() as output:
            output_dir = Path(output)
            generate_fixtures(output_dir)

            report = evaluate_validation_fixtures(output_dir)

        for approach in report["approaches"].values():
            metrics = approach["metrics"]
            matrix = metrics["confusion_matrix"]
            self.assertEqual(6, len(matrix["actual_labels"]))
            self.assertEqual(
                [*matrix["actual_labels"], "ambiguous"],
                matrix["predicted_labels"],
            )
            self.assertEqual(12, sum(sum(row) for row in matrix["counts"]))
            self.assertEqual(2, metrics["expected_ambiguous"]["count"])
            self.assertIn("macro_f1", metrics)
            self.assertEqual(set(matrix["actual_labels"]), set(metrics["per_category"]))
            classified_category_predictions = sum(
                sum(row[:-1]) for row in matrix["counts"]
            )
            expected_coverage = classified_category_predictions / 12
            self.assertEqual(expected_coverage, metrics["coverage"])
            self.assertLessEqual(metrics["coverage"], 1.0)
            self.assertIn("threshold_selection", approach)
            self.assertEqual(
                "maximum category macro-F1; ties choose the higher threshold",
                approach["threshold_selection"]["criterion"],
            )
            self.assertIn(
                "used for threshold selection, not an unbiased performance estimate",
                approach["threshold_selection"]["interpretation"],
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
