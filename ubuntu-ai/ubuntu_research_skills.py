"""Offline deterministic review helpers; public compatibility facade."""
import json
import sys
from ubuntu_research_review_common import _records, _safe_reference_url
from ubuntu_research_audits import (provenance_review, claim_status_review,
                                    audit_references, evidence_gaps)


def reference_audit(claims, evidence):
    """Compatibility alias for the existing audit_references helper."""
    return audit_references(claims, evidence)

def decision_checklist(claims, evidence):
    """Build a deterministic, human-facing checklist; never return a decision."""
    gaps = evidence_gaps(claims, evidence)
    checklist = [
        {"id": "scope", "prompt": "State the decision, decision owner, geography, time horizon, and assumptions."},
        {"id": "trace", "prompt": "Open each cited original source and inspect the surrounding context, definitions, and methods."},
        {"id": "claim_fit", "prompt": "For each material claim, decide whether the cited passage actually supports its exact wording and scope."},
        {"id": "alternatives", "prompt": "Look for material evidence or interpretations that could change the decision; record unresolved disagreements."},
        {"id": "limits", "prompt": "Record what remains unknown, what was not searched, and what would change the decision."},
        {"id": "human_signoff", "prompt": "Have the accountable human reviewer document the decision and rationale; this tool provides no recommendation."},
    ]
    if any("one_known_reference_record" in c["flags"] for c in gaps["claim_gaps"]):
        checklist.insert(3, {"id": "single_reference", "prompt": "For claims with one known cited record, seek independent corroboration or explicitly record that none was located."})
    if any("publication_date_not_recorded" in e["metadata_gaps"] for e in gaps["evidence_gaps"]):
        checklist.insert(2, {"id": "freshness", "prompt": "Record source publication/update dates and decide whether each is current enough for this question."})
    if gaps["unreferenced_evidence_ids"]:
        checklist.insert(3, {"id": "unused_records", "prompt": "Review evidence records not linked to a claim; either connect them after human review or explain why they were not used."})
    if any("no_known_reference" in c["flags"] for c in gaps["claim_gaps"]):
        checklist.insert(3, {"id": "uncited_claims", "prompt": "Locate and review references for claims with no known citation, or keep them explicitly unresolved."})
    provenance = gaps["provenance_review"]
    if any("query_may_contain_sensitive_parameter" in row["issues"] or
           "url_fragment_present_not_reviewed" in row["issues"]
           for row in provenance["evidence_checks"]):
        checklist.insert(2, {"id": "url_privacy", "prompt": "Review query/fragment-bearing URLs locally; redact sensitive values before sharing logs or reports. This tool does not disclose query values in its findings."})
    if any(row["metadata_gaps"] for row in provenance["evidence_checks"]):
        checklist.insert(2, {"id": "provenance_metadata", "prompt": "Record source author/type, publication date, and when/how the source was retrieved where available; missing fields do not imply a source is invalid."})
    if provenance["same_hostname_groups"] or provenance["exact_duplicate_url_groups"]:
        checklist.insert(3, {"id": "source_diversity", "prompt": "Check whether repeated hostnames or exact URLs represent distinct underlying sources; host differences alone do not establish independence."})
    return {"scope": "human review prompts only; not a factual audit, source rating, or decision",
            "checklist": checklist}

def run_review(payload):
    """Convenience entry point for a JSON object with claims and evidence arrays."""
    if not isinstance(payload, dict):
        raise ValueError("input must be a JSON object")
    claims = payload.get("claims", [])
    evidence = payload.get("evidence", [])
    return {"reference_audit": audit_references(claims, evidence),
            "evidence_gaps": evidence_gaps(claims, evidence),
            "decision_checklist": decision_checklist(claims, evidence)}

def main():
    try:
        payload = json.load(sys.stdin)
        print(json.dumps(run_review(payload), ensure_ascii=True, indent=2))
        return 0
    except (ValueError, json.JSONDecodeError) as exc:
        print("Input error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
