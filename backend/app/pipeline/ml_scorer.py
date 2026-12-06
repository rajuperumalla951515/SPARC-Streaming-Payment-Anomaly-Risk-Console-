from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

from app.config import settings


class AnomalyScorer:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.model: IsolationForest | None = None
        self.anomaly_floor = -0.03

    @staticmethod
    def _baseline() -> np.ndarray:
        rng = np.random.default_rng(42)
        return np.column_stack([
            rng.lognormal(7.5, 1.0, 20_000),
            rng.poisson(1.5, 20_000),
            rng.exponential(0.5, 20_000),
            rng.exponential(5, 20_000),
            rng.poisson(1, 20_000),
        ])

    def _calibrate(self) -> None:
        if self.model is None:
            raise RuntimeError("Anomaly model has not been initialized")
        baseline_scores = self.model.decision_function(np.log1p(self._baseline()))
        self.anomaly_floor = min(-1e-6, float(np.quantile(baseline_scores, 0.01)))

    def train(self) -> None:
        if self.path.exists():
            stored = joblib.load(self.path)
            if isinstance(stored, dict):
                self.model = stored["model"]
                self.anomaly_floor = float(stored["anomaly_floor"])
                return
            self.model = stored
            self._calibrate()
        else:
            self.model = IsolationForest(
                n_estimators=150,
                contamination=0.04,
                random_state=42,
                n_jobs=-1,
            ).fit(np.log1p(self._baseline()))
            self._calibrate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": self.model, "anomaly_floor": self.anomaly_floor}, self.path)

    def score(self, features: dict) -> tuple[int, list[str]]:
        if self.model is None:
            raise RuntimeError("Anomaly model has not been initialized")
        vector = np.array([[
            max(0, features["amount"]),
            features["sender_txn_5m"],
            abs(features["spend_zscore"]),
            features["geo_speed_kmh"],
            features["device_senders_15m"],
        ]])
        raw = float(self.model.decision_function(np.log1p(vector))[0])
        score = max(0, min(100, int(round(100 * (0 - raw) / (0 - self.anomaly_floor)))))
        contributors = []
        if features["spend_zscore"] >= 4:
            contributors.append(f"spend_zscore_{features['spend_zscore']:.1f}")
        if features["geo_speed_kmh"] >= 500:
            contributors.append(f"geo_speed_{features['geo_speed_kmh']:.0f}kmh")
        if features["sender_txn_5m"] >= 5:
            contributors.append(f"velocity_{features['sender_txn_5m']}x")
        return score, contributors or ["baseline_pattern"]


ml_scorer = AnomalyScorer(settings.model_path)
