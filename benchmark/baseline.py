"""Offline extraction, authority resolution and minimum proof search."""

import re
from dataclasses import dataclass

from operator import ge, le, gt, lt, eq


def field(obj, names, optional=False):
    if type(obj) != dict:
        raise ValueError("Expected object")
    values = [obj[k] for k in names.split() if k in obj]
    if not values and optional:
        return ""
    if (
        len(values) != 1
        or type(values[0]) != str
        or not values[0].strip()
        or len(values[0]) > 8192
    ):
        raise ValueError("Expected one nonblank string for " + names)
    return values[0]


def unpack(data):
    field(data, "case_id caseId id")
    question = field(data, "question query prompt")
    packets = [data[k] for k in "documents docs packet context".split() if k in data]
    if len(packets) != 1 or type(packets[0]) != list or not 1 <= len(packets[0]) <= 150:
        raise ValueError("Expected one packet of 1–150 documents")
    docs = {}
    for obj in packets[0]:
        key = field(obj, "id doc_id docId document_id documentId")
        if key in docs or key.strip() != key:
            raise ValueError("Duplicate or padded ID")
        body = field(obj, "text content body message")
        meta = " ".join(field(obj, k, True) for k in "title type source status".split())
        scope = [field(obj, k, True) for k in ("student student_name", "drive company")]
        docs[key] = (meta + " " + body, scope)
    return question.casefold(), docs


@dataclass(frozen=True)
class Claim:
    key: str
    metric: str
    op: str
    value: float | str
    rank: int


METRICS = r"\b(cgpa|gpa|(?:active |pending |current )?backlogs?|arrears?|attendance|10th|12th|batch|graduation year|gap years?)\b"
OPS = {">=": ge, "<=": le, ">": gt, "<": lt, "=": eq}


def extract(key, raw, scope, q):
    t = " ".join(raw.casefold().split()).replace("≥", ">=").replace("≤", "<=")
    for a, b in [
        ("और", "and"),
        ("back logs", "backlogs"),
        ("no more than", "at most"),
        ("not less than", "at least"),
        ("computer science", "cse"),
        ("सीजीपीए", "cgpa"),
        ("बैकलॉग", "backlog"),
        ("कम से कम", "minimum"),
        ("अंतिम नीति", "final policy"),
        ("शून्य", "zero"),
        ("class xii", "12th"),
        ("class x ", "10th "),
    ]:
        t = t.replace(a, b)
    if any(s and s.casefold() not in q for s in scope):
        return [], "Outside question scope"
    if re.search(
        r"\b(draft|tentative|proposed|rumou?r|whatsapp|unofficial|forwarded|gossip|telegram|chat|ignore previous|superseded|outdated)\b",
        t,
    ) and not re.search(r"(replaces|supersedes) (the )?(earlier )?draft", t):
        return [], "Excluded source"
    corrected = bool(
        re.search(r"\b(correction|corrected|rectified|erratum|revised record)\b", t)
    )
    policy = bool(
        re.search(
            r"\b(policy|eligible branches|criteria|rules?|requires?|required|cutoff|cut-off|minimum|maximum|must|at least|at most|allowed|eligibility notice)\b|[<>]",
            t,
        )
    )
    rank = (
        2
        if corrected
        and not policy
        or policy
        and re.search(r"\b(final|approved|binding)\b", t)
        else 1
    )
    if corrected:
        t = re.sub(r"\bfrom \d+(?:\.\d+)? to ", "", t)
    if re.search(r"\b(branch(?:es)?|department|streams?)\b", t):
        branches = sorted(
            set(re.findall(r"\b(?:cse|ece|eee|it|mech|civil|aiml|cs|ee)\b", t))
        )
        if branches:
            branch = Claim(
                key, "branch", "in" if policy else "", ",".join(branches), rank
            )
        else:
            branch = None
    else:
        branch = None
    hits = list(re.finditer(METRICS, t))
    claims = [branch] if branch else []
    if policy and (
        re.search(
            r"\b(?:registration|registered|internship|certification|offer|placed|clearance|dues|citizenship|experience|or)\b",
            t,
        )
        or ("branch" in t and not branch)
    ):
        claims.append(Claim(key, "manual review", "=", 1, rank))
    for i, m in enumerate(hits):
        k = m[0]
        if "backlog" in k or "arrear" in k:
            k = "backlogs"
        if k == "graduation year":
            k = "batch"
        if k == "gpa":
            k = "cgpa"
        before = t[hits[i - 1].end() if i else 0 : m.start()]
        after = t[m.end() : hits[i + 1].start() if i + 1 < len(hits) else None]
        prefix = re.split(r"[,;]|\band\b|।", before)[-1]
        if i and not re.search(r"[,;]|\band\b|।", before) and re.search(r"\d", before):
            prefix = (
                before.split()[-1]
                if len(re.findall(r"\d+(?:\.\d+)?", before)) > 1
                else ""
            )
        value = r"(zero|none|nil|no|one|two|\d+(?:\.\d+)?)\b"
        pre = re.search(r"\b" + value + r"\s*%?\s*(?:in |of )?$", prefix)
        post = re.match(
            r"[\s:=<>%–-]*(?:(?:is|of|stands at|minimum|maximum|min|max|at least|at most|above|below|count|should be|must be|cannot exceed|corrected|revised|to)\b[\s:=<>%-]*)*"
            + value,
            after,
        )
        match = pre or post
        if not match:
            continue
        v = match[1]
        n = float(
            {"zero": 0, "none": 0, "nil": 0, "no": 0, "one": 1, "two": 2}.get(v, v)
        )
        if k == "cgpa" and n > 10:
            continue
        local = prefix + (" " if pre else after[: post.end()])
        op = ""
        if policy:
            op = (
                "="
                if k == "batch"
                else "<=" if k.startswith("gap") or k == "backlogs" else ">="
            )
            if re.search(r"<=|at most|max|cannot exceed", local):
                op = "<="
            elif re.search(r">=|at least|min", local):
                op = ">="
            elif re.search(r">|above|more than", local):
                op = ">"
            elif re.search(r"<|below|less than", local):
                op = "<"
        claims.append(Claim(key, k, op, n, rank))
    return claims, (
        ("Final policy" if rank == 2 else "Policy")
        if policy
        else (
            ("Correction" if corrected else "Record")
            if claims
            else "No supported facts"
        )
    )


