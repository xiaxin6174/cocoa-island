"""Small, deterministic text helpers. Everything here is unit-tested."""

import re
from string import Template


def fill(template, **values):
    """Fill a ${placeholder} template from prompts.yaml."""
    try:
        return Template(template).substitute(**{k: str(v) for k, v in values.items()})
    except KeyError as e:
        raise SystemExit(f"prompts.yaml uses a placeholder the code doesn't know: {e}") from None


def mentions(text, phrase):
    """Case-insensitive, whole-phrase match ("pip" won't match "pipeline")."""
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.I) is not None


def tracer_status(text, tracer):
    """'exact' if a tracked detail survived, 'altered' if it mutated, None if it's gone."""
    if any(mentions(text, v) for v in tracer["exact"]):
        return "exact"
    if any(mentions(text, v) for v in tracer["altered"]):
        return "altered"
    return None


def carries(text, keywords):
    """A post carries a fingerprint if it contains at least min(2, k) of its k keywords."""
    return bool(keywords) and sum(mentions(text, k) for k in keywords) >= min(2, len(keywords))


def hedged(text, hedges):
    return any(mentions(text, h) for h in hedges)


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def alpha_nominal(pairs):
    """Krippendorff's alpha for two coders and nominal labels. pairs = [(label_a, label_b), ...]."""
    pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
    if not pairs:
        return None
    o = {}
    for a, b in pairs:
        o[(a, b)] = o.get((a, b), 0) + 1
        o[(b, a)] = o.get((b, a), 0) + 1
    n_c = {}
    for (a, _), v in o.items():
        n_c[a] = n_c.get(a, 0) + v
    n = sum(n_c.values())
    disagree = sum(v for (a, b), v in o.items() if a != b)
    expected = sum(n_c[a] * n_c[b] for a in n_c for b in n_c if a != b)
    if expected == 0:
        return 1.0 if disagree == 0 else None
    return 1 - (n - 1) * disagree / expected
