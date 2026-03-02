"""Dynamic model loading and framework-specific inference execution.

Loads model artifacts from storage, instantiates framework-specific
runtime sessions, and provides a unified predict() interface.
"""
import io
import time
from typing import Any, Dict, List, Optional, Union

import numpy as np
import structlog

from app.core.exceptions import InferenceError, ModelLoadError
from app.registry.serializer import deserialize_model, get_serializer
from app.serving.model_cache import ModelCache, get_model_cache

logger = structlog.get_logger(__name__)


class InferenceSession:
    """Wraps a loaded model with metadata and provides a predict interface."""

    def __init__(
        self,
        model: Any,
        framework: str,
        model_name: str,
        version: str,
        input_schema: Optional[Dict] = None,
        output_schema: Optional[Dict] = None,
    ):
        self.model = model
        self.framework = framework
        self.model_name = model_name
        self.version = version
        self.input_schema = input_schema
        self.output_schema = output_schema
        self._loaded_at = time.time()
        self._inference_count = 0

    @property
    def age_seconds(self) -> float:
        return time.time() - self._loaded_at

    @property
    def inference_count(self) -> int:
        return self._inference_count

    def predict(self, inputs: Any, params: Optional[Dict] = None) -> Any:
        """Run inference on the loaded model.

        Args:
            inputs: Input data (numpy array, list of lists, dict, etc.)
            params: Optional inference parameters.

        Returns:
            Model predictions.
        """
        self._inference_count += 1
        start = time.perf_counter()

        try:
            if self.framework == "pytorch":
                result = self._predict_pytorch(inputs, params)
            elif self.framework == "onnx":
                result = self._predict_onnx(inputs, params)
            elif self.framework == "sklearn":
                result = self._predict_sklearn(inputs, params)
            else:
                result = self._predict_generic(inputs, params)

            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.debug(
                "Inference completed",
                model=self.model_name,
                version=self.version,
                elapsed_ms=round(elapsed_ms, 2),
            )
            return result

        except InferenceError:
            raise
        except Exception as e:
            raise InferenceError(
                f"Inference failed for {self.model_name}:{self.version}: {e}",
                details={"framework": self.framework, "error_type": type(e).__name__},
            )

    def _predict_pytorch(self, inputs: Any, params: Optional[Dict] = None) -> Any:
        """Run PyTorch inference."""
        import torch

        # Convert input to tensor
        if isinstance(inputs, np.ndarray):
            tensor_input = torch.from_numpy(inputs).float()
        elif isinstance(inputs, list):
            tensor_input = torch.tensor(inputs, dtype=torch.float32)
        elif isinstance(inputs, dict):
            # Named inputs
            tensor_input = {
                k: torch.tensor(v, dtype=torch.float32) if not isinstance(v, torch.Tensor) else v
                for k, v in inputs.items()
            }
        else:
            tensor_input = inputs

        with torch.no_grad():
            if isinstance(tensor_input, dict):
                output = self.model(**tensor_input)
            else:
                output = self.model(tensor_input)

        # Convert output to numpy
        if isinstance(output, torch.Tensor):
            return output.cpu().numpy().tolist()
        elif isinstance(output, tuple):
            return [o.cpu().numpy().tolist() if isinstance(o, torch.Tensor) else o for o in output]
        elif isinstance(output, dict):
            return {
                k: v.cpu().numpy().tolist() if isinstance(v, torch.Tensor) else v
                for k, v in output.items()
            }
        return output

    def _predict_onnx(self, inputs: Any, params: Optional[Dict] = None) -> Any:
        """Run ONNX Runtime inference."""
        session = self.model  # onnxruntime.InferenceSession

        # Get input names from session
        input_names = [inp.name for inp in session.get_inputs()]
        output_names = [out.name for out in session.get_outputs()]

        # Prepare input dict
        if isinstance(inputs, dict):
            feed = {}
            for name in input_names:
                if name in inputs:
                    val = inputs[name]
                    if isinstance(val, list):
                        val = np.array(val, dtype=np.float32)
                    feed[name] = val
        elif isinstance(inputs, np.ndarray):
            if len(input_names) == 1:
                feed = {input_names[0]: inputs.astype(np.float32)}
            else:
                raise InferenceError(
                    f"ONNX model expects {len(input_names)} inputs, got single array"
                )
        elif isinstance(inputs, list):
            arr = np.array(inputs, dtype=np.float32)
            if len(input_names) == 1:
                feed = {input_names[0]: arr}
            else:
                raise InferenceError(
                    f"ONNX model expects {len(input_names)} inputs"
                )
        else:
            raise InferenceError(f"Unsupported input type: {type(inputs)}")

        # Run inference
        results = session.run(output_names, feed)

        # Return as dict if multiple outputs, else flat
        if len(results) == 1:
            return results[0].tolist()
        return {name: result.tolist() for name, result in zip(output_names, results)}

    def _predict_sklearn(self, inputs: Any, params: Optional[Dict] = None) -> Any:
        """Run scikit-learn inference."""
        model = self.model

        # Convert input
        if isinstance(inputs, list):
            arr = np.array(inputs)
        elif isinstance(inputs, dict):
            # Assume dict of column arrays
            import pandas as pd
            arr = pd.DataFrame(inputs)
        elif isinstance(inputs, np.ndarray):
            arr = inputs
        else:
            arr = np.array(inputs)

        # Ensure 2D
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)

        # Determine prediction type
        use_proba = (params or {}).get("predict_proba", False)

        if use_proba and hasattr(model, "predict_proba"):
            predictions = model.predict_proba(arr)
        elif hasattr(model, "predict"):
            predictions = model.predict(arr)
        elif hasattr(model, "transform"):
            predictions = model.transform(arr)
        else:
            raise InferenceError("Model has no predict/transform method")

        if isinstance(predictions, np.ndarray):
            return predictions.tolist()
        return predictions

    def _predict_generic(self, inputs: Any, params: Optional[Dict] = None) -> Any:
        """Fallback inference for custom models."""
        model = self.model

        if callable(model):
            return model(inputs)
        if hasattr(model, "predict"):
            arr = np.array(inputs) if not isinstance(inputs, np.ndarray) else inputs
            return model.predict(arr).tolist()
        if hasattr(model, "__call__"):
            return model(inputs)

        raise InferenceError(f"Cannot infer with model of type {type(model).__name__}")


