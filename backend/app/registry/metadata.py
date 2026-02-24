"""Model metadata extraction: framework detection, schema inference, dependency analysis.

Inspects model artifacts to automatically extract framework type, input/output
schemas, and runtime dependency information.
"""
import io
import json
import pickle
import struct
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import structlog

logger = structlog.get_logger(__name__)

# Magic bytes for framework detection
PYTORCH_MAGIC = b"PK"  # zip archive (PyTorch state_dict)
ONNX_MAGIC = b"\x08"   # protobuf varint
PICKLE_MAGIC = b"\x80"  # pickle protocol 2+
HDF5_MAGIC = b"\x89HDF"  # HDF5 (Keras/TF)


class FrameworkDetector:
    """Detect ML framework from artifact bytes."""

    FRAMEWORK_SIGNATURES = {
        "pytorch": [b"PK", b"pytorch"],
        "onnx": [b"\x08", b"onnx"],
        "sklearn": [b"\x80\x05\x95", b"sklearn"],
        "tensorflow": [b"\x89HDF", b"saved_model"],
        "xgboost": [b"binf", b"xgboost"],
        "lightgbm": [b"tree\n", b"lgbm"],
    }

    @classmethod
    def detect_from_bytes(cls, data: bytes, filename: str = "") -> str:
        """Detect framework from raw bytes and optional filename.

        Args:
            data: First several KB of the artifact.
            filename: Original filename (extension helps detection).

        Returns:
            Framework name string (e.g., "pytorch", "sklearn").
        """
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

        # Extension-based detection (highest confidence)
        extension_map = {
            "pt": "pytorch",
            "pth": "pytorch",
            "onnx": "onnx",
            "pkl": "sklearn",
            "joblib": "sklearn",
            "h5": "tensorflow",
            "keras": "tensorflow",
            "pb": "tensorflow",
            "xgb": "xgboost",
            "lgbm": "lightgbm",
            "cbm": "catboost",
        }
        if ext in extension_map:
            return extension_map[ext]

        # Content-based detection
        header = data[:256]

        # PyTorch: ZIP archive containing data.pkl
        if header[:2] == b"PK":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as zf:
                    names = zf.namelist()
                    if any("data.pkl" in n or "archive/data" in n for n in names):
                        return "pytorch"
            except (zipfile.BadZipFile, Exception):
                pass

        # ONNX: protobuf with specific structure
        if len(header) > 4 and header[0] == 0x08:
            if b"onnx" in data[:1024].lower() or b"ai.onnx" in data[:4096]:
                return "onnx"

        # Pickle / sklearn / joblib
        if header[0:1] == b"\x80":
            try:
                # Try to peek at pickle contents for sklearn markers
                if b"sklearn" in data[:4096]:
                    return "sklearn"
                return "sklearn"  # Default pickle to sklearn
            except Exception:
                pass

        # HDF5 (TensorFlow/Keras)
        if header[:4] == b"\x89HDF":
            return "tensorflow"

        return "custom"

    @classmethod
    def detect_from_file(cls, file_path: str) -> str:
        """Detect framework from a file on disk."""
        with open(file_path, "rb") as f:
            data = f.read(8192)  # Read first 8KB
        return cls.detect_from_bytes(data, filename=file_path)


