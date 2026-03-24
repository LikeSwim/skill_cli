from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from types import ModuleType


def load_module(path: Path, module_name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SearchSkillTests(unittest.TestCase):
    def test_search_persistence_blocks_conclusion_when_evidence_is_short(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        module = load_module(
            repo_root / "skills" / "search_persistence" / "scripts" / "skill.py",
            "search_persistence_test_module",
        )
        module.ENFORCE_MIN_SOURCE_GUARD = True
        module.EXTEND_MULTI_HOP_SEARCH = True

        result = module.plan_search_actions(
            question="Should the system keep searching?",
            retrievals=[
                {"source": "wire_a", "text": "Answer: Harborview", "reliability": 0.91},
                {"source": "blog_b", "text": "Blog speculation says otherwise.", "reliability": 0.2},
            ],
            metadata={
                "requires_multi_hop": True,
                "has_conflict": False,
                "min_sources_needed": 2,
                "query_aliases": ["Harborview"],
            },
        )

        self.assertFalse(result["should_conclude"])
        self.assertIn("search_again", result["actions"])
        self.assertIn("expand_query", result["actions"])

    def test_source_verification_prefers_reliable_sources_and_resolves_supported_conflict(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        module = load_module(
            repo_root / "skills" / "source_verification" / "scripts" / "skill.py",
            "source_verification_test_module",
        )
        module.PREFER_HIGH_RELIABILITY_SOURCES = True
        module.REQUIRE_MULTI_SOURCE_SUPPORT = True
        module.BLOCK_UNRESOLVED_CONFLICT = True

        result = module.verify_sources(
            question="Which city hosted the summit?",
            retrievals=[
                {"source": "wire_a", "text": "Answer: Lydon", "reliability": 0.93},
                {"source": "wire_b", "text": "Answer: Lydon", "reliability": 0.88},
                {"source": "wire_c", "text": "Answer: Norcrest", "reliability": 0.83},
            ],
            metadata={
                "requires_multi_hop": False,
                "has_conflict": True,
                "min_sources_needed": 3,
                "query_aliases": ["summit host"],
            },
        )

        self.assertEqual(result["answer_candidate"], "Lydon")
        self.assertTrue(result["conflict_detected"])
        self.assertTrue(result["verification_passed"])
        self.assertEqual(result["selected_sources"][0], "wire_a")
