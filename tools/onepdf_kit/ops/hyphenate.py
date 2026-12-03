"""Operation `hyphenate`: the pattern hyphenators (docs/suite-hyphenation.md).

`args.action` is one of
- `languages`: the ids the library bundles;
- `supported` / `resolve`: `tags`, answered as an object from each tag to a boolean or to an id (null when there is none);
- `breaks`: `language`, `words`, optional `options` {min_word_length, left_min, right_min}; the bundled hyphenator of a
  language (null when none is bundled);
- `custom`: `patterns`, `exceptions`, `words`, optional `options`; a hyphenator built from the caller's data;
- `auto`: `calls` [{word, language?}], optional `default_language` and `options`; the dispatching hyphenator.

`breaks` and `custom` answer {language, left_min, right_min, min_word_length, breaks: {word: [points]}}. Break
points are offsets in characters from the start of the word: a hyphen may be put before the character at each index
(Liang, "Word Hy-phen-a-tion by Com-put-er", 1983); the suite's words are in the Basic Multilingual Plane, so
characters and UTF-16 code units agree. The case's `expect.value` is compared as a subset (objects by key, lists
whole); `expect.value_set` compares a list of strings as a set.
"""

from __future__ import annotations


def request(case):
    return {"input": "", "inputs": {}}, dict(case.operation.get("args", {}))


def check(case):
    request(case)


def _sub(want, got, where):
    """None when `got` holds everything `want` states; objects by key, everything else whole."""
    if isinstance(want, dict):
        if not isinstance(got, dict):
            return f"{where}: expected an object, got {got!r}"
        for k, v in want.items():
            if k not in got:
                return f"{where}: no member {k!r}"
            why = _sub(v, got[k], f"{where}.{k}")
            if why:
                return why
        return None
    if want != got:
        return f"{where}: expected {want!r}, got {got!r}"
    return None


def judge(case, resp):
    exp = case.expect
    if exp.get("status") == "error":
        return None if resp["status"] == "error" else "expected the call to be refused, it answered"
    if resp["status"] == "error":
        return f"the adapter failed: {resp['error'].get('message', '')[:300]}"
    if "value_set" in exp:
        got = resp["value"]
        if not isinstance(got, list) or sorted(got) != sorted(exp["value_set"]):
            return f"expected the set {sorted(exp['value_set'])}, got {got!r}"
        return None
    return _sub(exp["value"], resp["value"], "value")
