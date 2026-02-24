"""Multi-framework model serialization and deserialization.

Provides a unified interface for loading/saving models across PyTorch,
ONNX Runtime, scikit-learn, and other frameworks.
"""
import io
import os
import tempfile
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple, Type

import numpy as np
import structlog

from app.core.exceptions import ModelLoadError

logger = structlog.get_logger(__name__)


class ModelSerializer(ABC):
    """Abstract base for framework-specific serializers."""

    framework: str = "unknown"

    @abstractmethod
    def serialize(self, model: Any, **kwargs) -> bytes:
        """Serialize a model object to bytes."""
        ...

    @abstractmethod
    def deserialize(self, data: bytes, **kwargs) -> Any:
        """Deserialize bytes into a model object."""
        ...

    @abstractmethod
    def validate(self, data: bytes) -> bool:
        """Validate that bytes represent a valid model for this framework."""
        ...


class PyTorchSerializer(ModelSerializer):
    """Serialize/deserialize PyTorch models (state_dict and full models)."""

    framework = "pytorch"

    def serialize(self, model: Any, save_full_model: bool = False, **kwargs) -> bytes:
        """Serialize a PyTorch model.

        Args:
            model: A PyTorch nn.Module.
            save_full_model: If True, save the entire model (not just state_dict).
                             Defaults to False (state_dict only) for portability.

        Returns:
            Serialized bytes.
        """
        import torch

        buffer = io.BytesIO()
        if save_full_model:
            torch.save(model, buffer)
        else:
            torch.save(model.state_dict(), buffer)
        buffer.seek(0)
        return buffer.read()

    def deserialize(
        self,
        data: bytes,
        model_class: Optional[Type] = None,
        model_kwargs: Optional[Dict] = None,
        map_location: str = "cpu",
        **kwargs,
    ) -> Any:
        """Deserialize a PyTorch model from bytes.

        Args:
            data: Serialized model bytes.
            model_class: The nn.Module class to instantiate (for state_dict loading).
            model_kwargs: Constructor kwargs for model_class.
            map_location: Device mapping (default "cpu").

        Returns:
            Loaded PyTorch model in eval mode.
        """
        import torch

        buffer = io.BytesIO(data)

        try:
            loaded = torch.load(buffer, map_location=map_location, weights_only=False)
        except Exception as e:
            raise ModelLoadError(f"Failed to load PyTorch model: {e}")

        # If loaded a state_dict, instantiate the model class
        if isinstance(loaded, dict) and model_class is not None:
            model = model_class(**(model_kwargs or {}))
            model.load_state_dict(loaded)
            model.eval()
            return model

        # If loaded a full model
        if hasattr(loaded, "eval"):
            loaded.eval()

        return loaded

    def validate(self, data: bytes) -> bool:
        """Validate PyTorch serialized data (check if it's a valid zip/torch archive)."""
        import zipfile

        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = zf.namelist()
                return any("data.pkl" in n or "archive/" in n for n in names)
        except (zipfile.BadZipFile, Exception):
            # Might be a legacy format
            try:
                import torch
                torch.load(io.BytesIO(data), map_location="cpu", weights_only=True)
                return True
            except Exception:
                return False


