"""Schema-based input validation for inference requests.

Validates incoming inference data against the model's declared input schema.
Handles type coercion, missing feature detection, and shape validation.
"""
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import structlog

from app.core.exceptions import ValidationError

logger = structlog.get_logger(__name__)


# Type coercion functions
def _coerce_to_float(value: Any) -> float:
    """Attempt to coerce a value to float."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            raise ValidationError(f"Cannot convert '{value}' to float")
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    raise ValidationError(f"Cannot convert {type(value).__name__} to float")


def _coerce_to_int(value: Any) -> int:
    """Attempt to coerce a value to int."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, float):
        if value == int(value):
            return int(value)
        raise ValidationError(f"Cannot losslessly convert {value} to int")
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            raise ValidationError(f"Cannot convert '{value}' to int")
    raise ValidationError(f"Cannot convert {type(value).__name__} to int")


COERCION_MAP = {
    "number": _coerce_to_float,
    "float": _coerce_to_float,
    "float32": _coerce_to_float,
    "float64": _coerce_to_float,
    "integer": _coerce_to_int,
    "int32": _coerce_to_int,
    "int64": _coerce_to_int,
}


class InputValidator:
    """Validate and preprocess inference inputs against a model schema.

    Supports:
    - Tensor inputs: shape and dtype validation
    - Tabular inputs: column presence, type checking, missing value handling
    - Nested/dict inputs: per-field validation
    """

    def __init__(self, schema: Optional[Dict[str, Any]] = None):
        self._schema = schema or {}

    @property
    def has_schema(self) -> bool:
        return bool(self._schema)

    def validate(
        self,
        data: Any,
        coerce_types: bool = True,
        allow_missing: bool = False,
        fill_value: Any = 0.0,
    ) -> Any:
        """Validate and optionally coerce input data.

        Args:
            data: Input data to validate.
            coerce_types: Whether to attempt type coercion.
            allow_missing: Whether to fill missing features with defaults.
            fill_value: Default fill value for missing features.

        Returns:
            Validated (and possibly coerced) data.

        Raises:
            ValidationError: If validation fails.
        """
        if not self.has_schema:
            return data

        schema_type = self._schema.get("type", "")

        if schema_type == "tensor":
            return self._validate_tensor(data, coerce_types)
        elif schema_type == "object":
            return self._validate_tabular(data, coerce_types, allow_missing, fill_value)
        elif schema_type == "classification" or schema_type == "regression":
            # These are output schemas, not input — pass through
            return data
        else:
            # Unknown schema type, pass through with basic validation
            return self._validate_basic(data)

    def _validate_tensor(self, data: Any, coerce_types: bool = True) -> np.ndarray:
        """Validate tensor-type input (numeric arrays).

        Checks shape compatibility and dtype.
        """
        expected_shape = self._schema.get("shape", [])
        expected_dtype = self._schema.get("dtype", "float32")

        # Convert to numpy
        if isinstance(data, list):
            try:
                arr = np.array(data)
            except (ValueError, TypeError) as e:
                raise ValidationError(f"Cannot convert input to array: {e}")
        elif isinstance(data, np.ndarray):
            arr = data
        elif isinstance(data, dict):
            # Dict with "data" key
            if "data" in data:
                arr = np.array(data["data"])
            else:
                raise ValidationError("Tensor input expected, got dict without 'data' key")
        else:
            raise ValidationError(f"Expected array-like input, got {type(data).__name__}")

        # Validate shape
        if expected_shape:
            actual_shape = list(arr.shape)
            if len(actual_shape) != len(expected_shape):
                raise ValidationError(
                    f"Shape mismatch: expected {len(expected_shape)}D, got {len(actual_shape)}D",
                    details={"expected_shape": expected_shape, "actual_shape": actual_shape},
                )
            for i, (expected_dim, actual_dim) in enumerate(zip(expected_shape, actual_shape)):
                if expected_dim is not None and expected_dim != actual_dim:
                    # Dimension 0 is batch dimension — often variable
                    if i == 0:
                        continue
                    raise ValidationError(
                        f"Shape mismatch at dimension {i}: expected {expected_dim}, got {actual_dim}",
                        details={"expected_shape": expected_shape, "actual_shape": actual_shape},
                    )

        # Coerce dtype
        if coerce_types:
            dtype_map = {
                "float32": np.float32,
                "float64": np.float64,
                "int32": np.int32,
                "int64": np.int64,
                "bool": np.bool_,
            }
            target_dtype = dtype_map.get(expected_dtype, np.float32)
            try:
                arr = arr.astype(target_dtype)
            except (ValueError, TypeError) as e:
                raise ValidationError(f"Cannot cast to {expected_dtype}: {e}")

        # Check for NaN/Inf
        if np.issubdtype(arr.dtype, np.floating):
            if np.any(np.isnan(arr)):
                raise ValidationError("Input contains NaN values")
            if np.any(np.isinf(arr)):
                raise ValidationError("Input contains infinite values")

        return arr

    def _validate_tabular(
        self,
        data: Any,
        coerce_types: bool = True,
        allow_missing: bool = False,
        fill_value: Any = 0.0,
    ) -> Dict[str, Any]:
        """Validate tabular/dict input against an object schema.

        Checks required columns, validates types, handles missing values.
        """
        properties = self._schema.get("properties", {})
        required = self._schema.get("required", [])

        # Accept list of dicts (batch) or single dict
        if isinstance(data, list):
            return [
                self._validate_single_row(row, properties, required, coerce_types, allow_missing, fill_value)
                for row in data
            ]
        elif isinstance(data, dict):
            return self._validate_single_row(data, properties, required, coerce_types, allow_missing, fill_value)
        else:
            raise ValidationError(f"Expected dict or list of dicts, got {type(data).__name__}")

    def _validate_single_row(
        self,
        row: Dict[str, Any],
        properties: Dict[str, Any],
        required: List[str],
        coerce_types: bool,
        allow_missing: bool,
        fill_value: Any,
    ) -> Dict[str, Any]:
        """Validate a single row of tabular data."""
        validated = {}

        # Check required fields
        for field_name in required:
            if field_name not in row:
                if allow_missing:
                    prop_info = properties.get(field_name, {})
                    default = prop_info.get("default", fill_value)
                    validated[field_name] = default
                    logger.debug("Missing field filled", field=field_name, default=default)
                else:
                    raise ValidationError(
                        f"Missing required field: '{field_name}'",
                        details={"required_fields": required, "provided_fields": list(row.keys())},
                    )
            else:
                validated[field_name] = row[field_name]

        # Include extra fields not in schema (pass-through)
        for field_name, value in row.items():
            if field_name not in validated:
                validated[field_name] = value

        # Type coercion
        if coerce_types and properties:
            for field_name, value in validated.items():
                if field_name in properties:
                    expected_type = properties[field_name].get("type", "")
                    coerce_fn = COERCION_MAP.get(expected_type)
                    if coerce_fn and value is not None:
                        try:
                            validated[field_name] = coerce_fn(value)
                        except ValidationError:
                            raise ValidationError(
                                f"Field '{field_name}': cannot coerce {type(value).__name__} to {expected_type}"
                            )

        return validated

    def _validate_basic(self, data: Any) -> Any:
        """Basic validation: ensure data is not None and is a supported type."""
        if data is None:
            raise ValidationError("Input data cannot be None")
        if isinstance(data, (list, dict, np.ndarray)):
            return data
        raise ValidationError(f"Unsupported input type: {type(data).__name__}")

    def validate_batch_size(self, data: Any, max_size: int = 256) -> None:
        """Validate that the batch size doesn't exceed the maximum."""
        if isinstance(data, list):
            size = len(data)
        elif isinstance(data, np.ndarray):
            size = data.shape[0]
        elif isinstance(data, dict) and "data" in data:
            size = len(data["data"]) if isinstance(data["data"], list) else 1
        else:
            return  # Can't determine batch size

        if size > max_size:
            raise ValidationError(
                f"Batch size {size} exceeds maximum {max_size}",
                details={"batch_size": size, "max_size": max_size},
            )

    def get_schema_summary(self) -> Dict[str, Any]:
        """Get a human-readable summary of the expected input schema."""
        if not self.has_schema:
            return {"status": "no schema defined", "accepts": "any"}

        schema_type = self._schema.get("type", "unknown")
        summary: Dict[str, Any] = {"type": schema_type}

        if schema_type == "tensor":
            summary["shape"] = self._schema.get("shape")
            summary["dtype"] = self._schema.get("dtype")
        elif schema_type == "object":
            summary["fields"] = list(self._schema.get("properties", {}).keys())
            summary["required"] = self._schema.get("required", [])

        return summary
