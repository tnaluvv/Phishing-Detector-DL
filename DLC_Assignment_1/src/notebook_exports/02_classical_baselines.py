# Exported from 02_classical_baselines.ipynb.
# The Jupyter notebook is the authoritative interactive version.

# %% Cell 1
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import joblib
import time
import gc

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
    classification_report,
    precision_recall_curve,
    roc_curve
)

RANDOM_STATE = 42

np.random.seed(RANDOM_STATE)

PROJECT_ROOT = Path.home() / "DLC_Assignment_1"

FINAL_DIR = PROJECT_ROOT / "data" / "processed" / "final_clean"
MODELS_DIR = PROJECT_ROOT / "models"
RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = PROJECT_ROOT / "figures"

assert FINAL_DIR.exists(), f"Not found: {FINAL_DIR}"

print("Project root:", PROJECT_ROOT)
print("Dataset directory:", FINAL_DIR)
print("SUCCESS: Environment ready")

# %% Cell 2
datasets = {}

for split in ["train", "validation", "test"]:

    X = np.load(
        FINAL_DIR / f"X_{split}.npy",
        mmap_mode="r"
    )

    y = np.load(
        FINAL_DIR / f"y_{split}.npy",
        mmap_mode="r"
    )

    attacks = np.load(
        FINAL_DIR / f"attack_types_{split}.npy",
        mmap_mode="r"
    )

    assert len(X) == len(y) == len(attacks)
    assert X.shape[1] == 67
    assert np.isin(y, [0, 1]).all()

    datasets[split] = {
        "X": X,
        "y": y,
        "attack_types": attacks
    }

    print(f"\n{split.upper()}")
    print("Shape:", X.shape)
    print("Benign:", int((y == 0).sum()))
    print("Attack:", int((y == 1).sum()))

X_train = datasets["train"]["X"]
y_train = datasets["train"]["y"]

X_val = datasets["validation"]["X"]
y_val = datasets["validation"]["y"]

X_test = datasets["test"]["X"]
y_test = datasets["test"]["y"]

print("\nSUCCESS: All datasets loaded")

# %% Cell 3
from sklearn.linear_model import LogisticRegression
import time
import joblib

start_time = time.time()

logistic_model = LogisticRegression(
    max_iter=1000,
    class_weight="balanced",
    solver="lbfgs",
    random_state=42
)

print("Training Logistic Regression...")

logistic_model.fit(X_train, y_train)

training_time = time.time() - start_time

joblib.dump(
    logistic_model,
    PROJECT_ROOT / "models" / "logistic_regression.joblib"
)

print("SUCCESS: Logistic Regression trained")
print(f"Training time: {training_time:.2f} seconds")
print("Number of features:", logistic_model.n_features_in_)
print("Classes:", logistic_model.classes_)
print("Model saved successfully")

# %% Cell 4
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
    classification_report
)

import pandas as pd

print("Evaluating Logistic Regression...")

y_val_pred = logistic_model.predict(X_val)
y_val_prob = logistic_model.predict_proba(X_val)[:, 1]

lr_metrics = {
    "Model": "Logistic Regression",
    "Split": "Validation",
    "Accuracy": accuracy_score(y_val, y_val_pred),
    "Precision": precision_score(y_val, y_val_pred, zero_division=0),
    "Recall": recall_score(y_val, y_val_pred, zero_division=0),
    "F1": f1_score(y_val, y_val_pred, zero_division=0),
    "ROC_AUC": roc_auc_score(y_val, y_val_prob),
    "PR_AUC_AP": average_precision_score(y_val, y_val_prob),
    "Training_Time": training_time
}

lr_results = pd.DataFrame([lr_metrics])

display(lr_results.round(6))

print("\nClassification Report:")
print(classification_report(
    y_val,
    y_val_pred,
    target_names=["BENIGN", "ATTACK"],
    digits=4,
    zero_division=0
))

print("\nConfusion Matrix:")
print(confusion_matrix(y_val, y_val_pred))

lr_results.to_csv(
    PROJECT_ROOT / "results" / "logistic_regression_validation.csv",
    index=False
)

print("\nSUCCESS: Validation completed")

