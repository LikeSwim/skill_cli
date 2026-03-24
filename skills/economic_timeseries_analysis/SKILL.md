# economic_timeseries_analysis

## Purpose
- Answer small structured economic time-series questions from benchmark metadata.

## Current Policy
- Support `growth_rate` and `inflation_adjust`.
- Always emit an `answer` plus an `intermediate` record.
- The base version intentionally uses a legacy growth path and does not align series by named periods.

## Outputs
- `answer`
- `intermediate.operation`
- `intermediate.inputs`
- `intermediate.result`
