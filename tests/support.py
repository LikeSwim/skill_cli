from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from app.config import ExperimentConfig


def make_repo_copy() -> tuple[tempfile.TemporaryDirectory[str], Path]:
    temp_dir = tempfile.TemporaryDirectory()
    tmp_root = Path(temp_dir.name)
    source_root = Path(__file__).resolve().parents[1]
    repo_root = tmp_root / "repo_copy"
    repo_root.mkdir()
    shutil.copytree(source_root / "skills", repo_root / "skills")
    shutil.copytree(source_root / "benchmarks", repo_root / "benchmarks")
    return temp_dir, repo_root


def make_test_config(
    repo_root: Path,
    *,
    benchmark_name: str = "officeqa_mini",
    experiment_name: str = "full",
    output_dir: str | None = None,
    max_iterations: int = 2,
    num_runs: int = 1,
    enable_mre: bool = True,
    enable_property: bool = True,
    enable_regression: bool = True,
    use_llm_proposer: bool = False,
    use_llm_builder: bool = False,
    global_validation_mode: str = "standard",
    global_validation_repeats: int = 1,
) -> ExperimentConfig:
    return ExperimentConfig(
        experiment_name=experiment_name,
        benchmark_name=benchmark_name,
        max_iterations=max_iterations,
        num_runs=num_runs,
        enable_mre=enable_mre,
        enable_property=enable_property,
        enable_regression=enable_regression,
        use_llm_proposer=use_llm_proposer,
        use_llm_builder=use_llm_builder,
        global_validation_mode=global_validation_mode,
        global_validation_repeats=global_validation_repeats,
        output_dir=output_dir or f"outputs/{benchmark_name}/{experiment_name}",
        repo_root=repo_root,
    )
