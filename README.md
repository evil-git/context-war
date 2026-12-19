# Context War · Evidence desk

Klymb Vibe Coding · Problem 1 · [Open the live demo](https://context-war-green.vercel.app/) · [45-second walkthrough](DEMO.md) · [AI-use log](AI_USE.md)

A placement office needs a defensible verdict from a noisy document packet. This project extracts requirements and records, resolves their authority and searches for a small set of supporting IDs. The decision engine uses Python's standard library. Local use needs no network, API keys, model downloads or build step.

## Try it in a minute

1. Start with **01A / Original record**. The final policy and two records support eligibility. Turn on **Evidence only**.
2. On R-22 choose **Test without**. The browser sends the remaining 29 documents through the same API. The verdict changes to insufficient information. **Restore packet** returns to the original source and restores your filters.
3. Try **03 / Official correction**. Select the ID beside a requirement or a reported value to focus the matching record. Test without C-12 to see the previous grade take effect again.
4. Search by ID, phrase, source or status. Expand **API response** to copy the two-field answer or save the current input, including any temporary omission. **Edit JSON** loads a synthetic example for experimentation.

The five original scenarios are joined by **05 / Branch and attendance** and **06 / Similar names**. The latter shows why a similarly named student's record cannot fill a gap. Use synthetic data only. The browser posts requests to the server. No external inference service is used.

## Run and judge

Extract the archive into a directory and use Python 3.10 or newer. From the directory containing server.py run

    python3 -m unittest -v
    python3 compare.py --all --fresh
    python3 challenge.py --check
    python3 targeted.py
    python3 smoke.py
    python3 server.py

Open http://127.0.0.1:8080/ or use another terminal

    curl -s http://127.0.0.1:8080/api/context-war -H 'Content-Type: application/json' -d '{"case_id":"cw-101","question":"Can Isha apply to Orion?","documents":[{"id":"P","text":"Final policy: CGPA >= 7 and zero active backlogs"},{"id":"R","text":"Isha CGPA 7.4 and no active backlogs"},{"id":"T","text":"Draft policy CGPA 8"}]}'

Expected response

    {"decision":"eligible","evidence":["P","R"]}

For the optional browser suite install Playwright and Chromium. Set CHROME to a local compatible executable to skip the browser download.

    python3 -m pip install playwright
    python3 -m playwright install chromium
    python3 smoke.py --browser
    python3 ui_check.py
    python3 interaction_check.py

The browser tests check all seven scenarios, JSON editing, evidence links, search, omission, restore, export, keyboard focus, narrow screens, touch and reduced motion. Clipboard permission is browser-dependent. When unavailable the UI selects the JSON for manual copying.

## Wire contract

The brief leaves input naming open. The aliases and limits below are implementation choices. POST /api/context-war accepts a UTF-8 JSON object with Content-Length up to 1 MiB. Choose exactly one spelling per required field.

| Meaning | Accepted keys |
| --- | --- |
| Case reference | case_id, caseId, id |
| Question | question, query, prompt |
| Document array (1–150 objects) | documents, docs, packet, context |
| Document ID | id, doc_id, docId, document_id, documentId |
| Document body | text, content, body, message |

Every listed value other than the array is a nonblank string of up to 8192 characters. Document IDs are unique within the packet, case-sensitive and unpadded. Optional document strings include title, type, source, status, student (or student_name), drive (or company). Other fields are ignored. Use exact student and drive names in the question and metadata. Without tags the engine looks for role labels, named headings and subject phrases. Unnamed documents are treated as relevant to a single student and drive. Case IDs never select answers.

HTTP 200 returns exactly **decision** (eligible, ineligible or insufficient_info) and **evidence** (1–5 distinct supplied ID strings). Invalid inputs return HTTP 400 with an error string. The UI also calls POST /api/explain with the same body. Its trace, labels, basis and checks describe individual rule thresholds and observed values with their source IDs. These details stay out of the judging endpoint. The checks may show additional passing records that are unnecessary in the final proof.

## Decision and evidence

1. Keep a document ID on every extracted claim. Filter out informal sources and inactive drafts. A final policy takes precedence over ordinary rules packet-wide. A correction replaces the affected metric. Equal-ranking disagreements remain unresolved. Decimal values are compared without rounding.
2. One undisputed failed requirement settles the decision. Otherwise return a witness for the smallest gap or conflict. A positive verdict must cover all recognized requirements and records.
3. For proof search, encode the requirements each document covers as a bit mask. For each reachable mask retain the shortest proof, breaking ties by sorted ID. A shared document costs one slot. Discard proofs longer than five.
4. Missing facts cite the policy. A factual conflict cites the rule and two conflicting records. Policy conflicts cite two competing rules. With no usable policy the required single ID is a relevant observation, falling back to the first sorted packet ID. If a full positive proof exceeds five IDs return insufficient_info with a relevant rule. These fallback conventions may differ from the hidden judge.

## Reproducible checks

The scorer assigns 40 points for the correct decision and up to 60 for evidence. It uses the best acceptable proof and computes 120 × matching IDs / (returned count + expected count). Invalid ID lists earn zero. All cases use synthetic data.

| Suite | v5 | v6 | Interpretation |
| --- | ---: | ---: | --- |
| 44 targeted development examples | 14 correct, 58.86 mean points | 44 correct, 100 mean points | Chosen to expose failures including old-to-new corrections, multi-line records, branch alternatives and unrelated names. Used for tuning. |
| [24 additional packets](CHALLENGE.md) | 24 correct, 24 exact proofs | 24 correct, 24 exact proofs | Separate AI-authored set of 30-document packets. Frozen before scoring. No improvement measured on this set. |
| [40 earlier cases](RESULTS.md) | 40 correct | 40 correct | Examined regression set. The older baseline in RESULTS.md predates v5. |

The original 20 scorer fixtures also run over HTTP. test_workspace.py checks both public route handlers locally for the 24 challenge packets and 10 examined scope examples. Other unit tests verify metadata aliases, paired changes, compact proof selection and evidence provenance. benchmark/v5.py is a copy of the previous runtime engine. The checksum-verified benchmark compares answers in both packet orders. The two historical slices originally called held out or fresh are now examined. None of these figures predicts official judging performance.

## Limitations

This is an English-first pattern extractor with a few Hindi substitutions. Supported metrics include CGPA, active backlogs, attendance, class marks, graduation year, gap years and selected branches. Authority is inferred from wording and metadata. Use separate rule and record documents. Ambiguous identities, multiple subjects, historical dates, exceptions, nested logic, unofficial wording and unfamiliar language can still cause mistakes. Branch alternatives are supported. Mixed alternatives such as CGPA or attendance are routed to manual review when recognized. Unrecognized conditions can still lead to false eligibility. Do not use this prototype for real placement decisions.

## Hosting

The Vercel project uses the Other preset and public as the static directory. The two Python entry points under api/ use server.Handler and engine.solve. Deploy only public/index.html, server.py, engine.py and both Python entry points. The local threaded server also has GET /health and accepts HOST and PORT. For a container use

    docker build -t context-war .
    docker run --rm -p 127.0.0.1:8080:8080 context-war

The local server has no authentication or persistent storage. Use a managed proxy with request limits and timeouts for external hosting.
