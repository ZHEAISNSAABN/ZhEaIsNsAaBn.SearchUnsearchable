"""Anti-stuffed-query intake gate for SearchUnsearchable.

Deterministic first: detect stuffed consumer queries, split what can be
split mechanically, account for every token, and route anything ambiguous
to the AI model with a constrained decomposition packet instead of
emitting a confident wrong split. Model output is validated by this same
script (``--validate``) before it may drive research.

Standard library only. No network, no installs.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

STOPWORDS = {
    "a", "an", "the", "of", "for", "to", "in", "on", "and", "or", "with",
    "how", "what", "is", "are", "do", "does", "can", "i", "we", "you",
    "best", "top", "good", "about", "into", "from", "by", "at", "vs",
}
INTENT_GROUPS: dict[str, set[str]] = {
    "acquire": {"download", "install", "buy", "price", "pricing", "free"},
    "licence": {"licence", "license", "licensing", "commercial"},
    "requirements": {"requirements", "specs", "gpu", "ram", "cpu", "os"},
    "compare": {"compare", "comparison", "versus", "alternative", "alternatives"},
    "research": {"research", "study", "studies", "evidence", "review"},
    "design": {"design", "aesthetics", "style", "styling"},
}
SPLIT_WORDS = {"and", "or", "with", "for", "vs", "versus", "plus"}
AXIS_HINTS = {"types", "type", "categories", "category", "shape", "shapes",
              "classification", "kinds", "styles", "characteristics"}
# Unicode-aware: an ASCII-only pattern sees no tokens in an Arabic or
# Cyrillic query and waves any stuffed one through.
TOKEN_RE = re.compile(r"[^\W_][\w.-]*")
STUFFED_MIN_CONTENT_WORDS = 8
ENUMERATION_WORDS = {"types", "type", "chart", "categories", "category",
                     "classification", "kinds"}
CONFIDENCE_FLOOR = 0.6
MAX_PARTS = 5


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def intent_groups(tokens: list[str]) -> list[str]:
    found = []
    for name, words in INTENT_GROUPS.items():
        if words & set(tokens):
            found.append(name)
    return found


def content_words(text: str) -> list[str]:
    """Tokens that are not stopwords."""
    return [t for t in tokenize(text) if t not in STOPWORDS]


def is_stuffed(query: str) -> bool:
    """The one stuffed-query rule: gate, hooks, and round log share it."""
    return (len(content_words(query)) >= STUFFED_MIN_CONTENT_WORDS
            or len(intent_groups(tokenize(query))) >= 2)


def match_axis(tokens: list[str], axes: list[str]) -> str | None:
    token_set = set(tokens)
    best: str | None = None
    best_hits = 0
    for axis in axes:
        hits = len(set(tokenize(axis)) & token_set)
        if hits > best_hits:
            best, best_hits = axis, hits
    return best


def short_queries(text: str, tokens: list[str], axis: str | None) -> list[str]:
    """Searchable queries for a part; none when every form is too long."""
    intent = bool(set(tokens) & set().union(*INTENT_GROUPS.values()))
    candidates = [text]
    if not (intent and not axis) and not ENUMERATION_WORDS & set(tokens) and (
            axis or AXIS_HINTS & set(tokens) or len(tokens) <= 3):
        candidates = [f"{text} types chart", f"{text} categories"]
    short = [c for c in candidates
             if len(content_words(c)) < STUFFED_MIN_CONTENT_WORDS]
    if not short and len(tokens) < STUFFED_MIN_CONTENT_WORDS:
        return [text]
    return short


def segment(tokens: list[str]) -> list[list[str]]:
    """Chunk on intent markers and split words; never drop a token here."""
    marker_words = set().union(*INTENT_GROUPS.values())
    parts: list[list[str]] = []
    current: list[str] = []
    for tok in tokens:
        if (tok in SPLIT_WORDS and current) or (
                tok in marker_words and len(current) >= 2):
            parts.append(current)
            current = [tok]
        else:
            current.append(tok)
    if current:
        parts.append(current)
    return parts


def model_packet(original: str, topic: str | None) -> dict[str, Any]:
    return {
        "instructions": (
            "Decompose this stuffed consumer query into axes and intents, "
            "not keyword chunks. Cap 3 to 5 parts. Every original token "
            "must appear in exactly one part's tokens list or in dropped "
            "with a reason. Invent no parts and no tokens beyond the "
            "original query and the parent topic words. Each part names "
            "the axis or intent it serves and stays tied to the parent "
            "topic. Return JSON only, matching the schema, then validate "
            "it with: query_intake.py --validate <file.json>"
        ),
        "original": original,
        "topic": topic,
        "schema": {
            "original": "string, the consumer query verbatim",
            "topic": "string or null, parent Phase 0 topic",
            "parts": [{
                "text": "short part label using original/topic words only",
                "axis": "axis or intent name, or null",
                "tokens": ["original tokens assigned to this part"],
            }],
            "dropped": [{"token": "original token", "reason": "why dropped"}],
        },
    }


def score_confidence(stuffed: bool, axes: list[str],
                     parts: list[dict[str, Any]],
                     reasons: list[str]) -> float:
        confidence = 1.0
        if stuffed and not axes:
            confidence -= 0.45
            reasons.append("no parent axis dictionary supplied")
        if stuffed and len(parts) == 1:
            confidence -= 0.3
            reasons.append("deterministic split found only one part")
        if len(parts) > MAX_PARTS:
            confidence -= 0.4
            reasons.append(f"{len(parts)} parts exceeds cap {MAX_PARTS}")
        if stuffed and axes:
            matched = sum(1 for p in parts if p["axis"])
            if matched < len(parts):
                confidence -= 0.2
                reasons.append("some parts match no parent axis")
        if any(len(p["tokens"]) > 5 for p in parts):
            confidence -= 0.15
            reasons.append("a part still holds more than 5 tokens")
        return round(max(0.0, min(1.0, confidence)), 2)



def intake(query: str, axes: list[str] | None = None,
           topic: str | None = None) -> dict[str, Any]:
    axes = axes or []
    tokens = tokenize(query)
    content = [t for t in tokens if t not in STOPWORDS]
    groups = intent_groups(tokens)
    stuffed = is_stuffed(query)
    reasons: list[str] = []
    if len(content) >= STUFFED_MIN_CONTENT_WORDS:
        reasons.append(f"{len(content)} content words (>= 8)")
    if len(groups) >= 2:
        reasons.append(f"multiple intents: {', '.join(groups)}")
    if not stuffed:
        reasons.append("short single-intent query")

    dropped: list[dict[str, str]] = []
    kept: list[str] = []
    for tok in tokens:
        if tok in STOPWORDS:
            dropped.append({"token": tok, "reason": "stopword"})
        else:
            kept.append(tok)

    chunks = segment(kept) if stuffed else [kept]
    parts: list[dict[str, Any]] = []
    for chunk in chunks:
        if not chunk:
            continue
        text = " ".join(chunk)
        axis = match_axis(chunk, axes)
        parts.append({
            "text": text,
            "axis": axis,
            "tokens": chunk,
            "short_queries": short_queries(text, chunk, axis),
        })

    accounted: Counter[str] = Counter()
    for part in parts:
        accounted.update(part["tokens"])
    accounted.update(d["token"] for d in dropped)
    coverage = (sum((accounted & Counter(tokens)).values()) / len(tokens)
                if tokens else 1.0)

    confidence = score_confidence(stuffed, axes, parts, reasons)
    status = "ok"
    if coverage < 1.0 or (stuffed and confidence < CONFIDENCE_FLOOR):
        status = "needs_model"
        reasons.append("routed to model decomposition under schema")

    result: dict[str, Any] = {
        "original": query,
        "topic": topic,
        "stuffed": stuffed,
        "confidence": confidence,
        "reasons": reasons,
        "parts": parts,
        "dropped": dropped,
        "token_coverage": round(coverage, 3),
        "status": status,
    }
    if status == "needs_model":
        result["model_packet"] = model_packet(query, topic)
    return result


def validate(payload: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    original = str(payload.get("original", ""))
    topic = payload.get("topic")
    parts = payload.get("parts") or []
    dropped = payload.get("dropped") or []
    if not 1 <= len(parts) <= MAX_PARTS:
        errors.append(f"parts count {len(parts)} outside 1..{MAX_PARTS}")
    if len(parts) == 1 and is_stuffed(original):
        errors.append("one part cannot decompose a stuffed query")
    for part in parts:
        size = max(len(content_words(str(part.get("text", "")))),
                   len(content_words(" ".join(part.get("tokens", [])))))
        if size >= STUFFED_MIN_CONTENT_WORDS:
            errors.append(f"part {part.get('text')!r} is still stuffed: "
                          f"{size} content words")
    original_tokens = Counter(tokenize(original))
    accounted: Counter[str] = Counter()
    for part in parts:
        accounted.update(t.lower() for t in part.get("tokens", []))
    for entry in dropped:
        if not entry.get("reason"):
            errors.append(f"dropped token {entry.get('token')!r} has no reason")
        accounted.update([str(entry.get("token", "")).lower()])
    if accounted != original_tokens:
        missing = list((original_tokens - accounted).elements())
        extra = list((accounted - original_tokens).elements())
        if missing:
            errors.append(f"tokens lost: {missing}")
        if extra:
            errors.append(f"tokens duplicated or invented: {extra}")
    allowed = set(original_tokens) | set(tokenize(str(topic or "")))
    for part in parts:
        invented = [t for t in tokenize(str(part.get("text", "")))
                    if t not in allowed]
        if invented:
            errors.append(f"part {part.get('text')!r} invents tokens {invented}")
    coverage = (sum((accounted & original_tokens).values())
                / sum(original_tokens.values()) if original_tokens else 1.0)
    return {
        "valid": not errors,
        "errors": errors,
        "parts": len(parts),
        "token_coverage": round(coverage, 3),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", help="consumer query")
    parser.add_argument("--file", help="file with one query per line")
    parser.add_argument("--axes", default="",
                        help="comma-separated parent Phase 0 axes")
    parser.add_argument("--topic", help="parent Phase 0 topic")
    parser.add_argument("--validate", help="validate model decomposition JSON")
    parser.add_argument("--gate", action="store_true",
                        help="pre-search gate: exit 2 if stuffed, do not search as written")
    args = parser.parse_args(argv)
    if args.validate:
        payload = json.loads(Path(args.validate).read_text(encoding="utf-8"))
        result = validate(payload)
        print(json.dumps(result, indent=2))
        return 0 if result["valid"] else 1
    axes = [a.strip() for a in args.axes.split(",") if a.strip()]
    queries: list[str] = []
    if args.file:
        queries = [ln.strip() for ln in
                   Path(args.file).read_text(encoding="utf-8").splitlines()
                   if ln.strip()]
    elif args.query:
        queries = [args.query]
    else:
        parser.error("give a query, --file, or --validate")
    results = [intake(q, axes=axes, topic=args.topic) for q in queries]
    print(json.dumps(results[0] if len(results) == 1 else results, indent=2))
    if args.gate and any(r.get("stuffed") for r in results):
        print("PRE-SEARCH GATE: stuffed query, decompose before searching",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