# %% Cell 5
from sklearn.ensemble import RandomForestClassifier
import time
import joblib

rf_start_time = time.time()

rf_model = RandomForestClassifier(
    n_estimators=100,
    max_depth=15,
    min_samples_leaf=5,
    max_features="sqrt",
    class_weight="balanced_subsample",
    n_jobs=2,
    random_state=42
)

print("Training Random Forest...")

rf_model.fit(X_train, y_train)

rf_training_time = time.time() - rf_start_time

joblib.dump(
    rf_model,
    PROJECT_ROOT / "models" / "random_forest.joblib"
)

print("SUCCESS: Random Forest trained")
print(f"Training time: {rf_training_time:.2f} seconds")
print("Number of trees:", len(rf_model.estimators_))
print("Number of features:", rf_model.n_features_in_)
print("Classes:", rf_model.classes_)
print("Model saved successfully")

# %% Cell 6
print("Evaluating Random Forest...")

rf_val_pred = rf_model.predict(X_val)
rf_val_prob = rf_model.predict_proba(X_val)[:, 1]

rf_metrics = {
    "Model": "Random Forest",
    "Split": "Validation",
    "Accuracy": accuracy_score(y_val, rf_val_pred),
    "Precision": precision_score(
        y_val, rf_val_pred, zero_division=0
    ),
    "Recall": recall_score(
        y_val, rf_val_pred, zero_division=0
    ),
    "F1": f1_score(
        y_val, rf_val_pred, zero_division=0
    ),
    "ROC_AUC": roc_auc_score(y_val, rf_val_prob),
    "PR_AUC_AP": average_precision_score(
        y_val, rf_val_prob
    ),
    "Training_Time": rf_training_time
}

rf_results = pd.DataFrame([rf_metrics])

display(rf_results.round(6))

print("\nClassification Report:")
print(classification_report(
    y_val,
    rf_val_pred,
    target_names=["BENIGN", "ATTACK"],
    digits=4,
    zero_division=0
))

print("\nConfusion Matrix:")
print(confusion_matrix(y_val, rf_val_pred))

rf_results.to_csv(
    PROJECT_ROOT / "results" /
    "random_forest_validation.csv",
    index=False
)

print("\nSUCCESS: Random Forest validation completed")

# %% Cell 7
import matplotlib.pyplot as plt
import pandas as pd

baseline_comparison = pd.concat(
    [lr_results, rf_results],
    ignore_index=True
)

display(baseline_comparison.round(6))

baseline_comparison.to_csv(
    PROJECT_ROOT / "results" /
    "classical_baselines_comparison.csv",
    index=False
)

metrics = [
    "Accuracy",
    "Precision",
    "Recall",
    "F1",
    "ROC_AUC",
    "PR_AUC_AP"
]

ax = baseline_comparison.set_index("Model")[
    metrics
].T.plot(
    kind="bar",
    figsize=(12, 6),
    color=["#2563eb", "#f59e0b"],
    width=0.75
)

ax.set_title(
    "Classical ML Models - Validation Performance",
    fontsize=14,
    fontweight="bold"
)

ax.set_ylabel("Score")
ax.set_xlabel("Evaluation Metrics")
ax.set_ylim(0, 1.1)
ax.legend(title="Model")
ax.grid(axis="y", alpha=0.3)

for container in ax.containers:
    ax.bar_label(
        container,
        fmt="%.3f",
        fontsize=9,
        padding=3
    )

plt.xticks(rotation=0)
plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" /
    "classical_baselines_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Model comparison saved")

# %% Cell 8
from sklearn.metrics import confusion_matrix
from sklearn.metrics import ConfusionMatrixDisplay
import matplotlib.pyplot as plt

models = {
    "Logistic Regression": logistic_model,
    "Random Forest": rf_model
}

fig, axes = plt.subplots(1, 2, figsize=(13, 5))