class ONNXSerializer(ModelSerializer):
    """Serialize/deserialize ONNX models."""

    framework = "onnx"

    def serialize(self, model: Any, **kwargs) -> bytes:
        """Serialize an ONNX model (or convert from PyTorch).

        Args:
            model: An ONNX ModelProto or a PyTorch model with sample input.

        Returns:
            ONNX protobuf bytes.
        """
        import onnx

        if hasattr(model, "SerializeToString"):
            # Already an ONNX model
            return model.SerializeToString()

        # Try PyTorch -> ONNX export
        import torch
        sample_input = kwargs.get("sample_input")
        if sample_input is None:
            raise ModelLoadError(
                "sample_input required for PyTorch -> ONNX conversion"
            )

        buffer = io.BytesIO()
        torch.onnx.export(
            model,
            sample_input,
            buffer,
            opset_version=kwargs.get("opset_version", 17),
            input_names=kwargs.get("input_names", ["input"]),
            output_names=kwargs.get("output_names", ["output"]),
            dynamic_axes=kwargs.get("dynamic_axes", {"input": {0: "batch"}, "output": {0: "batch"}}),
        )
        buffer.seek(0)
        return buffer.read()

    def deserialize(self, data: bytes, **kwargs) -> Any:
        """Load an ONNX model into an ONNX Runtime InferenceSession.

        Returns:
            An onnxruntime.InferenceSession ready for inference.
        """
        import onnxruntime as ort

        providers = kwargs.get("providers", ["CPUExecutionProvider"])
        session_options = ort.SessionOptions()
        session_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        session_options.intra_op_num_threads = kwargs.get("num_threads", 4)

        try:
            session = ort.InferenceSession(
                data,
                sess_options=session_options,
                providers=providers,
            )
            return session
        except Exception as e:
            raise ModelLoadError(f"Failed to create ONNX Runtime session: {e}")

    def validate(self, data: bytes) -> bool:
        """Validate ONNX model bytes by checking the protobuf structure."""
        try:
            import onnx
            model = onnx.load_from_string(data)
            onnx.checker.check_model(model)
            return True
        except Exception:
            return False


class SklearnSerializer(ModelSerializer):
    """Serialize/deserialize scikit-learn models using joblib."""

    framework = "sklearn"

    def serialize(self, model: Any, **kwargs) -> bytes:
        """Serialize a scikit-learn model using joblib."""
        import joblib

        buffer = io.BytesIO()
        joblib.dump(model, buffer, compress=kwargs.get("compress", 3))
        buffer.seek(0)
        return buffer.read()

    def deserialize(self, data: bytes, **kwargs) -> Any:
        """Deserialize a scikit-learn model from joblib bytes."""
        import joblib

        try:
            model = joblib.load(io.BytesIO(data))
            return model
        except Exception as e:
            raise ModelLoadError(f"Failed to load sklearn model: {e}")

    def validate(self, data: bytes) -> bool:
        """Validate sklearn serialized data."""
        try:
            import joblib
            model = joblib.load(io.BytesIO(data))
            # Check it has a predict method (basic sklearn interface)
            return hasattr(model, "predict") or hasattr(model, "transform")
        except Exception:
            return False


class GenericPickleSerializer(ModelSerializer):
    """Fallback serializer using Python's pickle."""

    framework = "custom"

    def serialize(self, model: Any, **kwargs) -> bytes:
        import pickle
        return pickle.dumps(model, protocol=kwargs.get("protocol", 5))

    def deserialize(self, data: bytes, **kwargs) -> Any:
        import pickle
        try:
            return pickle.loads(data)
        except Exception as e:
            raise ModelLoadError(f"Failed to unpickle model: {e}")

    def validate(self, data: bytes) -> bool:
        try:
            import pickle
            pickle.loads(data)
            return True
        except Exception:
            return False


# ── Serializer Registry ───────────────────────────────────────────

_SERIALIZERS: Dict[str, ModelSerializer] = {
    "pytorch": PyTorchSerializer(),
    "onnx": ONNXSerializer(),
    "sklearn": SklearnSerializer(),
    "custom": GenericPickleSerializer(),
}


def get_serializer(framework: str) -> ModelSerializer:
    """Get the appropriate serializer for a framework.

    Falls back to the generic pickle serializer for unknown frameworks.
    """
    return _SERIALIZERS.get(framework.lower(), _SERIALIZERS["custom"])


def serialize_model(model: Any, framework: str, **kwargs) -> bytes:
    """Convenience function to serialize a model."""
    serializer = get_serializer(framework)
    return serializer.serialize(model, **kwargs)


def deserialize_model(data: bytes, framework: str, **kwargs) -> Any:
    """Convenience function to deserialize model bytes."""
    serializer = get_serializer(framework)
    return serializer.deserialize(data, **kwargs)


def validate_model_bytes(data: bytes, framework: str) -> bool:
    """Validate that bytes represent a valid model for the given framework."""
    serializer = get_serializer(framework)
    return serializer.validate(data)
