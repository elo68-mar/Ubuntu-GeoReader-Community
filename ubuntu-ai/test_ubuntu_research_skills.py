import unittest

from ubuntu_research_skills import (audit_references, decision_checklist,
                                    evidence_gaps, run_review)


class ResearchSkillsTests(unittest.TestCase):
    def setUp(self):
        self.claims = [
            {"text": "A fictional sample is blue.", "status": "supported", "sources": ["W1"]},
            {"text": "A fictional sample is old.", "status": "unverified", "sources": []},
        ]
        self.evidence = [
            {"id": "W1", "url": "https://example.invalid/source", "title": "Synthetic source",
             "excerpt": "Fictional test passage.", "kind": "web"},
            {"id": "W2", "url": "https://example.invalid/unused", "title": "Unused synthetic record",
             "excerpt": "Synthetic excerpt.", "kind": "web"},
        ]

    def test_audit_finds_uncited_claim_and_unused_record_without_judging_truth(self):
        result = audit_references(self.claims, self.evidence)
        self.assertEqual(result["summary"]["unreferenced_evidence_ids"], ["W2"])
        self.assertIn("no_reference_ids", result["claim_checks"][1]["issues"])
        self.assertIn("no factual or semantic verification", result["scope"])

    def test_audit_marks_unknown_and_duplicate_ids_and_bad_url_shape(self):
        claims = [{"text": "synthetic", "sources": ["DUP", "DUP", "NOPE"]}]
        evidence = [
            {"id": "DUP", "url": "javascript:alert(1)", "title": "x", "excerpt": "x"},
            {"id": "DUP", "url": "https://example.invalid/a", "title": "y", "excerpt": "y"},
        ]
        result = audit_references(claims, evidence)
        self.assertIn("duplicate_evidence_id", result["evidence_checks"][0]["issues"])
        self.assertIn("missing_or_malformed_url", result["evidence_checks"][0]["issues"])
        self.assertIn("ambiguous_reference_id", result["claim_checks"][0]["issues"])
        self.assertIn("duplicate_reference_id", result["claim_checks"][0]["issues"])
        self.assertIn("unknown_reference_id", result["claim_checks"][0]["issues"])

    def test_credentials_in_url_rejected_as_reference_shape(self):
        row = {"id": "W1", "url": "https://user:secret@example.invalid/a", "title": "x", "excerpt": "x"}
        result = audit_references([], [row])
        self.assertIn("missing_or_malformed_url", result["evidence_checks"][0]["issues"])

    def test_gaps_are_metadata_only_and_checklist_is_conditional(self):
        gaps = evidence_gaps(self.claims, self.evidence)
        self.assertIn("one_known_reference_record", gaps["claim_gaps"][0]["flags"])
        self.assertIn("no_known_reference", gaps["claim_gaps"][1]["flags"])
        self.assertIn("publication_date_not_recorded", gaps["evidence_gaps"][0]["metadata_gaps"])
        ids = [item["id"] for item in decision_checklist(self.claims, self.evidence)["checklist"]]
        self.assertIn("freshness", ids)
        self.assertIn("single_reference", ids)
        self.assertIn("uncited_claims", ids)
        self.assertIn("unused_records", ids)

    def test_run_review_accepts_only_expected_local_data_shape(self):
        result = run_review({"claims": self.claims, "evidence": self.evidence})
        self.assertEqual(set(result), {"reference_audit", "evidence_gaps", "decision_checklist"})
        with self.assertRaises(ValueError):
            run_review([])
        with self.assertRaises(ValueError):
            audit_references({}, self.evidence)


if __name__ == "__main__":
    unittest.main()
