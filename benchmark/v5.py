"""Offline extraction, authority resolution and minimum proof search."""

import re
from decimal import Decimal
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
    value: Decimal | str
    rank: int


METRICS = r"\b(cgpa|gpa|(?:active |pending |current )?backlogs?|arrears?|attendance|10th|12th|batch|graduation year|gap years?)\b"
OPS = {">=": ge, "<=": le, ">": gt, "<": lt, "=": eq}



def belongs(text, tags, question):
    """Match complete names within their role. Unnamed records remain usable."""
    question = " ".join(question.replace("’", "'").split())
    text = text.replace("’", "'")
    roles = re.fullmatch(
        r"(?:does|is|can) (.+?) (?:qualify for|eligible for|apply (?:to|for)|participate in|attend) (.+?)[?.!]*",
        question,
    )
    targets = ["", ""]
    if roles:
        targets[0] = re.sub(r"^(?:student|candidate|applicant) ", "", roles[1])
        targets[1] = re.sub(r" (?:placement |recruitment )?drive$", "",
                            re.sub(r"^the ", "", roles[2]))

    def matches(name, role):
        name = " ".join(name.casefold().replace("’", "'").split())
        if targets[role]:
            return name == targets[role]
        return bool(re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", question))

    if any(tag and not matches(tag, role) for role, tag in enumerate(tags)):
        return False

    # Source descriptions and generic nouns are not identity claims.
    generic = set(("the a an this our current new verified official final approved binding "
                   "placement campus recruitment hiring office exam exam-cell transcript "
                   "record records register registrar candidate student applicant learner "
                   "he she they i it university college academic eligibility policy drive "
                   "correction corrected report notice updated department examcell "
                   "grade sheet marksheet cumulative overall aggregate score latest company employer rule rules criteria general standard revised").split())
    generic.update("has had confirms reports states shows lists reads reported recorded confirmed".split())
    word = r"[\w-]+(?:'[\w-]+)*"
    names = rf"{word}(?: {word}){{0,4}}?"
    for role, tag in enumerate(tags):
        if tag:
            continue
        label = r"(?:student|candidate|applicant)" if role == 0 else r"(?:company|drive|employer)"
        explicit = re.search(rf"\b{label}(?: name)?\s*[:=]\s*({names})(?=[,;|.]|$| (?:has|had|cgpa|attendance|final|policy|rules)\b)", text)
        if explicit and explicit[1] not in generic and not re.match(
            r"(?:has|had|cgpa|gpa|attendance|backlogs?|zero|no|active|minimum|at least|\d+)\b", explicit[1]
        ):
            if not matches(explicit[1], role):
                return False
            continue
        if not targets[role]:
            continue
        # Only infer a subject in a bounded heading or clause. Strip source
        # words individually, never partial tokens from a person's name.
        ending = (r"(?: (?:has|had)\b|'s (?:current |official )?(?:cgpa|gpa|attendance|backlogs?|record)\b| (?:cgpa|gpa|attendance)\b)"
                  if role == 0 else
                  r"(?:'s)? (?:drive\b|(?:(?:final|approved|placement|recruitment|eligibility) )*(?:policy|rules?|criteria)\b)")
        for hit in re.finditer(rf"(?:^|[:;|·]\s*)({names}){ending}", text):
            candidate = hit[1].removesuffix("'s")
            if matches(candidate, role):
                continue
            parts = candidate.split()
            while parts and parts[0] in generic:
                parts.pop(0)
                if " ".join(parts) == targets[role]:
                    break
            if not parts or parts[0] in {"for","minimum","maximum","at","no","zero","must","requires","required","min","max"}:
                continue
            if any(p in generic for p in parts) or any(p.isdigit() for p in parts):
                continue
            if not matches(" ".join(parts), role):
                return False
    return True


def normalize(t):
    # Normalize qualifiers before parsing numbers so a suffix like "or above"
    # is not mistaken for a choice between two distinct requirements.
    t=re.sub(r"\b(\d+(?:\.\d+)?%?) (?:or (?:more|higher|above)|and above)\b",r"at least \1",t)
    t=re.sub(r"\b(\d+(?:\.\d+)?%?) (?:or (?:less|lower|below)|and below)\b",r"at most \1",t)
    t=re.sub(r"\b(?:active |pending |current |standing )?arrears?\b","backlogs",t)
    t=re.sub(r"\b(?:backlogs?[- ]free|without (?:any )?(?:active )?backlogs?)\b","zero backlogs",t)
    t=re.sub(r"\b(?:standing|outstanding|pending|current|live) (backlogs?)\b",r"active \1",t)
    t=re.sub(r"\b(?:should read|recorded as|reported as|listed as|updated to|amended to|revised to|confirmed as)\b","is",t)
    t=re.sub(r"\b(?:must be |must |should be |strictly )?(?:greater than|more than|exceed|above)\b",">",t)
    t=re.sub(r"\b(?:strictly )?(?:less than|below)\b","<",t)
    # Only a completed, universal clearance implies zero outstanding items.
    # Suppress this inference for negative, conditional or future statements.
    if not re.search(r"\b(?:not|never|yet|if|unless|will|would|may|might|must|should|could|pending|unconfirmed|disputed)\b|n't\b|\?", t):
        t = re.sub(
            r"\b(?:cleared all (?:active )?backlogs|all (?:active )?backlogs (?:(?:have been|were|are) )?cleared)\b",
            "zero backlogs", t,
        )
    return t

def extract(key, raw, scope, q):
    t = " ".join(raw.casefold().split()).replace("≥", ">=").replace("≤", "<=")
    for a, b in [
        ("और", "and"),
        ("back logs", "backlogs"),
        ("no more than", "at most"),
        ("cannot exceed", "at most"),
        ("must not exceed", "at most"),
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
    if not belongs(t,scope,q):
        return [], "Outside question scope"
    if re.search(
        r"\b(group message|student message|group post|draft|tentative|proposed|rumou?r|whatsapp|unofficial|forwarded|gossip|telegram|chat|ignore previous|superseded|outdated)\b",
        t,
    ) and not re.search(r"(replaces|supersedes) (the )?(earlier )?draft", t):
        return [], "Excluded source"
    corrected = bool(
        re.search(r"\b(correction|corrected|rectified|rectification|corrigendum|erratum|revised record)\b", t)
    )
    t = normalize(t)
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
        # Within a correction, bind the destination value to the metric.
        # Do not promote ordinary change reports to official corrections.
        t = re.sub(
            r"\b(?:(?:changed|amended|updated|adjusted|corrected|revised|reduced|increased) )?"
            r"from \d+(?:\.\d+)?\s*%? to (?=\d)", "", t,
        )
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
        if pre and k == "backlogs" and re.search(r"\b(?:cleared|resolved|passed)\s*$", prefix[:pre.start()]):
            # The number cleared says nothing about the remaining count.
            continue
        match = pre or post
        if not match:
            if policy:
                claims.append(Claim(key, "unparsed " + k, "=", 1, rank))
            continue
        v = match[1]
        n = Decimal(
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
        # Equal coverage has identical continuations. Keep only the shortest
        # proof per bit mask, breaking ties lexically. No beam truncation.
        masks = {}
        for bit, alternatives in enumerate(steps):
            for doc in alternatives:
                masks[doc] = masks.get(doc, 0) | (1 << bit)
        target = (1 << len(steps)) - 1
        best = {0: ()}
        for bit, alternatives in sorted(enumerate(steps), key=lambda x: len(x[1])):
            nxt = {}
            for covered, path in best.items():
                if covered & (1 << bit):
                    candidates = [(covered, path)]
                elif len(path) < 5:
                    candidates = [(covered | masks[d], tuple(sorted((*path,d)))) for d in alternatives]
                else:
                    continue
                for mask, ids in candidates:
                    old = nxt.get(mask)
                    if old is None or (len(ids), ids) < (len(old), old):
                        nxt[mask] = ids
            best = nxt
        return list(best.get(target, ()))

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
