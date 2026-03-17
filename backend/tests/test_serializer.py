"""Tests for multi-framework model serialization."""
import numpy as np
import pytest
from app.registry.serializer import (
    SklearnSerializer,
    get_serializer,
    serialize_model,
    deserialize_model,
)


class TestSklearnSerializer:
    def test_serialize_deserialize_sklearn(self):
        from sklearn.linear_model import LogisticRegression
        model = LogisticRegression()
        X = np.random.randn(100, 4)
        y = (X[:, 0] > 0).astype(int)
        model.fit(X, y)

        serializer = SklearnSerializer()
        data = serializer.serialize(model)
        assert isinstance(data, bytes)
        assert len(data) > 0

        loaded = serializer.deserialize(data)
        preds = loaded.predict(X[:5])
        assert len(preds) == 5

    def test_validate_sklearn(self):
        from sklearn.tree import DecisionTreeClassifier
        model = DecisionTreeClassifier()
        X = np.random.randn(50, 3)
        y = (X[:, 0] > 0).astype(int)
        model.fit(X, y)

        serializer = SklearnSerializer()
        data = serializer.serialize(model)
        assert serializer.validate(data)

    def test_validate_bad_data(self):
        serializer = SklearnSerializer()
        assert not serializer.validate(b"not a valid model")


class TestSerializerRegistry:
    def test_get_sklearn_serializer(self):
        s = get_serializer("sklearn")
        assert s.framework == "sklearn"

    def test_get_pytorch_serializer(self):
        s = get_serializer("pytorch")
        assert s.framework == "pytorch"

    def test_get_onnx_serializer(self):
        s = get_serializer("onnx")
        assert s.framework == "onnx"

    def test_get_unknown_returns_custom(self):
        s = get_serializer("unknown_framework")
        assert s.framework == "custom"

    def test_convenience_serialize_deserialize(self):
        from sklearn.linear_model import LinearRegression
        model = LinearRegression()
        X = np.random.randn(50, 2)
        y = X[:, 0] * 2 + 1
        model.fit(X, y)

        data = serialize_model(model, "sklearn")
        loaded = deserialize_model(data, "sklearn")
        preds = loaded.predict(X[:3])
        assert len(preds) == 3
