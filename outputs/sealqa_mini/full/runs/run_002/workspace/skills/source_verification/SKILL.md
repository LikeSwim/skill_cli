# source_verification

## Current Policy
- Extract answer candidates from retrieval text.
- Use the first available source in the base version.
- The base version does not yet enforce multi-source support or unresolved-conflict blocking.

## Expected Evolution Rules
- Prefer higher-reliability sources.
- Require corroboration before passing verification.
- If conflicting evidence remains unresolved, do not mark verification as passed.
## Evolution Update
- handled seal-train-9 (trusted_low_reliability_source)
- Intended fix: Prefer higher-reliability sources before forming an answer candidate.
- Intended fix: Prefer higher-reliability sources before forming an answer candidate.
