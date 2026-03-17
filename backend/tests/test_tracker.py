"""Tests for experiment tracking: run logging, metrics, params."""
import pytest
from unittest.mock import MagicMock
from app.experiments.tracker import _collect_system_info


class TestSystemInfo:
    def test_collect_system_info(self):
        info = _collect_system_info()
        assert "python_version" in info
        assert "platform" in info
        assert "machine" in info
        assert isinstance(info, dict)

    def test_system_info_has_numpy_version(self):
        info = _collect_system_info()
        assert "numpy_version" in info
