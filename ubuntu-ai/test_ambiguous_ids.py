import unittest
from ubuntu_research_skills import audit_references, evidence_gaps

class AmbiguousReferenceTests(unittest.TestCase):
    def test_duplicate_evidence_id_is_not_counted_as_known(self):
        claims = [{'text':'Synthetic claim','status':'supported','sources':['W1']}]
        evidence = [{'id':'W1','url':'https://example.org/a','title':'a','excerpt':'x'}, {'id':'W1','url':'https://example.org/b','title':'b','excerpt':'y'}]
        audit = audit_references(claims, evidence)
        self.assertIn('ambiguous_reference_id', audit['claim_checks'][0]['issues'])
        self.assertEqual([], audit['claim_checks'][0]['known_reference_ids'])
        gap = evidence_gaps(claims, evidence)['claim_gaps'][0]
        self.assertEqual(0, gap['known_reference_count'])
        self.assertIn('no_known_reference', gap['flags'])
