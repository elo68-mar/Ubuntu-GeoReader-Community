"""Deterministic record audits; no factual/source verification."""
from urllib.parse import parse_qsl, urlsplit
from ubuntu_research_review_common import _records, _safe_reference_url, _SENSITIVE_QUERY_KEY

def provenance_review(evidence):
    """Flag local URL/metadata cues; do not rate sources or verify claims."""
    evidence = _records(evidence, "evidence")
    by_host, by_url = {}, {}
    checks = []
    for index, item in enumerate(evidence, 1):
        item = item if isinstance(item, dict) else {}
        source_id = item.get("id") if isinstance(item.get("id"), str) else None
        url = item.get("url")
        issues, gaps, parsed = [], [], None
        if _safe_reference_url(url):
            try:
                parsed = urlsplit(url)
            except ValueError:
                parsed = None
        if parsed is not None:
            host = (parsed.hostname or "").lower()
            if host:
                by_host.setdefault(host, []).append({"evidence_index": index, "id": source_id})
            # Compare internally; never return the URL or query values.
            try:
                port = parsed.port
            except ValueError:
                port = None
            exact_key = (parsed.scheme.lower(), host, port, parsed.path, parsed.query)
            by_url.setdefault(exact_key, []).append({"evidence_index": index, "id": source_id})
            if any(_SENSITIVE_QUERY_KEY.search(key)
                   for key, _ in parse_qsl(parsed.query, keep_blank_values=True)):
                issues.append("query_may_contain_sensitive_parameter")
            if parsed.fragment:
                issues.append("url_fragment_present_not_reviewed")
        for field, issue in (("published_date", "publication_date_not_recorded"),
                             ("author", "author_not_recorded"),
                             ("retrieved_at", "retrieval_time_not_recorded"),
                             ("kind", "source_type_not_recorded")):
            if not isinstance(item.get(field), str) or not item.get(field, "").strip():
                gaps.append(issue)
        checks.append({"evidence_index": index, "id": source_id,
                       "issues": issues, "metadata_gaps": gaps})
    return {
        "scope": ("local URL and metadata cues only; same hostname is not proof of a shared owner, "
                  "different hostnames are not proof of independence, and no source or claim is verified"),
        "evidence_checks": checks,
        "same_hostname_groups": [
            {"host": host, "records": rows}
            for host, rows in sorted(by_host.items()) if len(rows) > 1
        ],
        "exact_duplicate_url_groups": [
            {"records": rows} for rows in by_url.values() if len(rows) > 1
        ],
    }

def claim_status_review(claims):
    """Expose claim labels as metadata, not findings of truth."""
    claims = _records(claims, "claims")
    valid = {"supported", "disputed", "unverified"}
    rows = []
    for index, item in enumerate(claims, 1):
        item = item if isinstance(item, dict) else {}
        status = item.get("status")
        recognized = isinstance(status, str) and status in valid
        rows.append({
            "claim_index": index,
            "recorded_status": status if isinstance(status, str) else None,
            "issue": None if recognized else "status_missing_or_unrecognized",
            "note": "recorded label only; this offline tool does not test whether evidence supports it",
        })
    return {"scope": "claim labels are descriptive metadata, not independently verified",
            "claim_checks": rows}

def audit_references(claims, evidence):
    """Return deterministic reference-integrity findings, without judging claims."""
    claims = _records(claims, "claims")
    evidence = _records(evidence, "evidence")
    evidence_checks = []
    id_counts = {}
    for index, item in enumerate(evidence, 1):
        item = item if isinstance(item, dict) else {}
        source_id = item.get("id")
        valid_id = isinstance(source_id, str) and bool(source_id.strip())
        if valid_id:
            id_counts[source_id] = id_counts.get(source_id, 0) + 1
        issues = []
        if not valid_id:
            issues.append("missing_or_invalid_id")
        if not _safe_reference_url(item.get("url")):
            issues.append("missing_or_malformed_url")
        if not isinstance(item.get("title"), str) or not item.get("title", "").strip():
            issues.append("title_not_recorded")
        if not isinstance(item.get("excerpt"), str) or not item.get("excerpt", "").strip():
            issues.append("excerpt_not_recorded")
        evidence_checks.append({"evidence_index": index, "id": source_id if valid_id else None,
                                "issues": issues})

    for check in evidence_checks:
        if check["id"] and id_counts.get(check["id"], 0) > 1:
            check["issues"].append("duplicate_evidence_id")

    claim_checks = []
    cited_ids = set()
    for index, item in enumerate(claims, 1):
        item = item if isinstance(item, dict) else {}
        refs = item.get("sources")
        issues = []
        if not isinstance(refs, list):
            issues.append("source_list_missing_or_invalid")
            refs = []
        if not refs:
            issues.append("no_reference_ids")
        seen = set()
        known = []
        for ref in refs:
            if not isinstance(ref, str) or not ref.strip():
                issues.append("invalid_reference_id")
                continue
            if ref in seen:
                issues.append("duplicate_reference_id")
                continue
            seen.add(ref)
            if ref not in id_counts:
                issues.append("unknown_reference_id")
                continue
            cited_ids.add(ref)
            if id_counts[ref] > 1:
                issues.append("ambiguous_reference_id")
                continue
            known.append(ref)
        claim_checks.append({"claim_index": index, "known_reference_ids": known,
                             "issues": list(dict.fromkeys(issues))})

    unique_evidence_ids = {source_id for source_id in id_counts if id_counts[source_id] == 1}
    unreferenced = sorted(unique_evidence_ids - cited_ids)
    all_issues = sum(len(check["issues"]) for check in evidence_checks + claim_checks)
    return {"scope": "reference structure only; no factual or semantic verification",
            "summary": {"claim_records": len(claims), "evidence_records": len(evidence),
                        "issue_count": all_issues, "unreferenced_evidence_ids": unreferenced},
            "claim_checks": claim_checks, "evidence_checks": evidence_checks}

def evidence_gaps(claims, evidence):
    """Expose missing record fields and sparse citation links for human follow-up."""
    claims = _records(claims, "claims")
    evidence = _records(evidence, "evidence")
    audit = audit_references(claims, evidence)
    per_claim = []
    for check in audit["claim_checks"]:
        refs = check["known_reference_ids"]
        flags = []
        if not refs:
            flags.append("no_known_reference")
        elif len(refs) == 1:
            flags.append("one_known_reference_record")
        per_claim.append({"claim_index": check["claim_index"],
                          "known_reference_count": len(refs), "flags": flags,
                          "reference_issues": check["issues"]})

    per_evidence = []
    for index, item in enumerate(evidence, 1):
        item = item if isinstance(item, dict) else {}
        missing = []
        if not isinstance(item.get("published_date"), str) or not item.get("published_date", "").strip():
            missing.append("publication_date_not_recorded")
        if not isinstance(item.get("title"), str) or not item.get("title", "").strip():
            missing.append("title_not_recorded")
        if not isinstance(item.get("excerpt"), str) or not item.get("excerpt", "").strip():
            missing.append("excerpt_not_recorded")
        per_evidence.append({"evidence_index": index,
                             "id": item.get("id") if isinstance(item.get("id"), str) else None,
                             "metadata_gaps": missing})
    return {"scope": "record-completeness prompts only; absence here is not evidence of absence",
            "claim_gaps": per_claim, "evidence_gaps": per_evidence,
            "unreferenced_evidence_ids": audit["summary"]["unreferenced_evidence_ids"],
            "provenance_review": provenance_review(evidence),
            "claim_status_review": claim_status_review(claims)}

