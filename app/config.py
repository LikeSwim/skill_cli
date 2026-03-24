from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any


def default_repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


@dataclass(slots=True)
class LLMConfig:
    provider: str = "mock"
    model: str = "mock-model"
    temperature: float = 0.0


@dataclass(slots=True)
class ExperimentConfig:
    experiment_name: str = "full"
    benchmark_name: str = "officeqa_mini"
    train_split: str = "train.jsonl"
    val_split: str = "val.jsonl"
    test_split: str = "test.jsonl"
    max_iterations: int = 5
    frontier_size: int = 3
    failure_threshold: float = 0.999
    global_min_delta: float = 0.05
    enable_mre: bool = True
    enable_property: bool = True
    enable_regression: bool = True
    use_llm_proposer: bool = False
    use_llm_builder: bool = False
    num_runs: int = 1
    random_seed: int = 0
    llm: LLMConfig = field(default_factory=LLMConfig)
    output_dir: str = "outputs/officeqa_mini/full"
    global_validation_mode: str = "standard"
    global_validation_repeats: int = 1
    repo_root: Path = field(default_factory=default_repo_root)
    workspace_root: Path | None = None

    def __post_init__(self) -> None:
        self.repo_root = self.repo_root.resolve()
        if self.workspace_root is not None:
            self.workspace_root = self.workspace_root.resolve()

    @property
    def active_root(self) -> Path:
        return self.workspace_root or self.repo_root

    @property
    def benchmark_dir(self) -> Path:
        return self.active_root / "benchmarks" / self.benchmark_name

    def benchmark_split_path(self, split_name: str) -> Path:
        return self.benchmark_dir / split_name

    @property
    def train_split_path(self) -> Path:
        return self.benchmark_split_path(self.train_split)

    @property
    def val_split_path(self) -> Path:
        return self.benchmark_split_path(self.val_split)

    @property
    def test_split_path(self) -> Path:
        return self.benchmark_split_path(self.test_split)

    @property
    def skills_dir(self) -> Path:
        return self.active_root / "skills"

    @property
    def output_root(self) -> Path:
        return (self.repo_root / self.output_dir).resolve()

    @property
    def runs_root(self) -> Path:
        return self.output_root / "runs"

    @property
    def aggregated_root(self) -> Path:
        return self.output_root / "aggregated"

    def run_root(self, run_id: str) -> Path:
        return self.runs_root / run_id

    def with_workspace(self, workspace_root: Path) -> ExperimentConfig:
        return replace(self, workspace_root=workspace_root)


EvolutionConfig = ExperimentConfig


def _load_yaml_like_text(raw_text: str) -> dict[str, Any]:
    stripped = raw_text.strip()
    if not stripped:
        return {}
    try:
        import yaml  # type: ignore

        payload = yaml.safe_load(stripped)
        return payload or {}
    except ModuleNotFoundError:
        return json.loads(stripped)


def load_config(path: str | Path) -> ExperimentConfig:
    config_path = Path(path)
    payload = _load_yaml_like_text(config_path.read_text(encoding="utf-8"))
    llm_payload = payload.get("llm", {})
    return ExperimentConfig(
        experiment_name=payload["experiment_name"],
        benchmark_name=payload["benchmark_name"],
        train_split=payload["train_split"],
        val_split=payload["val_split"],
        test_split=payload["test_split"],
        max_iterations=int(payload["max_iterations"]),
        frontier_size=int(payload["frontier_size"]),
        failure_threshold=float(payload["failure_threshold"]),
        global_min_delta=float(payload["global_min_delta"]),
        enable_mre=bool(payload["enable_mre"]),
        enable_property=bool(payload["enable_property"]),
        enable_regression=bool(payload["enable_regression"]),
        use_llm_proposer=bool(payload["use_llm_proposer"]),
        use_llm_builder=bool(payload["use_llm_builder"]),
        num_runs=int(payload["num_runs"]),
        random_seed=int(payload["random_seed"]),
        llm=LLMConfig(
            provider=llm_payload.get("provider", "mock"),
            model=llm_payload.get("model", "mock-model"),
            temperature=float(llm_payload.get("temperature", 0.0)),
        ),
        output_dir=payload["output_dir"],
        global_validation_mode=payload.get("global_validation_mode", "standard"),
        global_validation_repeats=int(payload.get("global_validation_repeats", 1)),
        repo_root=default_repo_root(),
    )
