# Manual fixes

**None.** No task package was edited by hand. Every problem found during
development (patch format, context truncation, CRLF line endings, verifier
mode, task.toml author schema) was fixed in the pipeline code
(`clickforge/`) so regeneration reproduces the result. The full list of
pipeline-level fixes is in `evidence/failures.md`.
