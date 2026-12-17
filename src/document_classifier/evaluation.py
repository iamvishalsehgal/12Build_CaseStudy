import argparse
import json
import sys
from pathlib import Path

from document_classifier.classification import RulesDocumentClassifier
from document_classifier.errors import ProcessingError
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.models import DocumentMetadata
from document_classifier.retrieval import FixtureDocumentRetriever


CATEGORIES = (
    "quote",
    "drawing",
    "specification",
    "bill_of_quantities",
    "contract",
    "other",
)
_AMBIGUOUS = "ambiguous"
_THRESHOLD_CRITERION = (
    "maximum category macro-F1; ties choose the higher threshold"
)


def evaluate_validation_fixtures(fixture_dir):
    fixture_dir = Path(fixture_dir)
    manifest = json.loads((fixture_dir / "manifest.json").read_text())
    validation_records = [
        record
        for record in manifest["classification"]
        if record["split"] == "validation"
    ]
    if not validation_records:
        raise ValueError("The fixture manifest contains no validation records")

    approaches = {}
    for approach in ("filename_only", "extraction_enabled"):
        predictions = _predict(validation_records, fixture_dir, approach)
        threshold, selection_metrics = _select_threshold(
            validation_records, predictions
        )
        tuned_predictions = [
            _apply_threshold(prediction, threshold) for prediction in predictions
        ]
        approaches[approach] = {
            "threshold_selection": {
                "criterion": _THRESHOLD_CRITERION,
                "threshold": threshold,
                "validation_macro_f1": selection_metrics["macro_f1"],
                "interpretation": (
                    "This validation macro-F1 was used for threshold selection, "
                    "not an unbiased performance estimate."
                ),
            },
            "metrics": _classification_metrics(
                validation_records, tuned_predictions
            ),
        }

    return {
        "evaluation_split": "validation",
        "evaluation_purpose": "model_selection",
        "evidence_type": "synthetic-fixtures",
        "limitation": (
            "These synthetic-fixture results do not establish production reliability."
        ),
        "final_test_used": False,
        "fixture_count": len(validation_records),
        "approaches": approaches,
        "processing_outcomes": _processing_outcomes(fixture_dir, manifest),
    }


def _predict(records, fixture_dir, approach):
    classifier = RulesDocumentClassifier()
    predictions = []
    for record in records:
        text = (
            (fixture_dir / record["path"]).read_text()
            if approach == "extraction_enabled"
            else ""
        )
        status, category, confidence = classifier.classify(
            text,
            DocumentMetadata(file_name=record["file_name"]),
        )
        predictions.append(
            {"status": status, "category": category, "confidence": confidence}
        )
    return predictions


def _select_threshold(records, predictions):
    category_indexes = [
        index
        for index, record in enumerate(records)
        if record["status"] == "classified" and record["category"] in CATEGORIES
    ]
    if not category_indexes:
        raise ValueError("Validation data contains no classified category examples")

    thresholds = {0.0, 1.0}
    for index in category_indexes:
        confidence = predictions[index]["confidence"]
        if confidence is not None:
            thresholds.add(float(confidence))

    candidates = []
    for threshold in sorted(thresholds):
        candidate_predictions = [
            _apply_threshold(prediction, threshold) for prediction in predictions
        ]
        metrics = _classification_metrics(records, candidate_predictions)
        candidates.append((metrics["macro_f1"], threshold, metrics))
    _, threshold, metrics = max(candidates, key=lambda item: (item[0], item[1]))
    return threshold, metrics


def _apply_threshold(prediction, threshold):
    if (
        prediction["status"] == "classified"
        and prediction["confidence"] is not None
        and prediction["confidence"] < threshold
    ):
        return {
            "status": _AMBIGUOUS,
            "category": None,
            "confidence": prediction["confidence"],
        }
    return prediction


