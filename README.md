# Test-Carrying Skill Evolution

This repository is a compact experiment framework for studying skill-level autonomous improvement with test-carrying patches.

Core loop:

`failure -> proposal -> test-carrying patch -> skill-local CI -> global validation -> frontier update`

## What Is Implemented

- two structured mini benchmarks:
  - `officeqa_mini`
  - `sealqa_mini`
- four editable skills:
  - `numeric_extraction`
  - `economic_timeseries_analysis`
  - `search_persistence`
  - `source_verification`
- proposer / builder with two modes:
  - rule-based
  - LLM-based with automatic fallback
- skill-local CI:
  - MRE
  - property
  - regression
- CI ablations, repeated runs, aggregation, and table export

## Directory Layout

```text
app/            CLI and config loading
configs/        OfficeQA and SealQA configs plus ablations
core/           Typed state and frontier helpers
evolution/      Executor, proposer, builder, CI, admission, loop
llm/            Client abstraction, schemas, and prompt templates
ci/             MRE / property / regression runners
skills/         Editable skills and their local test assets
benchmarks/     officeqa_mini and sealqa_mini
experiments/    Suite runner, analysis, aggregation, table export
outputs/        Per-run logs plus aggregated summaries
tests/          Unit and smoke tests
```

## Benchmarks

### `officeqa_mini`

A small OfficeQA-style structured benchmark with:

- `numeric_extraction`
- `timeseries_analysis`

Each sample includes:

- `question`
- `context`
- `answer`
- `task_type`
- `metadata`

### `sealqa_mini`

A small SealQA-style retrieval benchmark with:

- `search_persistence`
- `source_verification`

Each sample includes:

- `question`
- `retrievals`
- `answer`
- `task_type`
- `metadata`

The retrievals intentionally include noise, conflict, and low-reliability sources so the loop has search-related failures to repair.

## Skills

### `numeric_extraction`

- extracts a field-specific number from compact economic text
- aligns on field, period, and expected unit

### `economic_timeseries_analysis`

- computes growth and inflation-adjusted values
- returns both final answer and structured intermediate state

### `search_persistence`

- decides whether the system can conclude or should keep searching
- tracks evidence count, query expansion, and continuation behavior

### `source_verification`

- selects sources for answer verification
- prefers reliable sources and handles conflict / corroboration logic

Each skill contains:

- `SKILL.md`
- `scripts/skill.py`
- `tests/mre_cases.jsonl`
- `tests/property_specs.yaml`
- `tests/regression_bucket.jsonl`
- `ci.yaml`

## Configuration System

Experiments start from `configs/*.yaml`. These files are JSON-compatible YAML so they work with `pyyaml` when available or standard-library JSON fallback otherwise.

Config fields include:

- benchmark and split names
- iteration and frontier settings
- CI ablation toggles
- rule-based vs LLM-based proposer / builder toggles
- repeated-run settings
- global validation mode
- output directory
- LLM provider / model / temperature

Provided config families:

- OfficeQA:
  - `configs/officeqa_full.yaml`
  - `configs/officeqa_no_mre.yaml`
  - `configs/officeqa_no_property.yaml`
  - `configs/officeqa_no_regression.yaml`
  - `configs/officeqa_stronger_global.yaml`
- SealQA:
  - `configs/sealqa_full.yaml`
  - `configs/sealqa_no_mre.yaml`
  - `configs/sealqa_no_property.yaml`
  - `configs/sealqa_no_regression.yaml`
  - `configs/sealqa_stronger_global.yaml`

## Rule-Based and LLM-Based Modes

`evolution/proposer.py` and `evolution/builder.py` support both rule-based and LLM-based execution.

Rule-based mode:

- deterministic
- no external dependency
- default path for reproducible first runs

LLM-based mode:

- uses `llm/client.py`
- reads prompt templates from `llm/prompts/`
- expects strict structured JSON
- builder asks for a patch plan, not a full rewritten Python file

If `LLM_API_KEY` is absent, the framework automatically falls back to `MockLLMClient`.

## Fallback Mechanism

If LLM output is missing, invalid, or cannot be parsed:

- proposer falls back to rule mode and records `proposer_mode = "fallback_rule"`
- builder falls back to rule mode and records `builder_mode = "fallback_rule"`

This keeps the full pipeline runnable even without external LLM access.

## Test-Carrying Patch Mechanism

The builder changes both skill logic and local test assets.

