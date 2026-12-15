"""Integration contracts, not evidence that Qwen makes accurate accessibility judgments."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from altreview import facts, semantic, storage, vision
from altreview.report import html_report


def sample_row():
    return facts.assess({"id": "image_001", "layout_visible": True, "alt": "A dog in a park.",
        "capture_status": "captured", "capture_file": "image_001.png", "capture_partial": False,
        "image_ax": {"available": True, "role": "image", "name": "A dog in a park."},
        "nearby_text": "Meet our rescue dogs.", "markup": '<img alt="A dog in a park.">'})


def suggestion(decision="pass"):
    return {"decision": decision}


class SemanticContracts(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.override = patch.object(storage, "RUNS", Path(self.temp.name))
        self.override.start()
        self.addCleanup(self.override.stop)
        self.path = Path(self.temp.name) / "pixels.png"
        self.path.write_bytes(b"mock model pixels")
        self.row = sample_row()
        self.notes = {"observation": {"scene": "A dog in a park.", "visible_text": [], "limitations": ""},
                      "provenance": {"test_observer": True}, "usage": {}, "elapsed_seconds": 0, "cache_hit": False}
        observer_patch = patch.object(vision, "observe", return_value=self.notes)
        self.observer = observer_patch.start()
        self.addCleanup(observer_patch.stop)

    def test_context_contains_name_and_control_but_no_labels_or_prior_judgments(self):
        self.row.update(control_ref="control_1", control_ax={"available": True, "role": "link", "name": "Adopt a dog"},
                        review={"decision": "issue"}, expected_label="pass", visual_notes={"observation": "prior"},
                        model_assessment={"decision": "pass"})
        evidence, truncated = semantic.context(self.row, self.notes["observation"])
        self.assertEqual(evidence["accessible_image_name"], self.row["alt"])
        self.assertEqual(evidence["enclosing_control"]["name"], "Adopt a dog")
        self.assertEqual(truncated, [])
        self.assertEqual(set(evidence), {"observed_image", "visible_text", "observation_limitations", "surrounding_text", "enclosing_control", "accessible_image_name"})
        self.assertFalse({"review", "expected_label", "visual_notes", "model_assessment", "findings"} & evidence.keys())

    def test_schema_rejects_unexpected_decisions_and_extra_fields(self):
        for value in [suggestion("good"), {}, {**suggestion(), "confidence": 1.0}]:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                semantic.Assessment.model_validate(value)

    def test_cache_changes_with_pixels_name_context_control_and_prompt(self):
        with patch.object(semantic, "_assess_local", return_value=(suggestion(), {"device": "test"})) as model:
            first = semantic.assess(self.path, self.row)
            self.assertFalse(first["cache_hit"])
            self.assertTrue(semantic.assess(self.path, self.row)["cache_hit"])
            self.row["alt"] = "A cat."
            self.row["markup"] = "<img alt='A cat.'>"
            self.assertTrue(semantic.assess(self.path, self.row)["cache_hit"])
            self.row["image_ax"]["name"] = "A cat."
            semantic.assess(self.path, self.row)
            self.row["nearby_text"] = "Updated context"
            semantic.assess(self.path, self.row)
            self.row["control_ref"] = "control_1"
            self.row["control_ax"] = {"available": True, "role": "button", "name": "Buy"}
            semantic.assess(self.path, self.row)
            self.path.write_bytes(b"changed pixels")
            semantic.assess(self.path, self.row)
            with patch.object(semantic, "PROMPT_VERSION", "another-version"):
                semantic.assess(self.path, self.row)
            self.assertEqual(model.call_count, 6)

    def test_human_label_does_not_invalidate_or_enter_model_cache(self):
        with patch.object(semantic, "_assess_local", return_value=(suggestion(), {})) as model:
            semantic.assess(self.path, self.row)
            self.row["review"] = {"decision": "issue"}
            self.assertTrue(semantic.assess(self.path, self.row)["cache_hit"])
            self.assertEqual(model.call_count, 1)

    def test_visual_stage_is_blind_and_changed_observations_invalidate_comparison(self):
        with patch.object(semantic, "_assess_local", return_value=(suggestion(), {})) as model:
            first = semantic.assess(self.path, self.row)
            self.observer.assert_called_once_with(self.path)
            self.assertEqual(first["context"]["observed_image"], "A dog in a park.")
            self.notes["observation"]["scene"] = "A cat on a sofa."
            second = semantic.assess(self.path, self.row)
            self.assertFalse(second["cache_hit"])
            self.assertEqual(model.call_count, 2)

    def test_comparison_stage_has_no_pixels_and_observer_failure_never_becomes_pass(self):
        with patch.object(vision, "_generate_local", return_value=(suggestion(), {})) as generator:
            evidence, _ = semantic.context(self.row, self.notes["observation"])
            semantic._assess_local(self.path, evidence)
            self.assertIsNone(generator.call_args.args[0])
        self.observer.side_effect = RuntimeError("blind observer failed")
        with patch.object(semantic, "_assess_local") as model:
            with self.assertRaises(RuntimeError):
                semantic.assess(self.path, self.row)
            model.assert_not_called()
            self.assertFalse((Path(self.temp.name) / "assessments").exists())

    def test_model_pass_cannot_clear_browser_finding_or_human_decision(self):
        self.row["findings"] = [{"check": "control_name", "summary": "Unnamed link"}]
        self.row["review"] = {"decision": "issue"}
        before = deepcopy(self.row)
        with patch.object(semantic, "_assess_local", return_value=(suggestion(), {})):
            result = semantic.assess(self.path, self.row)
        self.assertEqual(result["assessment"]["decision"], "pass")
        self.assertEqual(result["decision"], "uncertain")
        self.assertTrue(result["human_review_recommended"])
        self.assertEqual(self.row, before)

    def test_missing_evidence_partial_crop_or_truncation_cannot_pass(self):
        variants = [{"image_ax": {"available": False}},
                    {"control_ref": "control_1", "control_ax": {"available": False}},
                    {"capture_partial": True}, {"nearby_text": "x" * 2200}]
        for changes in variants:
            row = {**self.row, **changes}
            with self.subTest(changes=changes), patch.object(semantic, "_assess_local", return_value=(suggestion(), {})):
                result = semantic.assess(self.path, row)
                self.assertEqual(result["decision"], "uncertain")
                self.assertTrue(result["human_review_recommended"])

    def test_issue_and_uncertain_recommend_review_but_pass_is_not_certification(self):
        for decision in ("issue", "uncertain", "pass"):
            with self.subTest(decision=decision), TemporaryDirectory() as tmp, patch.object(storage, "RUNS", Path(tmp)):
                with patch.object(semantic, "_assess_local", return_value=(suggestion(decision), {})):
                    result = semantic.assess(self.path, self.row)
                    self.assertEqual(result["decision"], decision)
                    self.assertEqual(result["human_review_recommended"], decision != "pass")
                    self.assertIn("Experimental", result["notice"])

    def test_invalid_or_failed_model_call_is_not_cached_and_never_uses_paid_provider(self):
        for response in [RuntimeError("model unavailable"), ({"decision": "invalid"}, {})]:
            with patch.object(vision, "_observe_openai") as paid:
                with patch.object(semantic, "_assess_local", side_effect=response if isinstance(response, Exception) else None,
                                  return_value=response if not isinstance(response, Exception) else None):
                    with self.assertRaises((RuntimeError, ValidationError)):
                        semantic.assess(self.path, self.row)
                paid.assert_not_called()
                self.assertFalse((Path(self.temp.name) / "assessments").exists())

    def test_uncaptured_image_is_rejected_before_model_call(self):
        with patch.object(semantic, "_assess_local") as model:
            with self.assertRaises(ValueError):
                semantic.assess(self.path, {**self.row, "capture_status": "hidden"})
            model.assert_not_called()

    def test_batch_includes_named_and_flagged_images_checkpoints_and_survives_error(self):
        run = storage.new_run("demo://test", 4)
        rows = [dict(self.row, id=f"image_{i:03}", nearby_text=f"Context for example {i}") for i in range(1, 5)]
        rows[1]["findings"] = [{"check": "image_name", "summary": "Missing name"}]
        rows[2]["capture_status"] = "hidden"
        rows[3]["model_assessment"] = {"decision": "pass"}
        run["images"] = rows
        path = storage.image_path(run, rows[0]); path.parent.mkdir(parents=True); path.write_bytes(b"pixels")
        with patch.object(semantic, "_assess_local", side_effect=[(suggestion(), {}), (suggestion("issue"), {}), RuntimeError("failed")]) as model:
            semantic.assess_run(run)
            self.assertEqual(model.call_count, 3)
        self.assertEqual(rows[0]["model_assessment"]["decision"], "pass")
        self.assertEqual(rows[1]["model_assessment"]["decision"], "issue")
        self.assertNotIn("model_assessment", rows[2])
        self.assertNotIn("model_assessment", rows[3])
        self.assertEqual(rows[3]["model_assessment_error"], "failed")
        saved = storage.load(storage.run_directory(run) / "scan.json")
        self.assertEqual(saved["images"][3]["model_assessment_error"], "failed")

    def test_report_keeps_and_escapes_model_browser_and_human_results(self):
        run = storage.new_run("demo://test", 1)
        run["images"] = [self.row]
        value = suggestion("issue")
        self.notes["observation"]["scene"] = "<script>bad()</script>"
        with patch.object(semantic, "_assess_local", return_value=(value, {})):
            self.row["model_assessment"] = semantic.assess(self.path, self.row)
        self.row["review"] = {"decision": "pass"}
        report = html_report(run)
        self.assertIn("Experimental content suggestion: issue", report)
        self.assertIn("Reviewer decision: <b>pass</b>", report)
        self.assertIn("&lt;script&gt;", report)
        self.assertNotIn("<script>", report)
        self.assertEqual(facts.summary(run)["model_issue"], 1)
        self.assertIn("Decision-only comparison", report)
        # Existing saved assessments used a different output schema.
        self.row["model_assessment"]["assessment"]["reason"] = "Old explanation"
        self.assertIn("Earlier explanation-based assessment: Old explanation", html_report(run))


if __name__ == "__main__":
    unittest.main()