class SchemaInferrer:
    """Infer input/output schemas from model artifacts or sample data."""

    NUMPY_DTYPE_MAP = {
        "float32": "number",
        "float64": "number",
        "int32": "integer",
        "int64": "integer",
        "bool": "boolean",
        "object": "string",
    }

    @classmethod
    def infer_from_numpy(cls, arr: np.ndarray, name: str = "input") -> Dict[str, Any]:
        """Infer schema from a NumPy array shape and dtype.

        Returns a JSON Schema-like descriptor:
        ``{"type": "array", "shape": [None, 10], "dtype": "float32", ...}``
        """
        shape = list(arr.shape)
        if len(shape) > 0:
            shape[0] = None  # Batch dimension is variable

        dtype_str = str(arr.dtype)
        json_type = cls.NUMPY_DTYPE_MAP.get(dtype_str, "number")

        return {
            "name": name,
            "type": "tensor",
            "shape": shape,
            "dtype": dtype_str,
            "json_type": json_type,
            "description": f"{name} tensor with shape {shape}",
        }

    @classmethod
    def infer_from_dataframe_columns(
        cls, columns: List[str], dtypes: Dict[str, str]
    ) -> Dict[str, Any]:
        """Infer schema from DataFrame column info.

        Args:
            columns: List of column names.
            dtypes: Mapping of column name to dtype string.

        Returns:
            JSON Schema-like descriptor for tabular input.
        """
        properties = {}
        for col in columns:
            dtype = dtypes.get(col, "object")
            json_type = cls.NUMPY_DTYPE_MAP.get(dtype, "string")
            properties[col] = {"type": json_type, "dtype": dtype}

        return {
            "type": "object",
            "properties": properties,
            "required": columns,
            "column_count": len(columns),
        }

    @classmethod
    def infer_from_onnx(cls, model_bytes: bytes) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Infer input/output schema from an ONNX model.

        Returns:
            Tuple of (input_schema, output_schema).
        """
        try:
            import onnx
            model = onnx.load_from_string(model_bytes)

            def _extract_tensor_info(tensor_info) -> Dict[str, Any]:
                shape = []
                if tensor_info.type.tensor_type.shape.dim:
                    for dim in tensor_info.type.tensor_type.shape.dim:
                        if dim.dim_param:
                            shape.append(dim.dim_param)
                        else:
                            shape.append(dim.dim_value if dim.dim_value > 0 else None)

                elem_type = tensor_info.type.tensor_type.elem_type
                dtype_map = {1: "float32", 2: "uint8", 3: "int8", 5: "int16",
                             6: "int32", 7: "int64", 9: "bool", 10: "float16",
                             11: "float64"}
                dtype = dtype_map.get(elem_type, "float32")

                return {
                    "name": tensor_info.name,
                    "type": "tensor",
                    "shape": shape,
                    "dtype": dtype,
                }

            inputs = [_extract_tensor_info(inp) for inp in model.graph.input]
            outputs = [_extract_tensor_info(out) for out in model.graph.output]

            input_schema = {"inputs": inputs} if len(inputs) > 1 else inputs[0] if inputs else {}
            output_schema = {"outputs": outputs} if len(outputs) > 1 else outputs[0] if outputs else {}

            return input_schema, output_schema

        except Exception as e:
            logger.warning("Failed to infer ONNX schema", error=str(e))
            return {}, {}

    @classmethod
    def infer_from_sklearn(cls, model_bytes: bytes) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Infer schema from a scikit-learn model (pickle).

        Extracts feature count from ``n_features_in_`` and class info from ``classes_``.
        """
        try:
            import joblib
            model = joblib.load(io.BytesIO(model_bytes))

            input_schema = {}
            output_schema = {}

            # Input features
            n_features = getattr(model, "n_features_in_", None)
            feature_names = getattr(model, "feature_names_in_", None)
            if n_features is not None:
                input_schema = {
                    "type": "tensor",
                    "shape": [None, n_features],
                    "dtype": "float64",
                }
                if feature_names is not None:
                    input_schema["feature_names"] = list(feature_names)

            # Output (classification vs regression)
            classes = getattr(model, "classes_", None)
            if classes is not None:
                output_schema = {
                    "type": "classification",
                    "classes": [str(c) for c in classes],
                    "n_classes": len(classes),
                }
            else:
                output_schema = {"type": "regression", "shape": [None, 1]}

            return input_schema, output_schema

        except Exception as e:
            logger.warning("Failed to infer sklearn schema", error=str(e))
            return {}, {}


class MetadataExtractor:
    """Extract comprehensive metadata from model artifacts."""

    @classmethod
    def extract(
        cls,
        data: bytes,
        filename: str = "",
        framework: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Extract metadata from model artifact bytes.

        Returns a dict with framework, schemas, size info, etc.
        """
        if framework is None:
            framework = FrameworkDetector.detect_from_bytes(data, filename)

        metadata: Dict[str, Any] = {
            "framework": framework,
            "artifact_size_bytes": len(data),
            "filename": filename,
        }

        input_schema: Dict[str, Any] = {}
        output_schema: Dict[str, Any] = {}

        if framework == "onnx":
            input_schema, output_schema = SchemaInferrer.infer_from_onnx(data)
        elif framework == "sklearn":
            input_schema, output_schema = SchemaInferrer.infer_from_sklearn(data)

        if input_schema:
            metadata["input_schema"] = input_schema
        if output_schema:
            metadata["output_schema"] = output_schema

        return metadata

    @classmethod
    def extract_runtime_dependencies(cls, framework: str) -> Dict[str, str]:
        """Return recommended runtime dependencies for a framework."""
        base_deps = {"numpy": ">=1.24.0"}

        framework_deps = {
            "pytorch": {"torch": ">=2.0.0", "torchvision": ">=0.15.0"},
            "onnx": {"onnxruntime": ">=1.16.0", "onnx": ">=1.14.0"},
            "sklearn": {"scikit-learn": ">=1.3.0", "joblib": ">=1.3.0"},
            "tensorflow": {"tensorflow": ">=2.14.0"},
            "xgboost": {"xgboost": ">=2.0.0"},
            "lightgbm": {"lightgbm": ">=4.0.0"},
        }

        deps = {**base_deps}
        deps.update(framework_deps.get(framework, {}))
        return deps
