# search_persistence

## Current Policy
- Always start with a search action.
- Add `verify_sources` when the current evidence conflicts.
- The low-evidence stopping rule is intentionally absent in the base version.

## Notes
- This skill is expected to evolve by adding persistence guard rails and new regression tests.
