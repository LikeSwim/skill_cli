from __future__ import annotations

import unittest

from core.types import ProgramState, SkillRef
from evolution.builder import build_patch
from evolution.executor import collect_failures, run_program_on_split
from evolution.proposer import propose_edit
from llm.client import build_llm_client
from tests.support import make_repo_copy, make_test_config


class LLMFallbackTests(unittest.TestCase):
    def test_proposer_and_builder_fallback_to_rule_mode(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)
        config = make_test_config(
            repo_root,
            use_llm_proposer=True,
            use_llm_builder=True,
            experiment_name="llm_fallback",
        )
        invalid_llm = build_llm_client(config, force_invalid_mock=True)

        program = ProgramState(
            program_id="program-0",
            iteration=0,
            benchmark="officeqa_mini",
            skills=[
                SkillRef(name="numeric_extraction", root_dir="skills/numeric_extraction"),
                SkillRef(
                    name="economic_timeseries_analysis",
                    root_dir="skills/economic_timeseries_analysis",
                ),
            ],
        )
        results = run_program_on_split(
            program,
            repo_root / "benchmarks" / "officeqa_mini" / "train.jsonl",
            repo_root=repo_root,
        )
        failure = collect_failures(results)[0]

        proposal = propose_edit(failure, [], program.skills, config, llm_client=invalid_llm)
        artifact = build_patch(
            proposal,
            failure,
            repo_root=repo_root,
            config=config,
            llm_client=invalid_llm,
        )

        self.assertEqual(proposal.mode, "fallback_rule")
        self.assertEqual(artifact.mode, "fallback_rule")
        self.assertIn(proposal.target_skill, {"numeric_extraction", "economic_timeseries_analysis"})