for ax, (name, model) in zip(axes, models.items()):

    predictions = model.predict(X_val)

    cm = confusion_matrix(
        y_val,
        predictions,
        labels=[0, 1]
    )

    disp = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["BENIGN", "ATTACK"]
    )

    disp.plot(
        ax=ax,
        cmap="Blues",
        colorbar=False,
        values_format="d"
    )

    ax.set_title(name)

    tn, fp, fn, tp = cm.ravel()

    print(f"\n{name}")
    print(f"True Negatives:  {tn:,}")
    print(f"False Positives: {fp:,}")
    print(f"False Negatives: {fn:,}")
    print(f"True Positives:  {tp:,}")

fig.suptitle(
    "Classical ML Models - Validation Confusion Matrices",
    fontsize=14,
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" /
    "classical_confusion_matrices.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Confusion matrices saved")

# %% Cell 9
from sklearn.metrics import (
    roc_curve,
    roc_auc_score,
    precision_recall_curve,
    average_precision_score
)

fig, axes = plt.subplots(1, 2, figsize=(15, 6))

models = {
    "Logistic Regression": logistic_model,
    "Random Forest": rf_model
}

for name, model in models.items():

    probabilities = model.predict_proba(X_val)[:, 1]

    # ROC Curve
    fpr, tpr, _ = roc_curve(y_val, probabilities)
    roc_auc = roc_auc_score(y_val, probabilities)

    axes[0].plot(
        fpr, tpr,
        linewidth=2,
        label=f"{name} (AUC = {roc_auc:.4f})"
    )

    # Precision-Recall Curve
    precision, recall, _ = precision_recall_curve(
        y_val, probabilities
    )

    ap = average_precision_score(y_val, probabilities)

    axes[1].plot(
        recall, precision,
        linewidth=2,
        label=f"{name} (AP = {ap:.4f})"
    )

# ROC baseline
axes[0].plot(
    [0, 1], [0, 1],
    linestyle="--",
    color="gray",
    label="Random classifier"
)

axes[0].set_title("ROC Curves")
axes[0].set_xlabel("False Positive Rate")
axes[0].set_ylabel("True Positive Rate")
axes[0].legend()
axes[0].grid(alpha=0.3)

# Precision-Recall baseline
baseline = (y_val == 1).mean()

axes[1].axhline(
    baseline,
    linestyle="--",
    color="gray",
    label=f"Baseline = {baseline:.4f}"
)

axes[1].set_title("Precision-Recall Curves")
axes[1].set_xlabel("Recall")
axes[1].set_ylabel("Precision")
axes[1].legend()
axes[1].grid(alpha=0.3)

fig.suptitle(
    "Classical ML Models - Validation Curves",
    fontsize=15,
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" /
    "classical_roc_pr_curves.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: ROC and PR curves saved")

# %% Cell 10
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score
)

baseline_records = []

for name, model in {
    "Logistic Regression": logistic_model,
    "Random Forest": rf_model
}.items():

    predictions = model.predict(X_val)
    probabilities = model.predict_proba(X_val)[:, 1]

    baseline_records.append({
        "Model": name,
        "Split": "Validation",
        "Features": X_val.shape[1],
        "Samples": len(y_val),
        "Accuracy": accuracy_score(y_val, predictions),
        "Precision": precision_score(
            y_val, predictions, zero_division=0
        ),
        "Recall": recall_score(
            y_val, predictions, zero_division=0
        ),
        "F1": f1_score(
            y_val, predictions, zero_division=0
        ),
        "ROC_AUC": roc_auc_score(
            y_val, probabilities
        ),
        "PR_AUC_AP": average_precision_score(
            y_val, probabilities
        )
    })

baseline_summary = pd.DataFrame(baseline_records)

display(baseline_summary.round(6))

baseline_summary.to_csv(
    PROJECT_ROOT / "results" /
    "classical_baseline_summary.csv",
    index=False
)

best_model = baseline_summary.loc[
    baseline_summary["PR_AUC_AP"].idxmax()
]

print("=" * 65)
print("PART B - CLASSICAL MACHINE LEARNING")
print("=" * 65)

print("Models trained: 2")
print("Input features:", X_val.shape[1])
print("Validation samples:", len(y_val))
print("Best model by Average Precision:", best_model["Model"])
print("Best AP:", round(best_model["PR_AUC_AP"], 6))
print("Test set reserved for final evaluation")

print("=" * 65)
print("SUCCESS: Part B baseline summary completed")

# %% Cell 11

