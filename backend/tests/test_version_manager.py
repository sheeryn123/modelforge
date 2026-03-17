"""Tests for version management: semver parsing, comparison, sorting."""
import pytest
from app.registry.version_manager import (
    SemanticVersion,
    VersionManager,
    compare_versions,
    parse_version,
)


class TestSemanticVersion:
    def test_parse_valid_semver(self):
        sv = parse_version("1.2.3")
        assert sv == SemanticVersion(1, 2, 3)

    def test_parse_invalid_semver(self):
        assert parse_version("v1.0") is None
        assert parse_version("latest") is None
        assert parse_version("1.0.0-beta") is None

    def test_string_representation(self):
        sv = SemanticVersion(2, 3, 4)
        assert str(sv) == "2.3.4"

    def test_comparison(self):
        assert SemanticVersion(1, 0, 0) < SemanticVersion(1, 0, 1)
        assert SemanticVersion(1, 0, 0) < SemanticVersion(1, 1, 0)
        assert SemanticVersion(1, 0, 0) < SemanticVersion(2, 0, 0)

    def test_bump_major(self):
        sv = SemanticVersion(1, 2, 3)
        assert sv.bump_major() == SemanticVersion(2, 0, 0)

    def test_bump_minor(self):
        sv = SemanticVersion(1, 2, 3)
        assert sv.bump_minor() == SemanticVersion(1, 3, 0)

    def test_bump_patch(self):
        sv = SemanticVersion(1, 2, 3)
        assert sv.bump_patch() == SemanticVersion(1, 2, 4)


class TestVersionComparison:
    def test_semver_comparison(self):
        assert compare_versions("1.0.0", "1.0.1") == -1
        assert compare_versions("2.0.0", "1.9.9") == 1
        assert compare_versions("1.0.0", "1.0.0") == 0

    def test_lexicographic_fallback(self):
        assert compare_versions("alpha", "beta") == -1
        assert compare_versions("z", "a") == 1


class TestVersionManagerSort:
    def test_sort_semver(self):
        mgr = VersionManager()
        versions = ["1.2.0", "1.0.0", "2.0.0", "1.1.0"]
        sorted_v = mgr.sort_versions(versions)
        assert sorted_v == ["1.0.0", "1.1.0", "1.2.0", "2.0.0"]

    def test_sort_mixed(self):
        mgr = VersionManager()
        versions = ["1.0.0", "beta", "2.0.0", "alpha"]
        sorted_v = mgr.sort_versions(versions)
        assert sorted_v == ["1.0.0", "2.0.0", "alpha", "beta"]

    def test_stage_transitions(self):
        mgr = VersionManager()
        graph = mgr.STAGE_GRAPH
        assert "staging" in graph["development"]
        assert "production" in graph["staging"]
        assert "archived" in graph["production"]
        assert "development" in graph["archived"]
        assert "production" not in graph["development"]