For example, a `search_persistence` repair can:

- add a rule to `SKILL.md` saying evidence below threshold cannot conclude
- append an MRE where the first retrieval round is insufficient
- append properties like `insufficient_evidence_blocks_conclusion`
- append regression cases for stable search behavior

For `source_verification`, a repair can:

- add a rule requiring multi-source corroboration
- append a conflicting-source MRE
- append properties like `preferred_source_reliability_check`
- append regression cases for reliable-source selection

Candidate programs must pass enabled local CI checks before they can pass admission.

## Running

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

Run one OfficeQA experiment:

```bash
python3 -m app.main --config configs/officeqa_full.yaml --run-id run_dev
```

Run one SealQA experiment:

```bash
python3 -m app.main --config configs/sealqa_full.yaml --run-id run_dev
```

Run repeated OfficeQA runs:

```bash
python3 -m app.main --suite --config configs/officeqa_full.yaml
```

Run repeated SealQA runs:

```bash
python3 -m app.main --suite --config configs/sealqa_full.yaml
```

Run a suite directly:

```bash
python3 -m experiments.run_suite --config configs/sealqa_full.yaml
```

Analyze one run:

```bash
python3 -m experiments.analyze_results --run-root outputs/sealqa_mini/full/runs/run_001
```

Aggregate repeated runs:

```bash
python3 -m experiments.aggregate_runs --config configs/officeqa_full.yaml
python3 -m experiments.aggregate_runs --config configs/sealqa_full.yaml
```

## Exporting Tables

Export one benchmark table:

```bash
python3 -m experiments.export_tables \
  --output-root outputs/officeqa_mini/aggregated \
  --summary "Full=outputs/officeqa_mini/full/aggregated/aggregate_summary.json" \
  --summary "w/o MRE=outputs/officeqa_mini/no_mre/aggregated/aggregate_summary.json" \
  --summary "w/o Property=outputs/officeqa_mini/no_property/aggregated/aggregate_summary.json" \
  --summary "w/o Regression=outputs/officeqa_mini/no_regression/aggregated/aggregate_summary.json" \
  --summary "Stronger Global=outputs/officeqa_mini/stronger_global/aggregated/aggregate_summary.json"
```

Export both benchmark tables plus a combined table:

```bash
python3 -m experiments.export_tables \
  --combined-summary "officeqa_mini:Full=outputs/officeqa_mini/full/aggregated/aggregate_summary.json" \
  --combined-summary "officeqa_mini:w/o MRE=outputs/officeqa_mini/no_mre/aggregated/aggregate_summary.json" \
  --combined-summary "sealqa_mini:Full=outputs/sealqa_mini/full/aggregated/aggregate_summary.json" \
  --combined-summary "sealqa_mini:w/o MRE=outputs/sealqa_mini/no_mre/aggregated/aggregate_summary.json"
```

This produces:

- `outputs/officeqa_mini/aggregated/main_table.md`
- `outputs/sealqa_mini/aggregated/main_table.md`
- `outputs/combined/combined_main_table.md`

## Ablations

The main ablations are controlled by config switches:

- `enable_mre`
- `enable_property`
- `enable_regression`

Global validation can also be strengthened with:

- `global_validation_mode: stronger`
- `global_validation_repeats: N`

## Repeated Runs and Outputs

Each run is saved under:

`outputs/<benchmark>/<experiment>/runs/<run_id>/`

Artifacts include:

- per-iteration JSON files
- `summary.json`
- `scores.csv`

Repeated-run aggregation is written to:

`outputs/<benchmark>/<experiment>/aggregated/aggregate_summary.json`

## Current Limitations

- only editing existing skills is supported
- benchmarks are still small mini subsets
- retrieval scoring is simplified but internally consistent
- LLM patch synthesis is constrained to structured patch plans
- execution still uses deterministic skill dispatch rather than a general agent
- SealQA support is intentionally minimal and designed as an extension point

## Extending Further

To replace the current mock or simple LLM path with a real model backend:

1. implement the provider-specific HTTP layer in `llm/client.py`
2. keep outputs aligned with `llm/schemas.py`
3. refine prompt templates in `llm/prompts/`
4. preserve the deterministic local writer in `evolution/builder.py`
5. keep fallback enabled so experiments remain reproducible

The executor / proposer / builder / CI separation is also the intended insertion point for larger SealQA-style datasets or more general search agents.
