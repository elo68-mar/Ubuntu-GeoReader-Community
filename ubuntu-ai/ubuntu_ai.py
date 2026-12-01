#!/usr/bin/env python3
"""UBUNTU.AI: a small, conservative research CLI, not a deployed agent."""
import argparse
import json
import os
import re
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ubuntu_research_skills import run_review
from ubuntu_ai_common import (API, GITHUB, MODEL, TECH, SYSTEM, ResearchError, require_external_consent,
                              safe_url, request_url_allowed, clean_text, display_reference_url, terminal_text)
from ubuntu_ai_search import search_web as _search_web, search_github as _search_github
from ubuntu_ai_synthesis import synthesize as _synthesize





class NoRedirectHandler(HTTPRedirectHandler):
    """Never follow redirects, even on same-origin or unauthenticated requests."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_json(url, payload=None, headers=None, allow_external=False):
    # This is the lowest shared network boundary; no opener/request is built
    # until the caller has supplied the explicit boolean opt-in.
    require_external_consent(allow_external)
    if not request_url_allowed(url):
        raise ResearchError("External request URL rejected; HTTPS is required (HTTP is allowed only to loopback).")
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(url, data=data, headers=headers or {})
    try:
        # A private opener avoids ambient/global redirect handlers. Block all
        # redirects, including POST rewrites, cross-port and HTTPS downgrades.
        opener = build_opener(NoRedirectHandler())
        with opener.open(request, timeout=30) as response:
            return json.load(response)
    except Exception as exc:
        # HTTPError owns a response stream, including on rejected redirects.
        if isinstance(exc, HTTPError):
            try:
                exc.close()
            except Exception:
                pass
        # Never print provider exception bodies, query strings, or credentials.
        raise ResearchError("External service failed or returned invalid JSON (%s)." % type(exc).__name__) from None


def anthropic(payload, key, allow_external=False):
    require_external_consent(allow_external)
    return http_json(API, payload, {"content-type": "application/json", "x-api-key": key,
                                     "anthropic-version": "2023-06-01"},
                     allow_external=allow_external)










def search_web(question, key, model, call=anthropic, allow_external=False):
    return _search_web(question, key, model, call=call, allow_external=allow_external)


def search_github(question, token=None, get=http_json, allow_external=False):
    return _search_github(question, token, get, allow_external=allow_external)


def synthesize(question, evidence, key, model, call=anthropic, allow_external=False):
    return _synthesize(question, evidence, key, model, call=call, allow_external=allow_external)




def render(claims, evidence, rejected, github_status=None, review_skills=False):
    sources = {e["id"]: e for e in evidence}
    print("UBUNTU.AI research brief")
    print("Model-labelled supported claims (not independently verified; citations may not support the claims):")
    supported = [c for c in claims if c["status"] == "supported"]
    if not supported:
        print("- None.")
    for c in supported:
        print("- " + terminal_text(c["text"]) + " " + " ".join(
            "[%s] %s" % (terminal_text(i, 80), terminal_text(display_reference_url(sources[i]["url"]), 2048)) for i in c["sources"]))
    print("Could not confirm / uncertainties:")
    other = [c for c in claims if c["status"] != "supported"]
    if not other and not rejected and not github_status:
        print("- No further uncertainty was identified by the model; independent review is still needed.")
    for c in other:
        print("- %s: %s %s" % (terminal_text(c["status"], 32).upper(), terminal_text(c["text"]),
            " ".join("[%s] %s" % (terminal_text(i, 80), terminal_text(display_reference_url(sources[i]["url"]), 2048)) for i in c["sources"])))
    if rejected:
        print("- UNVERIFIED: %d invalid or uncited claim(s) were omitted." % rejected)
    if github_status:
        print("- UNVERIFIED: " + terminal_text(github_status, 500))
    if review_skills:
        review = run_review({"claims": claims, "evidence": evidence})
        print("Offline research-review skills (record structure and human prompts only; no factual verification):")
        # ASCII JSON escapes untrusted control/format characters in identifiers.
        print(json.dumps(review, ensure_ascii=True, indent=2))
    print("Citations are provider-returned URLs, not proof of truth; review the sources and context.")


def research(question, key, model=MODEL, technical=False, allow_external=False, review_skills=False):
    require_external_consent(allow_external)
    evidence = search_web(question, key, model, allow_external=allow_external)
    github_status = None
    if technical:
        try:
            repos = search_github(question, os.getenv("GITHUB_TOKEN"), allow_external=allow_external)
            evidence.extend(repos)
            if not repos:
                github_status = "GitHub repository search returned no usable results."
        except ResearchError:
            github_status = "GitHub repository search failed; technical sources could not be checked."
    claims, rejected = synthesize(question, evidence, key, model, allow_external=allow_external)
    render(claims, evidence, rejected, github_status, review_skills=review_skills)


def main(argv=None):
    parser = argparse.ArgumentParser(description="UBUNTU.AI standalone executive research prototype")
    parser.add_argument("question", help="Question to research; do not include secrets or confidential data")
    parser.add_argument("--allow-external", action="store_true", help="Consent to send the question to Anthropic and, for technical questions, GitHub")
    parser.add_argument("--technical", action="store_true", help="Force GitHub search for a technical question")
    parser.add_argument("--review-skills", action="store_true", help="Include offline citation-structure checks and a human-review checklist")
    args = parser.parse_args(argv)
    if not args.question.strip():
        parser.error("question must not be empty")
    if not args.allow_external:
        print("Blocked: external transmission disabled. Review/redact confidential details; pass --allow-external to send the question to Anthropic and possibly GitHub.", file=sys.stderr)
        return 2
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        print("Blocked: ANTHROPIC_API_KEY is not set; no network request was made.", file=sys.stderr)
        return 2
    try:
        research(args.question, key, os.getenv("ANTHROPIC_MODEL", MODEL),
                 args.technical or bool(TECH.search(args.question)), allow_external=True,
                 review_skills=args.review_skills)
        return 0
    except ResearchError as exc:
        print("Could not confirm: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
