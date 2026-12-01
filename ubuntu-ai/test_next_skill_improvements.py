"""Offline tests for staged evidence-transparency additions; synthetic inputs only."""
import contextlib
import io
import json
import unittest

import ubuntu_ai
from ubuntu_research_skills import (
    audit_references,
    claim_status_review,
    decision_checklist,
    provenance_review,
    reference_audit,
    run_review,
)


class EvidenceTransparencyTests(unittest.TestCase):
    def test_query_risk_is_flagged_without_echoing_values(self):
        marker = "synthetic-secret-value-DO-NOT-PRINT"
        evidence = [{
            "id": "E1",
            "url": "https://research.example/path?access_token=" + marker + "&page=2#frag-secret",
            "title": "Synthetic record", "excerpt": "Synthetic excerpt", "kind": "web",
        }]
        review = run_review({"claims": [], "evidence": evidence})
        provenance = review["evidence_gaps"]["provenance_review"]
        self.assertIn("query_may_contain_sensitive_parameter", provenance["evidence_checks"][0]["issues"])
        self.assertIn("url_fragment_present_not_reviewed", provenance["evidence_checks"][0]["issues"])
        serialized = json.dumps(review)
        self.assertNotIn(marker, serialized)
        self.assertNotIn("access_token", serialized)
        checklist = [x["id"] for x in review["decision_checklist"]["checklist"]]
        self.assertIn("url_privacy", checklist)
        rendered = ubuntu_ai.display_reference_url(evidence[0]["url"])
        self.assertNotIn(marker, rendered)
        self.assertNotIn("access_token", rendered)
        self.assertIn("query omitted", rendered)
        self.assertIn("fragment omitted", rendered)
        terminal = io.StringIO()
        with contextlib.redirect_stdout(terminal):
            ubuntu_ai.render([{"text": "Synthetic claim.", "status": "supported", "sources": ["E1"]}],
                             evidence, 0)
        self.assertNotIn(marker, terminal.getvalue())
        self.assertNotIn("access_token", terminal.getvalue())
        self.assertIn("query omitted", terminal.getvalue())

    def test_exact_host_and_duplicate_url_are_descriptive_not_independence_claims(self):
        evidence = [
            {"id": "A", "url": "https://sub.example.invalid/a", "kind": "web"},
            {"id": "B", "url": "https://sub.example.invalid/a", "kind": "web"},
            {"id": "C", "url": "https://other.example.invalid/a", "kind": "web"},
        ]
        result = provenance_review(evidence)
        self.assertEqual(result["same_hostname_groups"][0]["host"], "sub.example.invalid")
        self.assertEqual(len(result["same_hostname_groups"]), 1)
        self.assertEqual(len(result["exact_duplicate_url_groups"]), 1)
        self.assertIn("not proof of independence", result["scope"])
        prompts = [x["id"] for x in decision_checklist([], evidence)["checklist"]]
        self.assertIn("source_diversity", prompts)

    def test_missing_provenance_fields_are_gaps_not_invalidity(self):
        result = provenance_review([{"id": "M", "url": "https://example.invalid/"}])
        gaps = result["evidence_checks"][0]["metadata_gaps"]
        self.assertIn("publication_date_not_recorded", gaps)
        self.assertIn("author_not_recorded", gaps)
        self.assertIn("retrieval_time_not_recorded", gaps)
        self.assertIn("source_type_not_recorded", gaps)
        self.assertIn("no source or claim is verified", result["scope"])

    def test_status_labels_are_explicitly_not_verified(self):
        result = claim_status_review([
            {"status": "supported"}, {"status": "unverified"}, {"text": "synthetic"},
        ])
        self.assertIsNone(result["claim_checks"][0]["issue"])
        self.assertIsNone(result["claim_checks"][1]["issue"])
        self.assertEqual(result["claim_checks"][2]["issue"], "status_missing_or_unrecognized")
        self.assertIn("does not test whether evidence supports it", result["claim_checks"][0]["note"])

    def test_legacy_entry_points_remain_available(self):
        claims, evidence = [], []
        self.assertEqual(reference_audit(claims, evidence), audit_references(claims, evidence))
        self.assertEqual(set(run_review({"claims": claims, "evidence": evidence})),
                         {"reference_audit", "evidence_gaps", "decision_checklist"})


if __name__ == "__main__":
    unittest.main()
