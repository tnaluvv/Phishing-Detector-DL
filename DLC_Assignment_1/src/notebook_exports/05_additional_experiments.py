# Exported from 05_additional_experiments.ipynb.
# The Jupyter notebook is the authoritative interactive version.

# %% Cell 1
import os
import gc
import time
import json
import random
import joblib
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path

import torch
import torch.nn as nn

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
    precision_recall_curve
)

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

PROJECT_ROOT = Path.cwd()

if PROJECT_ROOT.name == "notebooks":
    PROJECT_ROOT = PROJECT_ROOT.parent

DATA_DIR = PROJECT_ROOT / "data" / "processed" / "final_clean"
MODEL_DIR = PROJECT_ROOT / "models"
RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = PROJECT_ROOT / "figures"

SEED = 42

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

print("=" * 60)
print("PART E - ADDITIONAL EXPERIMENTS")
print("=" * 60)

print("Project:", PROJECT_ROOT)
print("Dataset:", DATA_DIR)
print("Device:", device)

if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))

print("\nSUCCESS: Environment initialized")

# %% Cell 2
X_train = np.load(
    DATA_DIR / "X_train.npy",
    mmap_mode="r"
)

y_train = np.load(
    DATA_DIR / "y_train.npy"
).ravel()

X_val = np.load(
    DATA_DIR / "X_validation.npy",
    mmap_mode="r"
)

y_val = np.load(
    DATA_DIR / "y_validation.npy"
).ravel()

logistic_model = joblib.load(
    MODEL_DIR / "logistic_regression.joblib"
)

rf_model = joblib.load(
    MODEL_DIR / "random_forest.joblib"
)

assert X_train.shape[1] == 67
assert X_val.shape[1] == 67

assert len(X_train) == len(y_train)
assert len(X_val) == len(y_val)

print("Training shape:", X_train.shape)
print("Validation shape:", X_val.shape)

print("\nLogistic Regression:")
print(logistic_model.get_params())

print("\nRandom Forest:")
print(rf_model.get_params())

print("\nSUCCESS: Datasets and models loaded")

# %% Cell 3
def calculate_extended_metrics(
    model_name,
    y_true,
    probabilities,
    threshold=0.5
):
    predictions = (
        probabilities >= threshold
    ).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_true,
        predictions,
        labels=[0, 1]
    ).ravel()

    return {
        "Model": model_name,
        "Threshold": threshold,
        "Accuracy": accuracy_score(
            y_true, predictions
        ),
        "Precision": precision_score(
            y_true, predictions,
            zero_division=0
        ),
        "Recall": recall_score(
            y_true, predictions,
            zero_division=0
        ),
        "F1": f1_score(
            y_true, predictions,
            zero_division=0
        ),
        "Macro_F1": f1_score(
            y_true, predictions,
            average="macro"
        ),
        "Weighted_F1": f1_score(
            y_true, predictions,
            average="weighted"
        ),
        "ROC_AUC": roc_auc_score(
            y_true, probabilities
        ),
        "Average_Precision": average_precision_score(
            y_true, probabilities
        ),
        "FPR": fp / max(fp + tn, 1),
        "FNR": fn / max(fn + tp, 1),
        "Specificity": tn / max(tn + fp, 1),
        "TN": tn,
        "FP": fp,
        "FN": fn,
        "TP": tp
    }


def find_best_threshold(y_true, probabilities):
    precision, recall, thresholds = (
        precision_recall_curve(
            y_true,
            probabilities
        )
    )

    f1 = (
        2 * precision[:-1] * recall[:-1]
        / (
            precision[:-1]
            + recall[:-1]
            + 1e-12
        )
    )

    index = np.argmax(f1)

    return float(thresholds[index])


print("SUCCESS: Extended evaluation functions ready")

# %% Cell 4
lr_probabilities = logistic_model.predict_proba(
    X_val
)[:, 1]

rf_probabilities = rf_model.predict_proba(
    X_val
)[:, 1]

mlp_probabilities = np.load(
    RESULTS_DIR / "mlp_validation_probabilities.npy"
).ravel()

assert len(mlp_probabilities) == len(y_val)

model_probabilities = {
    "Logistic Regression": lr_probabilities,
    "Random Forest": rf_probabilities,
    "MLP": mlp_probabilities
}

extended_records = []

for name, probabilities in model_probabilities.items():

    default_result = calculate_extended_metrics(
        name,
        y_val,
        probabilities,
        threshold=0.5
    )

    default_result["Strategy"] = "Default"

    best_threshold = find_best_threshold(
        y_val,
        probabilities
    )

    optimized_result = calculate_extended_metrics(
        name,
        y_val,
        probabilities,
        threshold=best_threshold
    )

    optimized_result["Strategy"] = "Optimized"

    extended_records.extend([
        default_result,
        optimized_result
    ])

extended_df = pd.DataFrame(extended_records)

extended_df.to_csv(
    RESULTS_DIR / "extended_validation_metrics.csv",
    index=False
)

display(extended_df.round(6))

print("\nSUCCESS: Extended validation metrics saved")

# %% Cell 5
metrics = [
    "Precision",
    "Recall",
    "F1",
    "Macro_F1",
    "Average_Precision",
    "FPR"
]

optimized_df = extended_df[
    extended_df["Strategy"] == "Optimized"
].copy()

plot_df = optimized_df.set_index("Model")[metrics]

ax = plot_df.T.plot(
    kind="bar",
    figsize=(14, 7),
    width=0.75,
    color=["#2563EB", "#F59E0B", "#16A34A"],
    edgecolor="black",
    linewidth=0.4
)

ax.set_title(
    "Extended Validation Performance Comparison",
    fontsize=16,
    fontweight="bold"
)

ax.set_ylabel("Score")
ax.set_xlabel("Evaluation Metric")
ax.set_ylim(0, 1.12)

ax.grid(
    axis="y",
    alpha=0.25
)

plt.xticks(rotation=0)

for container in ax.containers:
    ax.bar_label(
        container,
        fmt="%.3f",
        fontsize=8,
        padding=3
    )

plt.legend(title="Model")
plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "extended_model_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Extended comparison figure saved")

# %% Cell 6

