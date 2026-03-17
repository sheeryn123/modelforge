"""Tests for inference engine: model loading, prediction, caching."""
import numpy as np
import pytest
from app.serving.inference_engine import InferenceSession
from app.serving.model_cache import ModelCache


class TestInferenceSessionSklearn:
    def test_sklearn_predict(self):
        from sklearn.linear_model import LogisticRegression
        model = LogisticRegression()
        X = np.random.randn(100, 4)
        y = (X[:, 0] > 0).astype(int)
        model.fit(X, y)

        session = InferenceSession(
            model=model,
            framework="sklearn",
            model_name="test-model",
            version="1.0.0",
        )

        inputs = np.random.randn(5, 4).tolist()
        result = session.predict(inputs)
        assert len(result) == 5

    def test_sklearn_predict_proba(self):
        from sklearn.linear_model import LogisticRegression
        model = LogisticRegression()
        X = np.random.randn(100, 4)
        y = (X[:, 0] > 0).astype(int)
        model.fit(X, y)

        session = InferenceSession(
            model=model,
            framework="sklearn",
            model_name="test-model",
            version="1.0.0",
        )

        inputs = np.random.randn(5, 4)
        result = session.predict(inputs, params={"predict_proba": True})
        assert len(result) == 5
        assert len(result[0]) == 2  # Binary classification


class TestModelCache:
    def test_put_and_get(self):
        cache = ModelCache(max_size_mb=100, ttl_seconds=3600)
        cache.put("key1", "model_obj", size_bytes=1024)
        assert cache.get("key1") == "model_obj"

    def test_miss_returns_none(self):
        cache = ModelCache(max_size_mb=100, ttl_seconds=3600)
        assert cache.get("nonexistent") is None

    def test_lru_eviction(self):
        cache = ModelCache(max_size_mb=1, ttl_seconds=3600)  # 1MB max
        # Put entries that total > 1MB
        cache.put("a", "model_a", size_bytes=600 * 1024)
        cache.put("b", "model_b", size_bytes=600 * 1024)
        # "a" should have been evicted
        assert cache.get("a") is None
        assert cache.get("b") == "model_b"

    def test_remove(self):
        cache = ModelCache(max_size_mb=100, ttl_seconds=3600)
        cache.put("key1", "model", size_bytes=100)
        assert cache.remove("key1") is True
        assert cache.get("key1") is None

    def test_clear(self):
        cache = ModelCache(max_size_mb=100, ttl_seconds=3600)
        cache.put("a", "1", size_bytes=100)
        cache.put("b", "2", size_bytes=100)
        cleared = cache.clear()
        assert cleared == 2
        assert cache.entry_count == 0

    def test_stats(self):
        cache = ModelCache(max_size_mb=100, ttl_seconds=3600)
        cache.put("a", "1", size_bytes=1024 * 1024)
        cache.get("a")
        cache.get("miss")

        stats = cache.get_stats()
        assert stats["entry_count"] == 1
        assert stats["hit_count"] == 1
        assert stats["miss_count"] == 1
        assert stats["hit_rate"] == 0.5

    def test_list_entries(self):
        cache = ModelCache(max_size_mb=100, ttl_seconds=3600)
        cache.put("model:1.0", "m1", size_bytes=2048)
        entries = cache.list_entries()
        assert len(entries) == 1
        assert entries[0]["key"] == "model:1.0"
