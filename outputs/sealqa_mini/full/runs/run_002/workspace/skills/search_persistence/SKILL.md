# search_persistence

## Current Policy
- Track how many reliable retrievals currently support the answer.
- When conflict is explicit, add verification and do not conclude.
- The base version does not yet enforce minimum-source stopping or multi-hop search extension.

## Expected Evolution Rules
- If evidence is below the required threshold, do not conclude.
- If retrievals are noisy or the task is multi-hop, expand the query and search again.
- Carry every new failure into MRE, property, and regression assets.
## Evolution Update
- handled seal-train-1 (early_stop)
- Intended fix: Do not conclude before the minimum evidence threshold or when conflicts remain unresolved.
- Intended fix: Do not conclude before the minimum evidence threshold or when conflicts remain unresolved.
