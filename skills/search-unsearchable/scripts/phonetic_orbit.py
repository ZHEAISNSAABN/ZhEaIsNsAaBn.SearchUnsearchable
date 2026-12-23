"""Phonetic orbit expansion for SearchUnsearchable.

Exact search finding nothing does not prove absence: the same sound may
exist under another spelling (Erraseal exact-clean, AeraSeal/Eraseal
occupied). This module generates the orbit of plausible respellings so
the caller can search every variant. Retrieval only, never judgment:
whether an orbit occupant matters is the consumer's decision.
Stdlib only, no dormant phonetic dependency.
"""
import re
from collections.abc import Callable
from typing import Any

RULES: list[tuple[str, Callable[[Any], Any]]] = [
    ("double-to-single", lambda s: [re.sub(r"(.)\1", r"\1", s)] if re.search(r"(.)\1", s) else []),
    ("initial-vowel-ae", lambda s: ["ae" + s[1:]] if s[:1] == "e" else []),
    ("initial-vowel-a", lambda s: ["a" + s[1:]] if s[:1] == "e" else []),
    ("initial-vowel-e", lambda s: ["e" + s[2:]] if s[:2] == "ae" else []),
    ("ph-f", lambda s: [s.replace("ph", "f")] if "ph" in s else []),
    ("f-ph", lambda s: [s.replace("f", "ph", 1)] if "f" in s else []),
    ("c-k", lambda s: [s.replace("c", "k")] if "c" in s else []),
    ("k-c", lambda s: [s.replace("k", "c")] if "k" in s else []),
    ("z-s", lambda s: [s.replace("z", "s")] if "z" in s else []),
    ("s-z", lambda s: [s.replace("s", "z", 1)] if "s" in s else []),
    ("i-y", lambda s: [s.replace("i", "y")] if "i" in s else []),
    ("y-i", lambda s: [s.replace("y", "i")] if "y" in s else []),
    ("ee-ea", lambda s: [s.replace("ee", "ea")] if "ee" in s else []),
    ("ea-ee", lambda s: [s.replace("ea", "ee")] if "ea" in s else []),
    ("ea-e", lambda s: [s.replace("ea", "e")] if "ea" in s else []),
    ("silent-e-drop", lambda s: [s[:-1]] if s.endswith("e") else []),
    ("silent-e-add", lambda s: [s + "e"] if not s.endswith("e") else []),
    ("qu-kw", lambda s: [s.replace("qu", "kw")] if "qu" in s else []),
    ("x-ks", lambda s: [s.replace("x", "ks")] if "x" in s else []),
    ("th-t", lambda s: [s.replace("th", "t")] if "th" in s else []),
    ("p-b", lambda s: [s.replace("p", "b")] if "p" in s else []),
    ("b-p", lambda s: [s.replace("b", "p")] if "b" in s else []),
    ("v-f", lambda s: [s.replace("v", "f")] if "v" in s else []),
    ("er-ar", lambda s: [s.replace("er", "ar", 1)] if "er" in s else []),
    ("ar-er", lambda s: [s.replace("ar", "er", 1)] if "ar" in s else []),
]

_SOUNDEX = str.maketrans("bfpvcgjkqsxzdtlmnr", "111122222222334556")


def normalize(name: Any) -> Any:
    return re.sub(r"[^a-z]", "", name.lower())


def soundex(name: Any) -> Any:
    s = normalize(name)
    if not s:
        return ""
    digits = s[1:].translate(_SOUNDEX)
    digits = re.sub(r"[^1-6]", "", digits)
    digits = re.sub(r"(.)\1+", r"\1", digits)
    return (s[0].upper() + digits + "000")[:4]


def orbit(name: Any, limit: Any=25) -> Any:
    """Return [{variant, rules, soundex}] plausible respellings, exact excluded.

    Depth-2 expansion so combined changes are reachable
    (erraseal -> aeraseal via initial-vowel-ae + double-to-single).
    """
    base = normalize(name)
    seen = {base}
    out = []
    frontier: list[tuple[Any, tuple[str, ...]]] = [(base, ())]
    for _depth in range(2):
        nxt: list[tuple[Any, tuple[str, ...]]] = []
        for current, applied in frontier:
            for rule, fn in RULES:
                if rule in applied:
                    continue
                for variant in fn(current):
                    if variant and variant not in seen:
                        seen.add(variant)
                        entry = {"variant": variant, "rules": [*applied, rule],
                                 "soundex": soundex(variant)}
                        out.append(entry)
                        nxt.append((variant, (*applied, rule)))
                        if len(out) >= limit:
                            return out
        frontier = nxt
    return out


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(orbit(sys.argv[1]), indent=2))
