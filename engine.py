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
        docs[key] = (meta.replace("_", " ") + " | " + body, scope)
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
        targets[1] = re.sub(
            r" (?:placement |recruitment )?drive$", "", re.sub(r"^the ", "", roles[2])
        )

    def matches(name, role):
        name = " ".join(name.casefold().replace("’", "'").split())
        if targets[role]:
            return name == targets[role]
        return bool(re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", question))

    if any(tag and not matches(tag, role) for role, tag in enumerate(tags)):
        return False

    # Source descriptions and generic nouns are not identity claims.
    generic = set(
        (
            "the a an this our current new verified official final approved binding "
            "placement campus recruitment hiring office exam exam-cell transcript "
            "record records register registrar candidate student applicant learner "
            "he she they i it university college academic eligibility policy drive "
            "correction corrected report notice updated department examcell "
            "grade sheet marksheet cumulative overall aggregate score latest company employer rule rules criteria general standard revised"
        ).split()
    )
    generic.update(
        "earlier previous original old amended rectified revised result results registered history placement-cell updated valid minimum required eligibility note reported scores grade-sheet profile details official corrected verified gradecard has had confirms reports states shows lists reads reported recorded confirmed".split()
    )
    word = r"[\w-]+(?:'[\w-]+)*"
    names = rf"{word}(?: {word}){{0,4}}?"
    # Infer ownership only for explicit record / drive constructions. A
    # source heading (e.g. "Official transcript") alone names no student.
    for role, field_name in enumerate(
        (
            r"(?:record|transcript|marksheet|results?|grades?|report|profile|correction)",
            r"(?:policy|criteria|rules?|drive|cutoff)",
        )
    ):
        if tags[role] or not targets[role]:
            continue
        for h in re.finditer(
            rf"\b{field_name} for (?:the )?({names})(?=\s*[:;|,]|$| (?:requires?|has|is|must)\b)",
            text,
        ):
            name = re.sub(r"^(student|candidate|applicant) ", "", h[1])
            if role == 1:
                name = re.sub(r" (?:placement )?drive$", "", name)
            if name not in generic and not matches(name, role):
                return False
    for role, tag in enumerate(tags):
        if tag:
            continue
        label = (
            r"(?:student|candidate|applicant)"
            if role == 0
            else r"(?:company|drive|employer)"
        )
        explicit = re.search(
            rf"\b{label}(?: name)?\s*[:=]\s*({names})(?=[,;|.]|$| (?:has|had|cgpa|attendance|final|policy|rules)\b)",
            text,
        )
        if (
            explicit
            and explicit[1] not in generic
            and not re.match(
                r"(?:has|had|cgpa|gpa|attendance|backlogs?|zero|no|active|minimum|at least|\d+)\b",
                explicit[1],
            )
        ):
            if not matches(explicit[1], role):
                return False
            continue
        if not targets[role]:
            continue
        # Only infer a subject in a bounded heading or clause. Strip source
        # words individually, never partial tokens from a person's name.
        if role == 0:
            for h in re.finditer(
                rf"(?:^|[:;|·]\s*)({names}):\s*(?=(?:(?:zero|no|one|two|\d+(?:\.\d+)?%?) )?(?:active )?(?:cgpa|gpa|backlogs?|attendance|arrears?|batch|branch)\b)",
                text,
            ):
                words = h[1].split()
                if (
                    not any(w in generic for w in words)
                    and all(w.isalpha() for w in words)
                    and not matches(h[1], role)
                ):
                    return False
        ending = (
            r"(?: (?:has|had)\b|'s (?:current |official )?(?:cgpa|gpa|attendance|backlogs?|record)\b| (?:cgpa|gpa|attendance|active backlogs?)\b)"
            if role == 0
            else r"(?:'s)? (?:drive\b|(?:(?:final|approved|placement|recruitment|eligibility) )*(?:policy|rules?|criteria)\b)"
        )
        for hit in re.finditer(rf"(?:^|[:;|·]\s*)({names}){ending}", text):
            candidate = hit[1].removesuffix("'s")
            if matches(candidate, role):
                continue
            parts = candidate.split()
            while parts and parts[0] in generic:
                parts.pop(0)
                if " ".join(parts) == targets[role]:
                    break
            if not parts or parts[0] in {
                "for",
                "minimum",
                "maximum",
                "at",
                "no",
                "zero",
                "one",
                "two",
                "three",
                "four",
                "five",
                "nil",
                "none",
                "without",
                "must",
                "requires",
                "required",
                "min",
                "max",
            }:
                continue
            if any(p in generic for p in parts) or any(p.isdigit() for p in parts):
                continue
            if not matches(" ".join(parts), role):
                return False
    return True


def normalize(t):
    t = re.sub(
        r"\b(?:greater than or equal to|equal to or greater than|above or equal to|no less than)\b",
        "at least",
        t,
    )
    t = re.sub(
        r"\b(?:less than or equal to|equal to or less than|below or equal to|no greater than)\b",
        "at most",
        t,
    )
    t = re.sub(r"\b(backlogs?|cgpa|attendance) (?:status|score|value)\b", r"\1", t)
    # Normalize qualifiers before parsing numbers so a suffix like "or above"
    # is not mistaken for a choice between two distinct requirements.
    t = re.sub(
        r"\b(\d+(?:\.\d+)?%?) (?:or (?:more|higher|above)|and above)\b",
        r"at least \1",
        t,
    )
    t = re.sub(
        r"\b(\d+(?:\.\d+)?%?) (?:or (?:less|lower|below)|and below)\b", r"at most \1", t
    )
    t = re.sub(r"\b(?:active |pending |current |standing )?arrears?\b", "backlogs", t)
    t = re.sub(
        r"\b(?:backlogs?[- ]free|without (?:any )?(?:active )?backlogs?)\b",
        "zero backlogs",
        t,
    )
    t = re.sub(
        r"\b(?:standing|outstanding|pending|current|live) (backlogs?)\b",
        r"active \1",
        t,
    )
    t = re.sub(
        r"\b(?:should read|recorded as|reported as|listed as|updated to|amended to|revised to|confirmed as)\b",
        "is",
        t,
    )
    t = re.sub(
        r"\b(?:must be |must |should be |strictly )?(?:greater than|more than|exceed|above)\b",
        ">",
        t,
    )
    t = re.sub(r"\b(?:strictly )?(?:less than|below)\b", "<", t)
    # Only a completed, universal clearance implies zero outstanding items.
    # Suppress this inference for negative, conditional or future statements.
    if not re.search(
        r"\b(?:not|never|yet|if|unless|will|would|may|might|must|should|could|pending|unconfirmed|disputed)\b|n't\b|\?",
        t,
    ):
        t = re.sub(
            r"\b(?:cleared all (?:active )?backlogs|all (?:active )?backlogs (?:(?:have been|were|are) )?cleared)\b",
            "zero backlogs",
            t,
        )
    return t


def extract(key, raw, scope, q):
    text = re.sub(r"(?<=\D)\.(?=\s)|(?<=\d)\.(?!\d)(?=\s)|[\r\n•]+", "; ", raw)
    t = (
        " ".join(text.casefold().split())
        .strip(" |")
        .replace("≥", ">=")
        .replace("≤", "<=")
    )
    t = re.sub(r"\bc\.?g\.?p\.?a\b", "cgpa", t)
    t = re.sub(
        r"\b(?:year of graduation|graduating class|graduating batch|graduation batch|passing year|year of passing)\b",
        "batch",
        t,
    )
    t = re.sub(r"\b(?:academic )?attendance (?:rate|percentage)\b", "attendance", t)
    t = re.sub(
        r"\b(?:(?:cumulative|overall|current) )?cgpa (?:score|value)\b", "cgpa", t
    )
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
    # A chat remains untrusted even if it quotes a policy replacing a draft.
    if re.search(
        r"\b(?:group message|student message|group post|rumou?r|whatsapp|unofficial|forwarded|gossip|telegram|chat|ignore (?:previous|all)|student forum|self[- ]reported|hearsay|anonymous message|student claim)\b",
        t,
    ):
        return [], "Informal source"
    status = re.sub(
        r"\b(?:replaces|supersedes|overrides|replacing|superseding) (?:the )?(?:previous |earlier |old )?draft\b",
        "",
        t,
    )
    if re.search(
        r"\b(?:draft|tentative|proposed|superseded|outdated|withdrawn|rescinded|obsolete)\b",
        status,
    ):
        return [], "Draft or inactive"
    if not belongs(t, scope, q):
        return [], "Outside question scope"
    corrected = bool(
        re.search(
            r"\b(correction|corrected|rectified|rectification|corrigendum|erratum|revised record)\b",
            t,
        )
    )
    if corrected:
        # Collapse only explicit replacement expressions. Ambiguous values
        # in separate official corrections still conflict in the resolver.
        number = r"\d+(?:\.\d+)?%?"
        t = re.sub(
            rf"\b(?:was )?{number}\s*,?\s*(?:should (?:read|be)|(?:is )?now|corrected to|updated to|revised to|changed to|→|->)\s*(?=\d)",
            "is ",
            t,
        )
        t = re.sub(
            r"\b(?:earlier|previous|original|old) (?=cgpa|attendance|active backlogs?)",
            "",
            t,
        )
    t = (
        t.replace("no less than", "at least")
        .replace("no greater than", "at most")
        .replace("not more than", "at most")
    )
    t = normalize(t)
    t = re.sub(
        r"\b((?:active )?backlogs?) (?:are |is )?(?:not (?:allowed|permitted|accepted)|prohibited)\b",
        r"zero \1 required",
        t,
    )
    t = re.sub(
        r"\b(?:not more than|up to|no greater than|must be no more than)\b",
        "at most",
        t,
    )
    t = re.sub(r"\b(?:equal to or greater than|no less than)\b", "at least", t)
    t = re.sub(r"\b(?:class of|batch of)\s+(?=\d{4})", "batch ", t)
    t = re.sub(r"\b(?:mechanical engineering|mechanical)\b", "mech", t)
    t = re.sub(r"\binformation technology\b", "it", t)
    t = re.sub(
        r"\b(?:electronics (?:and|&) communication(?: engineering)?)\b", "ece", t
    )
    t = re.sub(
        r"\b(?:computer science(?: (?:and|&) engineering)?|cse (?:and|&) engineering)\b",
        "cse",
        t,
    )
    policy = bool(
        re.search(
            r"\b(policy|eligible branches|criteria|rules?|requires?|required|cutoff|cut-off|minimum|maximum|must|at least|at most|allowed|eligible|eligibility notice|eligibility requirements?|requirements?|permitted|not permitted|limits?)\b|[<>]",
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
            r"from \d+(?:\.\d+)?\s*%? to (?=\d)",
            "",
            t,
        )
    # Resolve an OR-list of branches as one membership test. A mixed
    # disjunction cannot be tested by independently failing each metric.
    code = (
        r"(?:cse|ece|eee|it|mech|civil|aiml|cs|ee|ise|eie|aids|aero|chemical|biotech)"
    )
    branch_cue = re.search(
        r"\b(?:branch(?:es)?|department|streams?|majors?|programmes?)\b", t
    )
    if not branch_cue:
        branch_cue = re.search(
            rf"\b(?:only {code}|{code} (?:or {code} )?(?:students|graduates|candidates|only)|(?:in|from) {code}|{code} (?:and|or) {code})\b",
            t,
        )
    claims = []
    if branch_cue:
        branches = sorted(set(re.findall(rf"\b{code}\b", t)))
        if branches and not re.search(
            r"\b(?:except|excluding|not eligible|ineligible)\b", t
        ):
            claims.append(
                Claim(key, "branch", "in" if policy else "", ",".join(branches), rank)
            )
            t = re.sub(rf"\b({code})\s*,?\s+or (?={code}\b)", r"\1, ", t)
        elif policy and not re.search(
            r"\b(?:all|any) (?:branches|branch|streams?)\b", t
        ):
            claims.append(Claim(key, "unparsed branch", "=", 1, rank))
    if policy and re.search(
        r"\b(?:or|unless|either|waived|waiver|exempt|exception)\b", t
    ):
        return [Claim(key, "manual review", "=", 1, rank)], "Policy needs review"
    if policy and re.search(
        r"\b(?:registration|registered|internship|certification|offer|placed|clearance|dues|citizenship|experience)\b",
        t,
    ):
        claims.append(Claim(key, "manual review", "=", 1, rank))
    if not policy:
        t = re.sub(
            r"\b(?:past|earlier|historical|cleared|resolved|previous|former|old|prior|total cleared) (?:active )?backlogs?\b",
            "history",
            t,
        )
    hits = list(re.finditer(METRICS, t))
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
        prefix = re.split(r"[,;|]|\band\b|।", before)[-1]
        if i and not re.search(r"[,;|]|\band\b|।", before) and re.search(r"\d", before):
            prefix = (
                before.split()[-1]
                if len(re.findall(r"\d+(?:\.\d+)?", before)) > 1
                else ""
            )
        value = r"(zero|none|nil|no|one|two|three|four|five|\d+(?:\.\d+)?)\b"
        pre = re.search(r"\b" + value + r"\s*%?\s*(?:in |of )?$", prefix)
        post = re.match(
            r"[\s:=<>%–-]*(?:(?:is|are|equals|remains|was|has|of|stands at|minimum|maximum|min|max|at least|at most|above|below|count|should be|must be|must have|must|is required to be|cannot exceed|corrected|revised|to)\b[\s:=<>%-]*)*"
            + value,
            after,
        )
        if (
            pre
            and k == "backlogs"
            and re.search(r"\b(?:cleared|resolved|passed)\s*$", prefix[: pre.start()])
        ):
            # The number cleared says nothing about the remaining count.
            continue
        if pre and post and re.match(r"^\s*[:=]", after):
            pre = None
        match = pre or post
        if not match:
            if policy:
                claims.append(Claim(key, "unparsed " + k, "=", 1, rank))
            continue
        v = match[1]
        n = Decimal(
            {
                "zero": 0,
                "none": 0,
                "nil": 0,
                "no": 0,
                "one": 1,
                "two": 2,
                "three": 3,
                "four": 4,
                "five": 5,
            }.get(v, v)
        )
        if (
            (k == "cgpa" and n > 10)
            or (k in {"attendance", "10th", "12th"} and n > 100)
            or (
                k in {"batch", "backlogs", "gap years", "gap year"}
                and n != n.to_integral_value()
            )
            or (k == "batch" and not 1900 <= n <= 2200)
        ):
            if policy:
                claims.append(Claim(key, "unparsed " + k, "=", 1, rank))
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
            elif re.search(r">=|at least|\bmin(?:imum)?\b", local):
                op = ">="
            elif re.search(r">|above|more than", local):
                op = ">"
            elif re.search(r"<|below|less than", local):
                op = "<"
        claims.append(Claim(key, k, op, n, rank))
    if policy and not claims and re.search(r"\b(?:policy|criteria|rules?)\b", t):
        claims.append(Claim(key, "manual review", "=", 1, rank))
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
                    candidates = [
                        (covered | masks[d], tuple(sorted((*path, d))))
                        for d in alternatives
                    ]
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
    checks = []
    final = any(c.rank == 2 for (rule, _), cs in groups.items() if rule for c in cs)
    # Identify the documents fully displaced by a final rule or correction.
    displaced, active = set(), set()
    for (is_rule, _), group in groups.items():
        priority = 2 if is_rule and final else max(c.rank for c in group)
        for item in group:
            (active if item.rank == priority else displaced).add(item.key)
    for key in displaced - active:
        labels[key] = "Replaced policy" if labels[key] == "Policy" else "Earlier record"

    def fmt(v):
        return v if isinstance(v, str) else f"{v:g}"

    def all_ids(d):
        return sorted({key for ids in d.values() for key in ids})

    def add_check(metric, rules, facts, result, comparison):
        trace.append([metric, comparison, result])
        checks.append(
            dict(
                metric=metric,
                requirements=[
                    dict(operator=op, value=fmt(v), ids=sorted(ids))
                    for (op, v), ids in rules.items()
                ],
                observations=[
                    dict(value=fmt(v), ids=sorted(ids)) for (_, v), ids in facts.items()
                ],
                result=result,
            )
        )

    for rule, k in sorted(groups):
        if not rule:
            continue
        rules = top([c for c in groups[rule, k] if not final or c.rank == 2])
        if not rules:
            continue
        facts = top(groups.get((False, k), []))
        if k.startswith("unparsed ") or k == "manual review":
            gaps.append([min(all_ids(rules))])
            add_check(k, rules, {}, "Review", "Unsupported condition")
            # Internal review markers carry no numerical threshold.
            checks[-1]["requirements"] = [dict(ids=all_ids(rules))]
            continue
        if len(rules) > 1:
            gaps.append(proof(list(rules.values())[:2]))
            add_check(k, rules, {}, "Review", "Conflicting rules")
            continue
        (op, n), sources = next(iter(rules.items()))
        if len(facts) != 1:
            gaps.append(proof([sources, *list(facts.values())[:2]]))
            add_check(
                k, rules, facts, "Conflict" if facts else "Missing", f"{op} {fmt(n)}"
            )
            continue
        (_, v), records = next(iter(facts.items()))
        ok = v in n.split(",") if op == "in" else OPS[op](v, n)
        add_check(k, rules, facts, "Pass" if ok else "Fail", f"{fmt(v)} {op} {fmt(n)}")
        if ok:
            passed.extend([sources, records])
        else:
            failures.append(proof([sources, records]))

    def smallest(options):
        return min(options, key=lambda p: (len(p), p))

    if failures:
        decision, ids = "ineligible", smallest(failures)
        basis = "disqualifier"
    elif gaps:
        decision, ids = "insufficient_info", smallest(gaps)
        basis = "unresolved"
    elif passed and (ids := proof(passed)):
        decision, basis = "eligible", "complete"
    else:
        decision = "insufficient_info"
        basis = "proof_limit" if passed else "no_policy"
        # Without a usable rule a conclusive decision is impossible. The wire
        # contract still requires one packet ID. Prefer a relevant observation.
        usable = sorted(k for k in active if labels[k] in ("Record", "Correction"))
        ids = [min(passed[0])] if passed else [usable[0] if usable else min(docs)]
    return {"decision": decision, "evidence": ids}, dict(
        trace=trace, labels=labels, checks=checks, basis=basis
    )
