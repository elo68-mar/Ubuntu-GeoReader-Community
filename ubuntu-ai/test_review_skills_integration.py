"""Offline CLI-to-review-skills integration tests with synthetic provider payloads."""
import contextlib
import io
import json
import os
import unittest
from unittest.mock import patch

import ubuntu_ai as u


def synthetic_web_response():
    return {
        "stop_reason": "end_turn",
        "content": [
            {"type": "server_tool_use", "id": "synthetic_search", "name": "web_search",
             "input": {"query": "fictional sample"}},
            {"type": "web_search_tool_result", "tool_use_id": "synthetic_search", "content": [
                {"type": "web_search_result", "url": "https://example.invalid/synthetic",
                 "title": "Fictional test source"}]},
            {"type": "text", "text": "Synthetic passage only.", "citations": [
                {"type": "web_search_result_location", "url": "https://example.invalid/synthetic",
                 "title": "Fictional test source", "cited_text": "Synthetic test text: the sample is turquoise."}]},
        ],
    }


def synthetic_synthesis_response():
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps({
        "claims": [{"text": "The fictional sample is turquoise.", "status": "supported", "sources": ["W1"]}]
    })}]}


class ReviewSkillsIntegrationTests(unittest.TestCase):
    def test_cli_emits_offline_review_from_actual_claim_and_evidence_shapes(self):
        responses = [synthetic_web_response(), synthetic_synthesis_response()]
        requests = []

        def fake_http_json(url, payload=None, headers=None, **kwargs):
            requests.append((url, payload, kwargs))
            return responses.pop(0)

        output = io.StringIO()
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "synthetic-only-test-marker"}, clear=True), \
             patch.object(u, "http_json", side_effect=fake_http_json), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            result = u.main(["What color is the fictional sample?", "--allow-external", "--review-skills"])

        self.assertEqual(result, 0)
        self.assertEqual(len(requests), 2)
        self.assertEqual(responses, [])
        self.assertEqual(requests[0][0], u.API)
        self.assertEqual(requests[1][0], u.API)
        rendered = output.getvalue()
        marker = "Offline research-review skills (record structure and human prompts only; no factual verification):\n"
        self.assertIn(marker, rendered)
        self.assertIn("Model-labelled supported claims", rendered)
        serialized_review = rendered.split(marker, 1)[1].split("\nCitations are provider-returned URLs", 1)[0]
        review = json.loads(serialized_review)

        audit = review["reference_audit"]
        self.assertEqual(audit["summary"]["claim_records"], 1)
        self.assertEqual(audit["summary"]["evidence_records"], 1)
        self.assertEqual(audit["summary"]["issue_count"], 0)
        self.assertEqual(audit["scope"], "reference structure only; no factual or semantic verification")
        self.assertEqual(review["evidence_gaps"]["claim_gaps"][0]["known_reference_count"], 1)
        self.assertIn("publication_date_not_recorded", review["evidence_gaps"]["evidence_gaps"][0]["metadata_gaps"])
        checklist_ids = [item["id"] for item in review["decision_checklist"]["checklist"]]
        self.assertIn("trace", checklist_ids)
        self.assertIn("freshness", checklist_ids)

    def test_review_output_is_opt_in(self):
        evidence = [{"id": "W1", "url": "https://example.invalid/source", "title": "Synthetic",
                     "excerpt": "Synthetic text only.", "kind": "web"}]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            u.render([], evidence, 0)
        self.assertNotIn("Offline research-review skills", output.getvalue())


if __name__ == "__main__":
    unittest.main()
