"""Private shape-only helpers shared by offline review modules."""
import re
from urllib.parse import urlsplit

def _records(value, name):
    if not isinstance(value, list):
        raise ValueError("%s must be a list" % name)
    return value

def _safe_reference_url(value):
    """Check URL shape only; this does not test whether a URL resolves."""
    if not isinstance(value, str) or not value or re.search(r"[\s\x00-\x1f<>\"']", value):
        return False
    try:
        parsed = urlsplit(value)
        _ = parsed.port  # Reject malformed or out-of-range ports.
        return (parsed.scheme.lower() in ("http", "https") and bool(parsed.hostname)
                and bool(parsed.netloc) and parsed.username is None and parsed.password is None)
    except ValueError:
        return False

_SENSITIVE_QUERY_KEY = re.compile(
    r"(?:pass(?:word|wd)?|secret|token|auth(?:orization)?|api[-_]?key|"
    r"access[-_]?key|session|sid|email|phone|mobile|user(?:name)?|code|signature|sig)",
    re.I,
)
