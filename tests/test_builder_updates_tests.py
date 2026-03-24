from __future__ import annotations

import unittest

from core.types import ProgramState, SkillRef
from evolution.builder import build_patch
from evolution.executor import collect_failures, run_program_on_split
from evolution.proposer import propose_edit
from llm.client import MockLLMClient
from tests.support import make_repo_copy, make_test_config


class BuilderPatchTests(unittest.TestCase):
    def test_builder_updates_test_assets_for_failure(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)
        config = make_test_config(repo_root)

        program = ProgramState(
            program_id="program-0",
            iteration=0,
            benchmark="officeqa_mini",
            skills=[SkillRef(name="numeric_extraction", root_dir="skills/numeric_extraction")],
        )
        results = run_program_on_split(
            program,
            repo_root / "benchmarks" / "officeqa_mini" / "train.jsonl",
            repo_root=repo_root,
        )
        failure = collect_failures(results)[0]
        proposal = propose_edit(failure, [], program.skills, config, llm_client=MockLLMClient())

        mre_path = repo_root / "skills" / proposal.target_skill / "tests" / "mre_cases.jsonl"
        property_path = repo_root / "skills" / proposal.target_skill / "tests" / "property_specs.yaml"
        regression_path = repo_root / "skills" / proposal.target_skill / "tests" / "regression_bucket.jsonl"
        skill_doc_path = repo_root / "skills" / proposal.target_skill / "SKILL.md"

        original_mre = mre_path.read_text(encoding="utf-8")
        original_property = property_path.read_text(encoding="utf-8")
        original_regression = regression_path.read_text(encoding="utf-8")
        original_doc = skill_doc_path.read_text(encoding="utf-8")

        artifact = build_patch(
            proposal,
            failure,
            repo_root=repo_root,
            config=config,
            llm_client=MockLLMClient(),
        )

        self.assertIn("test assets", artifact.summary)
        self.assertNotEqual(mre_path.read_text(encoding="utf-8"), original_mre)
        self.assertNotEqual(property_path.read_text(encoding="utf-8"), original_property)
        self.assertNotEqual(regression_path.read_text(encoding="utf-8"), original_regression)
        self.assertNotEqual(skill_doc_path.read_text(encoding="utf-8"), original_doc)
