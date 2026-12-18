import argparse
import hashlib
import json
import sys
from pathlib import Path

from document_classifier.classification import RulesDocumentClassifier
from document_classifier.errors import ProcessingError
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.models import DocumentMetadata
from document_classifier.naive_bayes import MultinomialNaiveBayesClassifier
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
SELECTED_RULES_THRESHOLD = 0.6000000000000001
_THRESHOLD_CRITERION = (
    "maximum category macro-F1 minus ambiguous false-acceptance rate; "
    "ties choose the higher threshold"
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

    training_records = [
        record
        for record in manifest["classification"]
        if record["split"] == "training"
        and record["status"] == "classified"
        and record["category"] in CATEGORIES
    ]
    training_examples = [
        ((fixture_dir / record["path"]).read_text(), record["category"])
        for record in training_records
    ]
    naive_bayes = MultinomialNaiveBayesClassifier(training_examples)
    approach_classifiers = {
        "filename_only": (RulesDocumentClassifier(), False),
        "extraction_enabled": (RulesDocumentClassifier(), True),
        "naive_bayes_candidate": (naive_bayes, True),
    }

    approaches = {}
    for approach, (classifier, use_text) in approach_classifiers.items():
        predictions = _predict(
            validation_records, fixture_dir, classifier, use_text
        )
        threshold, selection_metrics, macro_f1_only = _select_threshold(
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
                "false_acceptance_rate": selection_metrics[
                    "expected_ambiguous"
                ]["false_acceptance_rate"],
                "selection_score": selection_metrics["selection_score"],
                "interpretation": (
                    "Validation macro-F1 and false-acceptance rate were used "
                    "for threshold selection, not as an unbiased performance "
                    "estimate."
                ),
                "category_macro_f1_only_comparison": _threshold_summary(
                    macro_f1_only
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
        "training_category_fixture_count": len(training_examples),
        "approaches": approaches,
        "processing_outcomes": _processing_outcomes(fixture_dir, manifest),
    }


def evaluate_final_test_fixtures(fixture_dir):
    fixture_dir = Path(fixture_dir)
    manifest = json.loads((fixture_dir / "manifest.json").read_text())
    final_test_records = [
        record
        for record in manifest["classification"]
        if record["split"] == "final_test"
    ]
    if not final_test_records:
        raise ValueError("The fixture manifest contains no final-test records")

    predictions = _predict(
        final_test_records,
        fixture_dir,
        RulesDocumentClassifier(),
        use_text=True,
    )
    predictions = [
        _apply_threshold(prediction, SELECTED_RULES_THRESHOLD)
        for prediction in predictions
    ]
    metrics = _classification_metrics(final_test_records, predictions)
    metrics.pop("selection_score")

    return {
        "evaluation_split": "final_test",
        "evaluation_purpose": "locked_final_evaluation",
        "evaluation_count": metrics["category_fixture_count"],
        "manifest_sha256": hashlib.sha256(
            (fixture_dir / "manifest.json").read_bytes()
        ).hexdigest(),
        "evidence_type": "synthetic-fixtures",
        "limitation": (
            "These synthetic-fixture results do not establish production reliability."
        ),
        "selected_approach": "extraction_enabled_rules",
        "threshold": SELECTED_RULES_THRESHOLD,
        "threshold_source_split": "validation",
        "final_test_used": True,
        "fixture_count": len(final_test_records),
        "metrics": metrics,
        "processing_outcomes": _processing_outcomes(fixture_dir, manifest),
    }


def _predict(records, fixture_dir, classifier, use_text):
    predictions = []
    for record in records:
        text = (
            (fixture_dir / record["path"]).read_text()
            if use_text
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
    if not any(
        record["status"] == "classified" and record["category"] in CATEGORIES
        for record in records
    ):
        raise ValueError("Validation data contains no classified category examples")

    thresholds = {0.0, 1.0}
    for prediction in predictions:
        confidence = prediction["confidence"]
        if confidence is not None:
            thresholds.add(float(confidence))

    candidates = []
    for threshold in sorted(thresholds):
        candidate_predictions = [
            _apply_threshold(prediction, threshold) for prediction in predictions
        ]
        metrics = _classification_metrics(records, candidate_predictions)
        candidates.append((metrics["selection_score"], threshold, metrics))
    _, threshold, metrics = max(candidates, key=lambda item: (item[0], item[1]))
    macro_f1_only = max(
        (candidate[2]["macro_f1"], candidate[1], candidate[2])
        for candidate in candidates
    )
    return threshold, metrics, macro_f1_only


def _threshold_summary(candidate):
    _, threshold, metrics = candidate
    return {
        "threshold": threshold,
        "macro_f1": metrics["macro_f1"],
        "coverage": metrics["coverage"],
        "ambiguous_false_acceptance_rate": metrics["expected_ambiguous"][
            "false_acceptance_rate"
        ],
        "ambiguous_false_acceptance_by_type": metrics["expected_ambiguous"][
            "by_type"
        ],
        "selection_score": metrics["selection_score"],
        "used_for_selection": False,
    }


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
        (record, prediction)
        for record, prediction in zip(records, predictions)
        if record["status"] == _AMBIGUOUS
    ]
    correctly_abstained = sum(
        prediction["status"] != "classified"
        or prediction["category"] not in CATEGORIES
        for _, prediction in expected_ambiguous
    )
    false_acceptances = [
        (record, prediction)
        for record, prediction in expected_ambiguous
        if prediction["status"] == "classified"
        and prediction["category"] in CATEGORIES
    ]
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
    false_acceptance_rate = (
        len(false_acceptances) / len(expected_ambiguous)
        if expected_ambiguous
        else 0.0
    )
    macro_f1 = sum(f1_scores) / len(f1_scores)
    ambiguity_by_type = {}
    for record, prediction in expected_ambiguous:
        ambiguity_type = record.get("ambiguity_type", "unspecified")
        outcome = ambiguity_by_type.setdefault(
            ambiguity_type,
            {"count": 0, "false_acceptances": 0, "false_acceptance_rate": 0.0},
        )
        outcome["count"] += 1
        if prediction["status"] == "classified" and prediction["category"] in CATEGORIES:
            outcome["false_acceptances"] += 1
    for outcome in ambiguity_by_type.values():
        outcome["false_acceptance_rate"] = (
            outcome["false_acceptances"] / outcome["count"]
        )

    category_errors = []
    for record, prediction in category_records:
        predicted = (
            prediction["category"]
            if prediction["status"] == "classified"
            and prediction["category"] in CATEGORIES
            else _AMBIGUOUS
        )
        if predicted != record["category"]:
            category_errors.append(
                {
                    "fixture_id": record["fixture_id"],
                    "expected": record["category"],
                    "predicted": predicted,
                }
            )

    return {
        "category_fixture_count": category_count,
        "macro_f1": macro_f1,
        "selection_score": macro_f1 - false_acceptance_rate,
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
            "false_acceptances": len(false_acceptances),
            "false_acceptance_rate": false_acceptance_rate,
            "correct_abstention_rate": (
                correctly_abstained / len(expected_ambiguous)
                if expected_ambiguous
                else 0.0
            ),
            "by_type": ambiguity_by_type,
            "false_acceptance_cases": [
                {
                    "fixture_id": record["fixture_id"],
                    "ambiguity_type": record.get("ambiguity_type", "unspecified"),
                    "predicted_category": prediction["category"],
                    "confidence": prediction["confidence"],
                }
                for record, prediction in false_acceptances
            ],
        },
        "category_errors": category_errors,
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
        description="Evaluate classifier baselines on validation or final-test fixtures."
    )
    parser.add_argument("fixture_dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--final-test",
        action="store_true",
        help="Run the locked final evaluation once; do not tune from its results.",
    )
    arguments = parser.parse_args(argv)
    evaluator = (
        evaluate_final_test_fixtures
        if arguments.final_test
        else evaluate_validation_fixtures
    )
    report = evaluator(arguments.fixture_dir)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if arguments.output:
        arguments.output.write_text(rendered)
    else:
        sys.stdout.write(rendered)


if __name__ == "__main__":
    main()
