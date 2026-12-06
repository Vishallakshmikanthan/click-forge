# Failures and replacements (honest record)

## Ideation round 1 (10 ideas, discarded)

First ideation batch produced 10 ideas; only 4 survived filtering and the
category spread was insufficient. A second batch of 14 ideas was generated
with a stricter, evidence-demanding judge prompt; that batch is the one in
`ideas_all.json`.

## Generation failures (2026-12-06, local pre-check stage)

Three of the first five selected ideas failed at the **test stage**: after 5
LLM attempts each, the generated tests did not pass against the generated
solution patch (the LLM test-writer kept inventing API surface the patch did
not implement, e.g. `@click.command(section=...)` when the patch only added
group-level sections). They never reached Docker/Harbor validation.

| Idea | Stage | Attempts | Last state (pre/post/suite) |
|---|---|---|---|
| command-group-sections | tests | 5 | pre=FAIL ok, post=FAIL, suite=pass |
| context-env-file-loader | tests | 5 | pre=FAIL ok, post=FAIL, suite=pass |
| deprecated-option-flag | tests | 5 | pre=FAIL ok, post=FAIL, suite=pass |

Per the master prompt (Module 5, step 5), they were **dropped and replaced**
with the next surviving ideas from the list:

| Replacement | Category |
|---|---|
| shell-completion-grouping | shell completion |
| mutually-exclusive-options | option/argument handling |
| regex-param-type | parameter types/validation |

The final five ideas are in `ideas_final.json` with per-idea reasons.

## Earlier engineering failures (fixed in the pipeline, not by hand-editing tasks)

1. LLM-written unified diffs failed `git apply` ("corrupt patch") ->
   switched the solution contract to exact-match find/replace edits.
2. LLM hallucinated `find` snippets when a source file was omitted by the
   150k char context cap -> cap raised to 500k; failures now return the
   closest matching real code verbatim as feedback.
3. Package files were written with Windows CRLF line endings, breaking
   `solve.sh`/`test.sh`/`git apply` inside Linux containers -> all package
   files are written LF, enforced by `.gitattributes`.
4. Harbor `lint` rejected shared verifier mode -> switched to separate
   verifier with the agent's `/app` exported as a Harbor artifact and a
   pristine regression suite baked into the verifier image.
