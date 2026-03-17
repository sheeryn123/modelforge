"""Tests for input validation: schema enforcement, type coercion."""
import numpy as np
import pytest
from app.serving.input_validator import InputValidator
from app.core.exceptions import ValidationError


class TestTensorValidation:
    def test_valid_tensor(self):
        validator = InputValidator(schema={"type": "tensor", "shape": [None, 4], "dtype": "float32"})
        data = [[1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0]]
        result = validator.validate(data)
        assert isinstance(result, np.ndarray)
        assert result.shape == (2, 4)
        assert result.dtype == np.float32

    def test_shape_mismatch(self):
        validator = InputValidator(schema={"type": "tensor", "shape": [None, 4], "dtype": "float32"})
        data = [[1.0, 2.0, 3.0]]  # Only 3 features
        with pytest.raises(ValidationError):
            validator.validate(data)

    def test_nan_detection(self):
        validator = InputValidator(schema={"type": "tensor", "shape": [None, 2], "dtype": "float32"})
        data = [[1.0, float("nan")]]
        with pytest.raises(ValidationError, match="NaN"):
            validator.validate(data)

    def test_inf_detection(self):
        validator = InputValidator(schema={"type": "tensor", "shape": [None, 2], "dtype": "float32"})
        data = [[1.0, float("inf")]]
        with pytest.raises(ValidationError, match="infinite"):
            validator.validate(data)


class TestTabularValidation:
    def test_valid_tabular(self):
        schema = {
            "type": "object",
            "properties": {
                "age": {"type": "number"},
                "income": {"type": "number"},
            },
            "required": ["age", "income"],
        }
        validator = InputValidator(schema=schema)
        data = {"age": 30, "income": 50000}
        result = validator.validate(data)
        assert result["age"] == 30.0
        assert result["income"] == 50000.0

    def test_missing_required_field(self):
        schema = {
            "type": "object",
            "properties": {"age": {"type": "number"}},
            "required": ["age"],
        }
        validator = InputValidator(schema=schema)
        with pytest.raises(ValidationError, match="Missing required"):
            validator.validate({})

    def test_missing_field_with_fill(self):
        schema = {
            "type": "object",
            "properties": {"age": {"type": "number"}},
            "required": ["age"],
        }
        validator = InputValidator(schema=schema)
        result = validator.validate({}, allow_missing=True, fill_value=0.0)
        assert result["age"] == 0.0

    def test_type_coercion(self):
        schema = {
            "type": "object",
            "properties": {"score": {"type": "number"}},
            "required": ["score"],
        }
        validator = InputValidator(schema=schema)
        result = validator.validate({"score": "42.5"})
        assert result["score"] == 42.5

    def test_batch_validation(self):
        schema = {
            "type": "object",
            "properties": {"x": {"type": "number"}},
            "required": ["x"],
        }
        validator = InputValidator(schema=schema)
        result = validator.validate([{"x": 1}, {"x": 2}, {"x": 3}])
        assert len(result) == 3


class TestNoSchema:
    def test_passthrough_without_schema(self):
        validator = InputValidator()
        data = [1.0, 2.0, 3.0]
        assert validator.validate(data) == [1.0, 2.0, 3.0]

    def test_batch_size_validation(self):
        validator = InputValidator()
        data = list(range(500))
        validator.validate_batch_size(data, max_size=256)  # Should not raise for list check

    def test_schema_summary_empty(self):
        validator = InputValidator()
        summary = validator.get_schema_summary()
        assert summary["status"] == "no schema defined"
