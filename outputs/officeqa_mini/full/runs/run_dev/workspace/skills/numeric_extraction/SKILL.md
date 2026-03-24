# numeric_extraction

## Purpose
- Extract a structured numeric answer from short OfficeQA-style economic text.

## Current Policy
- Parse all numeric mentions in the context.
- In the base version, candidate ranking is intentionally shallow.
- Later evolution can enable field-aware, period-aware, and expected-unit-aware selection.

## Inputs
- `context`
- `field`
- `period`
- `expected_unit`

## Outputs
- `value`
- `unit`
- `period`
- `source_span`
## Evolution Update
- handled office-train-2 (wrong_field)
- Intended fix: Bias candidate selection toward the requested field tokens.
- Intended fix: Bias candidate selection toward the requested field tokens.