def solve(data):
    q, docs = unpack(data)
    groups = {}
    labels = {}
    for key, (raw, scope) in sorted(docs.items()):
        claims, labels[key] = extract(key, raw, scope, q)
        for c in claims:
            groups.setdefault((bool(c.op), c.metric), []).append(c)

    def top(cs):
        best = max((c.rank for c in cs), default=0)
        values = {}
        for c in cs:
            if c.rank == best:
                values.setdefault((c.op, c.value), set()).add(c.key)
        return values

    def proof(steps):
        choices = {frozenset()}
        for ids in sorted(steps, key=len):
            choices = {
                p if p & ids else p | {x}
                for p in choices
                for x in (p & ids or ids)
                if len(p | {x}) <= 5
            }
            if len(choices) > 5000:
                choices = set(sorted(choices, key=lambda p: (len(p), sorted(p)))[:5000])
        return (
            sorted(min(choices, key=lambda p: (len(p), sorted(p)))) if choices else []
        )

    passed = []
    failures = []
    gaps = []
    trace = []
    final = any(c.rank == 2 for (rule, _), cs in groups.items() if rule for c in cs)

    def fmt(v):
        return v if isinstance(v, str) else f"{v:g}"

    for rule, k in sorted(groups):
        if not rule:
            continue
        rules = top([c for c in groups[rule, k] if not final or c.rank == 2])
        if not rules:
            continue
        facts = top(groups.get((False, k), []))
        if len(rules) > 1:
            gaps.append(proof(list(rules.values())[:2]))
            trace.append([k, "Conflicting rules", "Review"])
            continue
        (op, n), sources = next(iter(rules.items()))
        if len(facts) != 1:
            gaps.append(proof([sources, *list(facts.values())[:2]]))
            trace.append([k, f"{op} {fmt(n)}", "Conflict" if facts else "Missing"])
            continue
        (_, v), records = next(iter(facts.items()))
        ok = v in n.split(",") if op == "in" else OPS[op](v, n)
        trace.append([k, f"{fmt(v)} {op} {fmt(n)}", "Pass" if ok else "Fail"])
        if ok:
            passed.extend([sources, records])
        else:
            failures.append(proof([sources, records]))

    def smallest(options):
        return min(options, key=lambda p: (len(p), p))

    if failures:
        decision, ids = "ineligible", smallest(failures)
    elif gaps:
        decision, ids = "insufficient_info", smallest(gaps)
    elif passed and (ids := proof(passed)):
        decision = "eligible"
    else:
        decision = "insufficient_info"
        ids = [min(passed[0])] if passed else [min(docs)]
    return {"decision": decision, "evidence": ids}, dict(trace=trace, labels=labels)
