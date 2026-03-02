"""Post-processing for model outputs: softmax, thresholding, label mapping.

Transforms raw model outputs into human-readable predictions with
confidence scores, label names, and threshold-based decisions.
"""
from typing import Any, Dict, List, Optional, Union

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


def softmax(logits: np.ndarray, axis: int = -1, temperature: float = 1.0) -> np.ndarray:
    """Compute softmax probabilities from logits with optional temperature scaling.

    Args:
        logits: Raw model output logits.
        axis: Axis along which to compute softmax.
        temperature: Temperature for scaling (higher = softer distribution).

    Returns:
        Probability array summing to 1 along the specified axis.
    """
    if temperature != 1.0:
        logits = logits / temperature

    # Numerical stability: subtract max
    shifted = logits - np.max(logits, axis=axis, keepdims=True)
    exp_vals = np.exp(shifted)
    return exp_vals / np.sum(exp_vals, axis=axis, keepdims=True)


def sigmoid(x: np.ndarray) -> np.ndarray:
    """Compute element-wise sigmoid."""
    return 1.0 / (1.0 + np.exp(-np.clip(x, -500, 500)))


class OutputProcessor:
    """Post-processes model output into structured predictions.

    Supports:
    - Classification: softmax, argmax, label mapping, confidence thresholding
    - Regression: scaling, clamping, rounding
    - Multi-label: sigmoid, threshold per class
    """

    def __init__(
        self,
        output_schema: Optional[Dict[str, Any]] = None,
        label_map: Optional[Dict[int, str]] = None,
        threshold: float = 0.5,
        top_k: Optional[int] = None,
        temperature: float = 1.0,
    ):
        self._schema = output_schema or {}
        self._label_map = label_map or {}
        self._threshold = threshold
        self._top_k = top_k
        self._temperature = temperature

        # Build label map from schema if provided
        if not self._label_map and "classes" in self._schema:
            self._label_map = {i: c for i, c in enumerate(self._schema["classes"])}

    def process(
        self,
        raw_output: Any,
        task_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process raw model output into a structured prediction.

        Args:
            raw_output: Raw output from the inference engine.
            task_type: Override for the task type (classification, regression, etc.).

        Returns:
            Structured prediction dict.
        """
        if task_type is None:
            task_type = self._schema.get("type", self._infer_task_type(raw_output))

        if task_type == "classification":
            return self._process_classification(raw_output)
        elif task_type == "multi_label":
            return self._process_multi_label(raw_output)
        elif task_type == "regression":
            return self._process_regression(raw_output)
        elif task_type == "detection":
            return self._process_detection(raw_output)
        else:
            return self._process_raw(raw_output)

    def _infer_task_type(self, output: Any) -> str:
        """Infer the task type from the output structure."""
        arr = np.array(output) if not isinstance(output, np.ndarray) else output

        if arr.ndim == 0:
            return "regression"
        if arr.ndim == 1:
            if len(arr) == 1:
                return "regression"
            return "classification"
        if arr.ndim == 2:
            if arr.shape[-1] == 1:
                return "regression"
            return "classification"
        return "raw"

    def _process_classification(self, raw_output: Any) -> Dict[str, Any]:
        """Process classification output with softmax and label mapping.

        Returns:
            {
                "prediction": "class_name",
                "class_index": 2,
                "confidence": 0.95,
                "probabilities": {"class_a": 0.02, "class_b": 0.03, "class_c": 0.95},
                "top_k": [{"class": "class_c", "probability": 0.95}, ...]
            }
        """
        arr = np.array(raw_output, dtype=np.float64)

        # Handle batch dimension
        single = arr.ndim == 1
        if single:
            arr = arr.reshape(1, -1)

        # Apply softmax if values don't sum to ~1
        row_sums = arr.sum(axis=-1)
        needs_softmax = np.any(np.abs(row_sums - 1.0) > 0.01) or np.any(arr < 0)
        if needs_softmax:
            probs = softmax(arr, temperature=self._temperature)
        else:
            probs = arr

        results = []
        for row in probs:
            pred_idx = int(np.argmax(row))
            confidence = float(row[pred_idx])
            pred_label = self._label_map.get(pred_idx, str(pred_idx))

            # Build probability dict
            prob_dict = {}
            for i, p in enumerate(row):
                label = self._label_map.get(i, str(i))
                prob_dict[label] = round(float(p), 6)

            # Top-K
            top_k_list = []
            if self._top_k:
                top_indices = np.argsort(row)[::-1][: self._top_k]
                for idx in top_indices:
                    top_k_list.append({
                        "class": self._label_map.get(int(idx), str(int(idx))),
                        "class_index": int(idx),
                        "probability": round(float(row[idx]), 6),
                    })

            result = {
                "prediction": pred_label,
                "class_index": pred_idx,
                "confidence": round(confidence, 6),
                "probabilities": prob_dict,
                "above_threshold": confidence >= self._threshold,
            }
            if top_k_list:
                result["top_k"] = top_k_list

            results.append(result)

        return results[0] if single else {"batch_predictions": results}

    def _process_multi_label(self, raw_output: Any) -> Dict[str, Any]:
        """Process multi-label classification output.

        Applies sigmoid to each class independently and thresholds.
        """
        arr = np.array(raw_output, dtype=np.float64)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)

        # Apply sigmoid if needed (values outside 0-1)
        if np.any(arr < 0) or np.any(arr > 1):
            probs = sigmoid(arr)
        else:
            probs = arr

        results = []
        for row in probs:
            active_labels = []
            all_labels = {}

            for i, p in enumerate(row):
                label = self._label_map.get(i, str(i))
                prob = float(p)
                all_labels[label] = round(prob, 6)
                if prob >= self._threshold:
                    active_labels.append({"class": label, "probability": round(prob, 6)})

            results.append({
                "active_labels": active_labels,
                "all_probabilities": all_labels,
                "active_count": len(active_labels),
            })

        return results[0] if len(results) == 1 else {"batch_predictions": results}

    def _process_regression(self, raw_output: Any) -> Dict[str, Any]:
        """Process regression output with optional scaling and clamping."""
        arr = np.array(raw_output, dtype=np.float64).flatten()

        # Apply schema-defined bounds
        min_val = self._schema.get("min_value")
        max_val = self._schema.get("max_value")
        if min_val is not None or max_val is not None:
            arr = np.clip(arr, min_val or -np.inf, max_val or np.inf)

        # Round to specified precision
        precision = self._schema.get("precision", 6)
        arr = np.round(arr, precision)

        values = arr.tolist()
        if len(values) == 1:
            return {"prediction": values[0]}
        return {"predictions": values}

    def _process_detection(self, raw_output: Any) -> Dict[str, Any]:
        """Process object detection output (boxes, scores, classes)."""
        if isinstance(raw_output, dict):
            return raw_output

        # Assume list of [x1, y1, x2, y2, score, class_id] format
        detections = []
        for det in raw_output:
            if len(det) >= 6:
                class_id = int(det[5])
                detections.append({
                    "bbox": [float(det[0]), float(det[1]), float(det[2]), float(det[3])],
                    "confidence": float(det[4]),
                    "class": self._label_map.get(class_id, str(class_id)),
                    "class_id": class_id,
                })

        # Filter by threshold
        detections = [d for d in detections if d["confidence"] >= self._threshold]
        detections.sort(key=lambda d: d["confidence"], reverse=True)

        return {"detections": detections, "count": len(detections)}

    def _process_raw(self, raw_output: Any) -> Dict[str, Any]:
        """Minimal processing: convert to serializable format."""
        if isinstance(raw_output, np.ndarray):
            return {"output": raw_output.tolist()}
        if isinstance(raw_output, (list, dict)):
            return {"output": raw_output}
        return {"output": str(raw_output)}
