"""Tests for model artifact storage (ModelStore)."""
import pytest
from app.registry.model_store import ModelStore


class TestModelStoreChecksum:
    def test_compute_checksum_deterministic(self):
        store = ModelStore.__new__(ModelStore)  # Skip __init__ (no S3 needed)
        data = b"hello world"
        c1 = store.compute_checksum(data)
        c2 = store.compute_checksum(data)
        assert c1 == c2

    def test_compute_checksum_different_data(self):
        store = ModelStore.__new__(ModelStore)
        c1 = store.compute_checksum(b"data1")
        c2 = store.compute_checksum(b"data2")
        assert c1 != c2

    def test_checksum_is_sha256_hex(self):
        store = ModelStore.__new__(ModelStore)
        checksum = store.compute_checksum(b"test")
        assert len(checksum) == 64
        assert all(c in "0123456789abcdef" for c in checksum)


class TestModelStoreKeys:
    def test_model_prefix(self):
        store = ModelStore.__new__(ModelStore)
        prefix = store._model_prefix("my-model", "1.0.0")
        assert prefix == "models/my-model/1.0.0"

    def test_artifact_key(self):
        store = ModelStore.__new__(ModelStore)
        key = store._artifact_key("my-model", "1.0.0", "model.pt")
        assert key == "models/my-model/1.0.0/model.pt"
