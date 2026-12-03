"""Operation `hyphenate`: the pattern hyphenators (docs/suite-hyphenation.md).

`args.action` is `languages`, `supported` / `resolve` (`tags`), `breaks` (`hyphenator` {bundled, options}, `words`), `custom`
(`hyphenator` {patterns, exceptions, options}, `words`) or `auto` (`hyphenator` {auto, options}, `calls` [{word, language}]).
The answer is `value`; the case's `expect.value` is compared as a subset (objects by key, lists whole), or `expect.status:
error` says the call must be refused. Break points are indexes in UTF-16 code units, counted from the start of the word:
a hyphen may be put before the character at each index (Liang, "Word Hy-phen-a-tion by Com-put-er", 1983).
"""

from __future__ import annotations

from . import layout_doc


def request(case):
    return {"input": "", "inputs": {}}, dict(case.operation.get("args", {}))


def check(case):
    request(case)


def judge(case, resp):
    exp = case.expect
    if exp.get("status") == "error":
        return None if resp["status"] == "error" else "expected the call to be refused, it answered"
    if resp["status"] == "error":
        return f"the adapter failed: {resp['error'].get('message', '')[:300]}"
    return layout_doc.sub(exp["value"], resp["value"], "value")