def _classification_metrics(records, predictions):
    category_records = [
        (record, prediction)
        for record, prediction in zip(records, predictions)
        if record["status"] == "classified" and record["category"] in CATEGORIES
    ]
    matrix_labels = [*CATEGORIES, _AMBIGUOUS]
    matrix = [[0 for _ in matrix_labels] for _ in CATEGORIES]
    true_counts = dict.fromkeys(CATEGORIES, 0)
    predicted_counts = dict.fromkeys(CATEGORIES, 0)
    true_positive_counts = dict.fromkeys(CATEGORIES, 0)

    for record, prediction in category_records:
        actual = record["category"]
        predicted = prediction["category"]
        if prediction["status"] != "classified" or predicted not in CATEGORIES:
            predicted = _AMBIGUOUS
        matrix[CATEGORIES.index(actual)][matrix_labels.index(predicted)] += 1
        true_counts[actual] += 1
        if predicted in CATEGORIES:
            predicted_counts[predicted] += 1
            if predicted == actual:
                true_positive_counts[actual] += 1

    per_category = {}
    f1_scores = []
    for category in CATEGORIES:
        true_positive = true_positive_counts[category]
        precision = (
            true_positive / predicted_counts[category]
            if predicted_counts[category]
            else 0.0
        )
        recall = (
            true_positive / true_counts[category] if true_counts[category] else 0.0
        )
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )
        per_category[category] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }
        f1_scores.append(f1)

    expected_ambiguous = [
        prediction
        for record, prediction in zip(records, predictions)
        if record["status"] == _AMBIGUOUS
    ]
    correctly_abstained = sum(
        prediction["status"] != "classified"
        or prediction["category"] not in CATEGORIES
        for prediction in expected_ambiguous
    )
    ambiguous_predictions = sum(
        prediction["status"] != "classified"
        or prediction["category"] not in CATEGORIES
        for prediction in predictions
    )
    classified_predictions = len(predictions) - ambiguous_predictions
    classified_category_predictions = sum(
        1
        for _, prediction in category_records
        if prediction["status"] == "classified"
        and prediction["category"] in CATEGORIES
    )
    category_count = len(category_records)
    prediction_count = len(predictions)

    return {
        "category_fixture_count": category_count,
        "macro_f1": sum(f1_scores) / len(f1_scores),
        "per_category": per_category,
        "confusion_matrix": {
            "actual_labels": list(CATEGORIES),
            "predicted_labels": matrix_labels,
            "counts": matrix,
        },
        "coverage": (
            classified_category_predictions / category_count
            if category_count
            else 0.0
        ),
        "ambiguous_rate": (
            ambiguous_predictions / prediction_count if prediction_count else 0.0
        ),
        "automatic_classification_rate": (
            classified_predictions / prediction_count if prediction_count else 0.0
        ),
        "expected_ambiguous": {
            "count": len(expected_ambiguous),
            "correctly_abstained": correctly_abstained,
            "incorrectly_classified": len(expected_ambiguous) - correctly_abstained,
            "correct_abstention_rate": (
                correctly_abstained / len(expected_ambiguous)
                if expected_ambiguous
                else 0.0
            ),
        },
    }


def _processing_outcomes(fixture_dir, manifest):
    pdf_records = manifest.get("pdf_fixtures", [])
    fixture_bytes = {
        Path(record["path"]).name: (fixture_dir / record["path"]).read_bytes()
        for record in pdf_records
    }
    retriever = FixtureDocumentRetriever(fixture_bytes)
    retrieval_outcomes = []
    for scenario, url in (
        ("known_fixture", "mock://fixtures/valid.pdf"),
        ("missing_fixture", "mock://fixtures/missing.pdf"),
        ("invalid_url", "https://example.com/document.pdf"),
        ("path_traversal", "mock://fixtures/%2e%2e/missing.pdf"),
    ):
        try:
            retriever.retrieve(url)
            outcome = "success"
        except ProcessingError as error:
            outcome = error.code
        retrieval_outcomes.append({"scenario": scenario, "outcome": outcome})

    extractor = PypdfTextExtractor()
    extraction_outcomes = []
    for record in pdf_records:
        content = (fixture_dir / record["path"]).read_bytes()
        try:
            text = extractor.extract(content, record["mime_type"])
            outcome = "success"
            matches_expected = (
                "expected_extraction" not in record
                or text.strip() == record["expected_extraction"].strip()
            )
        except ProcessingError as error:
            outcome = error.code
            matches_expected = outcome == record.get("expected_error_code")
        extraction_outcomes.append(
            {
                "scenario": record["scenario"],
                "outcome": outcome,
                "matches_expected": matches_expected,
            }
        )
    return {
        "retrieval": retrieval_outcomes,
        "extraction": extraction_outcomes,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Evaluate classifier baselines using validation fixtures only."
    )
    parser.add_argument("fixture_dir", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args(argv)
    report = evaluate_validation_fixtures(arguments.fixture_dir)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if arguments.output:
        arguments.output.write_text(rendered)
    else:
        sys.stdout.write(rendered)


if __name__ == "__main__":
    main()
