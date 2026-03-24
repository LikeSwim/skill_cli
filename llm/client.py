from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from typing import Any

from app.config import ExperimentConfig


class BaseLLMClient(ABC):
    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str, schema_name: str) -> dict[str, Any]:
        raise NotImplementedError


class MockLLMClient(BaseLLMClient):
    def __init__(self, valid_json: bool = True) -> None:
        self.valid_json = valid_json

    def generate_json(self, system_prompt: str, user_prompt: str, schema_name: str) -> dict[str, Any]:
        del system_prompt
        if not self.valid_json:
            raise ValueError("mock client produced invalid JSON")

        if schema_name == "ProposalSchema":
            if "source_verification" in user_prompt:
                return {
                    "mode": "llm",
                    "target_skill": "source_verification",
                    "failure_family": "trusted_low_reliability_source",
                    "intended_fix": "Prefer higher-reliability sources and block unresolved conflicts.",
                    "expected_side_effects": ["May delay answers until corroboration exists."],
                    "required_test_updates": ["mre", "property", "regression"],
                    "target_files": [
                        "skills/source_verification/SKILL.md",
                        "skills/source_verification/scripts/skill.py",
                        "skills/source_verification/tests/mre_cases.jsonl",
                        "skills/source_verification/tests/property_specs.yaml",
                        "skills/source_verification/tests/regression_bucket.jsonl",
                    ],
                }
            if "search_persistence" in user_prompt:
                return {
                    "mode": "llm",
                    "target_skill": "search_persistence",
                    "failure_family": "insufficient_search_depth",
                    "intended_fix": "Continue searching until the evidence threshold is met and expand the query when retrievals are noisy.",
                    "expected_side_effects": ["May increase search depth before concluding."],
                    "required_test_updates": ["mre", "property", "regression"],
                    "target_files": [
                        "skills/search_persistence/SKILL.md",
                        "skills/search_persistence/scripts/skill.py",
                        "skills/search_persistence/tests/mre_cases.jsonl",
                        "skills/search_persistence/tests/property_specs.yaml",
                        "skills/search_persistence/tests/regression_bucket.jsonl",
                    ],
                }
            task_type = "timeseries_analysis" if "timeseries_analysis" in user_prompt else "numeric_extraction"
            if task_type == "numeric_extraction":
                return {
                    "mode": "llm",
                    "target_skill": "numeric_extraction",
                    "failure_family": "wrong_field",
                    "intended_fix": "Prefer mentions aligned with the requested field and period.",
                    "expected_side_effects": ["May increase selection strictness."],
                    "required_test_updates": ["mre", "regression"],
                    "target_files": [
                        "skills/numeric_extraction/SKILL.md",
                        "skills/numeric_extraction/scripts/skill.py",
                        "skills/numeric_extraction/tests/mre_cases.jsonl",
                        "skills/numeric_extraction/tests/property_specs.yaml",
                        "skills/numeric_extraction/tests/regression_bucket.jsonl",
                    ],
                }
            return {
                "mode": "llm",
                "target_skill": "economic_timeseries_analysis",
                "failure_family": "bad_alignment",
                "intended_fix": "Align series points to the requested periods before computing growth.",
                "expected_side_effects": ["May tighten handling of mislabeled series."],
                "required_test_updates": ["mre", "property", "regression"],
                "target_files": [
                    "skills/economic_timeseries_analysis/SKILL.md",
                    "skills/economic_timeseries_analysis/scripts/skill.py",
                    "skills/economic_timeseries_analysis/tests/mre_cases.jsonl",
                    "skills/economic_timeseries_analysis/tests/property_specs.yaml",
                    "skills/economic_timeseries_analysis/tests/regression_bucket.jsonl",
                ],
            }

        if schema_name == "BuilderPatchPlanSchema":
            return {
                "mode": "llm",
                "skill_md_append": [
                    "- Add a structured rule derived from the failure and carry it into local CI.",
                    "- Include retrieval-aware checks when the task depends on search behavior.",
                ],
                "script_patch_notes": [
                    "Enable the deterministic improvement path for the target skill.",
                ],
                "new_mre_cases": [],
                "new_property_specs": [],
                "new_regression_cases": [],
            }

        raise ValueError(f"unsupported schema: {schema_name}")


class OpenAICompatibleClient(BaseLLMClient):
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.0,
    ) -> None:
        self.base_url = base_url or os.getenv("LLM_BASE_URL", "").rstrip("/")
        self.api_key = api_key or os.getenv("LLM_API_KEY", "")
        self.model = model or os.getenv("LLM_MODEL", "")
        self.temperature = temperature

    def generate_json(self, system_prompt: str, user_prompt: str, schema_name: str) -> dict[str, Any]:
        if not self.base_url or not self.api_key or not self.model:
            raise ValueError("missing OpenAI-compatible client settings")

        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt + f"\nReturn JSON for schema: {schema_name}."},
            ],
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise ValueError(f"llm request failed: {exc}") from exc

        content = raw["choices"][0]["message"]["content"]
        return json.loads(content)


def build_llm_client(config: ExperimentConfig, force_invalid_mock: bool = False) -> BaseLLMClient:
    api_key = os.getenv("LLM_API_KEY", "")
    if config.llm.provider != "mock" and api_key:
        return OpenAICompatibleClient(
            base_url=os.getenv("LLM_BASE_URL"),
            api_key=api_key,
            model=os.getenv("LLM_MODEL", config.llm.model),
            temperature=config.llm.temperature,
        )
    return MockLLMClient(valid_json=not force_invalid_mock)
