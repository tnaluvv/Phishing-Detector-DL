"""Paths shared by the local web clients."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def configured_model_path() -> Path:
    path = Path(os.environ.get('PHISHING_MODEL_PATH', 'artifacts/pwd2021-v2/model.joblib')).expanduser()
    return path if path.is_absolute() else ROOT / path