class InferenceEngine:
    """Manages model loading, caching, and inference execution."""

    def __init__(self, cache: Optional[ModelCache] = None):
        self._cache = cache or get_model_cache()

    def load_model(
        self,
        model_data: bytes,
        framework: str,
        model_name: str,
        version: str,
        input_schema: Optional[Dict] = None,
        output_schema: Optional[Dict] = None,
        load_kwargs: Optional[Dict] = None,
    ) -> InferenceSession:
        """Load model bytes into an InferenceSession.

        Checks cache first; if not cached, deserializes and caches.

        Args:
            model_data: Raw model artifact bytes.
            framework: Framework identifier (pytorch, onnx, sklearn).
            model_name: Model name for cache key.
            version: Model version for cache key.
            input_schema: Expected input schema.
            output_schema: Expected output schema.
            load_kwargs: Additional kwargs for deserialization.

        Returns:
            An InferenceSession ready for predictions.
        """
        cache_key = f"{model_name}:{version}"

        # Check cache
        cached = self._cache.get(cache_key)
        if cached is not None:
            logger.debug("Model cache hit", key=cache_key)
            return cached

        # Deserialize
        logger.info("Loading model", name=model_name, version=version, framework=framework)
        start = time.perf_counter()

        try:
            model = deserialize_model(model_data, framework, **(load_kwargs or {}))
        except Exception as e:
            raise ModelLoadError(
                f"Failed to load {model_name}:{version}: {e}",
                details={"framework": framework},
            )

        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info("Model loaded", name=model_name, version=version, elapsed_ms=round(elapsed_ms, 2))

        session = InferenceSession(
            model=model,
            framework=framework,
            model_name=model_name,
            version=version,
            input_schema=input_schema,
            output_schema=output_schema,
        )

        # Cache it
        self._cache.put(cache_key, session, size_bytes=len(model_data))

        return session

    def predict(
        self,
        model_name: str,
        version: str,
        inputs: Any,
        params: Optional[Dict] = None,
    ) -> Any:
        """Run inference on a cached model.

        Raises:
            ModelLoadError: If the model is not loaded/cached.
        """
        cache_key = f"{model_name}:{version}"
        session = self._cache.get(cache_key)
        if session is None:
            raise ModelLoadError(
                f"Model {model_name}:{version} not loaded. Call load_model() first.",
            )
        return session.predict(inputs, params)

    def unload_model(self, model_name: str, version: str) -> bool:
        """Unload a model from the cache."""
        cache_key = f"{model_name}:{version}"
        return self._cache.remove(cache_key)

    def get_loaded_models(self) -> List[Dict[str, Any]]:
        """List all currently loaded models."""
        return self._cache.list_entries()

    def warmup(
        self,
        model_data: bytes,
        framework: str,
        model_name: str,
        version: str,
        sample_input: Optional[Any] = None,
        **kwargs,
    ) -> float:
        """Load a model and optionally run a warm-up inference.

        Returns:
            Total warm-up time in milliseconds.
        """
        start = time.perf_counter()

        session = self.load_model(
            model_data, framework, model_name, version, **kwargs
        )

        if sample_input is not None:
            try:
                session.predict(sample_input)
                logger.info("Warm-up inference completed", model=model_name)
            except Exception as e:
                logger.warning("Warm-up inference failed", model=model_name, error=str(e))

        elapsed_ms = (time.perf_counter() - start) * 1000
        return elapsed_ms


# Module-level singleton
_engine: Optional[InferenceEngine] = None


def get_inference_engine() -> InferenceEngine:
    """Get or create the global InferenceEngine."""
    global _engine
    if _engine is None:
        _engine = InferenceEngine()
    return _engine
