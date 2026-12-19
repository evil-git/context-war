# Context War — Codex prompt log

Selected excerpts from the Codex project thread for **Klymb Vibe Coding, Problem 1: Context War**. This is an excerpted prompt log, not a full chat export. Only project prompts are included. The examples and reported benchmarks are synthetic, not official judging results.

## Improve decision and evidence scoring

> The user explicitly asked to improve the existing Context War entry further for first-prize competitiveness. Prioritize decision and minimal evidence quality, not UI redesign. Preserve the current release as baseline. Before edits, freeze roughly 30 novel synthetic challenge cases with expected decision and acceptable minimal evidence sets; include a held-out slice you do not tune on or claim is official/independent. Test alternative policy/record wording, wrong student/drive, corrections and equal-authority conflicts, missing evidence, multiple disqualifiers, distractors and boundary precision. Measure per-case decision and graded evidence with the exact brief formula, compare baseline vs revision, document failures honestly, and fix the highest-impact general failure patterns rather than hardcoding IDs or situations.

## Fix benchmark regressions

> Continue immediately. Fix the held-out regression with a general rule and paired tests, investigate the second remaining misclassification and address it if safe. Rerun benchmark and original suites; report the original hold-out as examined, not independently blind after changes. Add a fresh small frozen challenge slice if practical.

## Verify against new synthetic examples

> User approved final polish: freeze v3, test extra cases whose answer key is kept outside this turn, and create a 45-second judge walkthrough. Do not edit or redeploy in this pass. Run each packet below through the current live public POST API. Use the documented schema and consistently format each listed document in the plain-text content field.

## Fix student and drive scope

> The frozen separately authored 10-packet v3 check found two genuine scope errors: #3 Omar got Omkar’s backlog record (expected insufficient_info; unrelated evidence must not be used), and #8 Mahi/Quill treated the unrelated Quasar policy as conflicting (expected eligible with P and G). User approved fixing genuine findings. Build a small generalized identity/scope correction for student and drive matching; handle partial, overlapping and similar names, disambiguate when metadata is absent, and avoid false exclusions of target records or generic eligible records. No case-ID, example-name, or string hacks.

## Polish the 3D evidence workspace

> New follow-up from the user: polish the UI and make it 3D. Finish and checkpoint the ongoing scoring fix first; do not interrupt or weaken its regression gate. Then improve the same app and production alias with a restrained 3D evidence workspace: use real CSS perspective/transform depth, a layered verdict/evidence stack, and subtle pointer tilt on fine-pointer desktops. Make the hierarchy legible and visually distinctive, not a heavy background or an overlay on the judge's controls. Respect reduced motion, touch, keyboard focus, contrast and no horizontal overflow. Use no new remote dependencies/assets unless clearly needed.

## Complete reversible evidence interactions

> The user asked us to resume automatically after the usage limit. Continue the interrupted Context War polish in this same project. Recover the last turn’s on-disk work, compare to deployed v5, and finish the reversible Test without document action, search, and evidence links. Test the public contract and desktop/mobile/keyboard UX plus benchmark/regression suite. Deploy to the same free Vercel project only if the complete release is verified without regressions, keep v5 recoverable, and upload a matching audited source ZIP.

For what Codex generated, how tests were run and their limitations, see [AI_USE.md](AI_USE.md) and [RESULTS.md](RESULTS.md).
