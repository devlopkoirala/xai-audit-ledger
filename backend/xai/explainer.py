"""SHAP and LIME explanation generation for ML models."""

import logging
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)


class SHAPExplainer:
    

    def __init__(self, model: Any, feature_names: List[str]):
        self.model = model
        self.feature_names = feature_names
        self._explainer = None

    def _get_explainer(self):
        if self._explainer is not None:
            return self._explainer
        try:
            import shap

            # TreeExplainer is fastest for tree-based models
            self._explainer = shap.TreeExplainer(self.model)
            logger.info("Using SHAP TreeExplainer")
        except Exception as exc:
            logger.warning(
                "TreeExplainer failed (%s), falling back to KernelExplainer", exc
            )
            import shap

            background = np.zeros((1, len(self.feature_names)))
            self._explainer = shap.KernelExplainer(
                self.model.predict_proba, background
            )
        return self._explainer

    def explain(self, features: Dict[str, float]) -> Dict[str, float]:
        """
        Compute SHAP values for a single prediction.

        Returns a dict mapping feature_name → shap_value.
        """
        X = np.array([[features.get(f, 0.0) for f in self.feature_names]])
        explainer = self._get_explainer()
        shap_values = explainer.shap_values(X)

        # For binary classifiers, shap_values may be a list [class0, class1]
        if isinstance(shap_values, list):
            values = shap_values[1][0]
        else:
            # 3-D array from TreeExplainer with output_type="probability"
            if shap_values.ndim == 3:
                values = shap_values[0, :, 1]
            else:
                values = shap_values[0]

        return {
            name: float(val)
            for name, val in zip(self.feature_names, values)
        }


class LIMEExplainer:
    """
    Wraps LIME LimeTabularExplainer for secondary cross-method comparison.

    Used alongside SHAP to provide secondary cross-method comparison.
    """

    def __init__(
        self,
        model: Any,
        feature_names: List[str],
        training_data: Optional[np.ndarray] = None,
        num_samples: int = 100,
        random_state: int = 42,
    ):
        self.model = model
        self.feature_names = feature_names
        self.num_samples = num_samples
        self.random_state = random_state
        # Use provided training data or a zero background
        self._training_data = (
            training_data
            if training_data is not None
            else np.zeros((10, len(feature_names)))
        )
        self._explainer = None

    def _get_explainer(self):
        if self._explainer is not None:
            return self._explainer
        try:
            from lime.lime_tabular import LimeTabularExplainer

            self._explainer = LimeTabularExplainer(
                training_data=self._training_data,
                feature_names=self.feature_names,
                mode="classification",
                random_state=self.random_state,
            )
            logger.info("LIME LimeTabularExplainer initialised")
        except ImportError:
            logger.warning("LIME not installed; LIMEExplainer will return empty dict")
            self._explainer = None
        return self._explainer

    def explain(self, features: Dict[str, float], num_features: Optional[int] = None) -> Dict[str, float]:
        """
        Compute LIME feature attributions for a single prediction.

        Returns a dict mapping feature_name → lime_weight.
        Returns an empty dict if LIME is not installed.
        """
        explainer = self._get_explainer()
        if explainer is None:
            return {}

        n_features = num_features if num_features is not None else len(self.feature_names)
        X = np.array([[features.get(f, 0.0) for f in self.feature_names]])

        try:
            exp = explainer.explain_instance(
                X[0],
                self.model.predict_proba,
                num_features=n_features,
                num_samples=self.num_samples,
            )
            # Map feature index back to name; LIME returns (feature_str, weight)
            result: Dict[str, float] = {}
            for feat_str, weight in exp.as_list():
                # feat_str may be "feature_name <= value" etc; map by index
                for i, name in enumerate(self.feature_names):
                    if name in feat_str:
                        result[name] = float(weight)
                        break
            # Fill missing features with 0.0
            for name in self.feature_names:
                result.setdefault(name, 0.0)
            return result
        except Exception as exc:
            logger.warning("LIME explain failed: %s", exc)
            return {name: 0.0 for name in self.feature_names}
