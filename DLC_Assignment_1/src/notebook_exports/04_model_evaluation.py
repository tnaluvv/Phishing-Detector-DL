# Exported from 04_model_evaluation.ipynb.
# The Jupyter notebook is the authoritative interactive version.

# %% Cell 1
import os
import json
import time
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import torch
import torch.nn as nn

from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
    ConfusionMatrixDisplay,
    classification_report,
    roc_curve,
    precision_recall_curve
)

PROJECT_ROOT = Path.cwd()

if PROJECT_ROOT.name == "notebooks":
    PROJECT_ROOT = PROJECT_ROOT.parent

DATA_DIR = PROJECT_ROOT / "data" / "processed" / "final_clean"
MODELS_DIR = PROJECT_ROOT / "models"
RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = PROJECT_ROOT / "figures"

RESULTS_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

print("=" * 60)
print("PART D - FINAL MODEL EVALUATION")
print("=" * 60)

print("Project:", PROJECT_ROOT)
print("Device:", device)

print("\nSaved model files:")

for path in MODELS_DIR.iterdir():
    print(path.name)

print("\nSUCCESS: Evaluation environment ready")

# %% Cell 2
X_val = np.load(
    DATA_DIR / "X_validation.npy",
    mmap_mode="r"
)

y_val = np.load(
    DATA_DIR / "y_validation.npy"
).reshape(-1).astype(int)

X_test = np.load(
    DATA_DIR / "X_test.npy",
    mmap_mode="r"
)

y_test = np.load(
    DATA_DIR / "y_test.npy"
).reshape(-1).astype(int)

attack_types_test = np.load(
    DATA_DIR / "attack_types_test.npy",
    allow_pickle=True
).reshape(-1)

assert X_val.shape[1] == 67
assert X_test.shape[1] == 67

assert len(X_val) == len(y_val)
assert len(X_test) == len(y_test)
assert len(y_test) == len(attack_types_test)

assert set(np.unique(y_val)) == {0, 1}
assert set(np.unique(y_test)) == {0, 1}

for name, X, y in [
    ("VALIDATION", X_val, y_val),
    ("TEST", X_test, y_test)
]:
    print("\n" + name)
    print("Shape:", X.shape)
    print("Benign:", np.sum(y == 0))
    print("Attack:", np.sum(y == 1))
    print("Attack percentage:", round(y.mean() * 100, 4))

print("\nSUCCESS: Final datasets loaded")

# %% Cell 3
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

classical_models = {}

for path in MODELS_DIR.glob("*.joblib"):

    if not any(
        word in path.stem.lower()
        for word in ["logistic", "forest", "lr_model", "rf_model"]
    ):
        continue

    obj = joblib.load(path)

    if isinstance(obj, LogisticRegression):
        classical_models["Logistic Regression"] = obj

    elif isinstance(obj, RandomForestClassifier):
        classical_models["Random Forest"] = obj

assert len(classical_models) == 2, (
    "Check classical model filenames in models directory"
)


class IntrusionMLP(nn.Module):

    def __init__(self):
        super().__init__()

        self.network = nn.Sequential(
            nn.Linear(67, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(),
            nn.Dropout(0.3),

            nn.Linear(256, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.3),

            nn.Linear(128, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(0.3),

            nn.Linear(64, 1)
        )

    def forward(self, x):
        return self.network(x)


checkpoint_files = [
    p for p in MODELS_DIR.iterdir()
    if p.suffix in [".pt", ".pth"]
]

best_files = [
    p for p in checkpoint_files
    if "best" in p.stem.lower()
]

if len(best_files) == 1:
    checkpoint_path = best_files[0]
elif len(checkpoint_files) == 1:
    checkpoint_path = checkpoint_files[0]
else:
    raise RuntimeError(
        f"Select the best MLP checkpoint manually: {checkpoint_files}"
    )

checkpoint = torch.load(
    checkpoint_path,
    map_location=device,
    weights_only=True
)

if "model_state_dict" in checkpoint:
    state_dict = checkpoint["model_state_dict"]

elif "state_dict" in checkpoint:
    state_dict = checkpoint["state_dict"]

else:
    state_dict = checkpoint

mlp_model = IntrusionMLP().to(device)

mlp_model.load_state_dict(state_dict)
mlp_model.eval()

print("Loaded:", list(classical_models.keys()))
print("MLP checkpoint:", checkpoint_path.name)
print("MLP parameters:", sum(
    p.numel() for p in mlp_model.parameters()
))

print("\nSUCCESS: All three models loaded")

# %% Cell 4
def predict_mlp(model, X, batch_size=4096):

    probabilities = []

    model.eval()

    with torch.inference_mode():

        for start in range(0, len(X), batch_size):

            batch = torch.tensor(
                X[start:start + batch_size],
                dtype=torch.float32,
                device=device
            )

            logits = model(batch)

            probs = torch.sigmoid(logits)

            probabilities.append(
                probs.cpu().numpy().reshape(-1)
            )

    return np.concatenate(probabilities)


def find_best_threshold(y_true, probabilities):

    precision, recall, thresholds = (
        precision_recall_curve(y_true, probabilities)
    )

    denominator = precision[:-1] + recall[:-1]

    f1_values = np.divide(
        2 * precision[:-1] * recall[:-1],
        denominator,
        out=np.zeros_like(denominator),
        where=denominator != 0
    )

    best_idx = np.argmax(f1_values)

    return (
        float(thresholds[best_idx]),
        float(f1_values[best_idx])
    )


validation_probabilities = {}

for name, model in classical_models.items():

    print("Evaluating:", name)

    positive_index = list(model.classes_).index(1)

    validation_probabilities[name] = (
        model.predict_proba(X_val)[:, positive_index]
    )

validation_probabilities["MLP"] = predict_mlp(
    mlp_model, X_val
)

thresholds_by_model = {}
threshold_records = []

for name, probabilities in validation_probabilities.items():

    threshold, best_f1 = find_best_threshold(
        y_val, probabilities
    )

    thresholds_by_model[name] = threshold

    threshold_records.append({
        "Model": name,
        "Default_Threshold": 0.5,
        "Optimized_Threshold": threshold,
        "Default_F1": f1_score(
            y_val,
            probabilities >= 0.5,
            zero_division=0
        ),
        "Optimized_F1": best_f1,
        "ROC_AUC": roc_auc_score(y_val, probabilities),
        "Average_Precision": average_precision_score(
            y_val, probabilities
        )
    })

threshold_df = pd.DataFrame(threshold_records)

display(threshold_df)

threshold_df.to_csv(
    RESULTS_DIR / "all_models_thresholds.csv",
    index=False
)

with open(
    RESULTS_DIR / "optimized_thresholds.json",
    "w"
) as f:
    json.dump(thresholds_by_model, f, indent=4)

print("SUCCESS: All thresholds optimized")

# %% Cell 5
test_probabilities = {}
inference_times = {}

for name, model in classical_models.items():

    print("Testing:", name)

    start = time.perf_counter()

    positive_index = list(model.classes_).index(1)

    test_probabilities[name] = (
        model.predict_proba(X_test)[:, positive_index]
    )

    inference_times[name] = time.perf_counter() - start

print("Testing: MLP")

if device.type == "cuda":
    torch.cuda.synchronize()

start = time.perf_counter()

test_probabilities["MLP"] = predict_mlp(
    mlp_model, X_test
)

if device.type == "cuda":
    torch.cuda.synchronize()

inference_times["MLP"] = time.perf_counter() - start

test_records = []
test_predictions = {}

for name, probabilities in test_probabilities.items():

    for threshold_type, threshold in [
        ("Default", 0.5),
        ("Optimized", thresholds_by_model[name])
    ]:

        predictions = (
            probabilities >= threshold
        ).astype(int)

        test_predictions[(name, threshold_type)] = predictions

        tn, fp, fn, tp = confusion_matrix(
            y_test, predictions, labels=[0, 1]
        ).ravel()

        test_records.append({
            "Model": name,
            "Threshold_Type": threshold_type,
            "Threshold": threshold,
            "Accuracy": accuracy_score(y_test, predictions),
            "Precision": precision_score(
                y_test, predictions, zero_division=0
            ),
            "Recall": recall_score(
                y_test, predictions, zero_division=0
            ),
            "F1": f1_score(
                y_test, predictions, zero_division=0
            ),
            "ROC_AUC": roc_auc_score(
                y_test, probabilities
            ),
            "PR_AUC_AP": average_precision_score(
                y_test, probabilities
            ),
            "FPR": fp / (fp + tn),
            "TN": tn,
            "FP": fp,
            "FN": fn,
            "TP": tp,
            "Inference_Time": inference_times[name]
        })

final_test_df = pd.DataFrame(test_records)

display(final_test_df.round(6))

final_test_df.to_csv(
    RESULTS_DIR / "historical_model_evaluation_test_metrics.csv",
    index=False
)

print("\nSUCCESS: Final test evaluation completed")

# %% Cell 6
optimized_df = final_test_df[
    final_test_df["Threshold_Type"] == "Optimized"
].copy()

metrics = [
    "Accuracy",
    "Precision",
    "Recall",
    "F1",
    "ROC_AUC",
    "PR_AUC_AP"
]

ax = optimized_df.set_index("Model")[metrics].T.plot(
    kind="bar",
    figsize=(15, 8),
    color=["#2563eb", "#f59e0b", "#16a34a"],
    width=0.8
)

for container in ax.containers:
    ax.bar_label(
        container,
        fmt="%.3f",
        fontsize=8,
        padding=3
    )

ax.set_title(
    "Final Test Performance - All Models",
    fontsize=17,
    fontweight="bold"
)

ax.set_ylabel("Score")
ax.set_xlabel("Evaluation Metrics")
ax.set_ylim(0, 1.12)

plt.xticks(rotation=0)
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "historical_model_evaluation_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Final comparison chart saved")

# %% Cell 7
fig, axes = plt.subplots(1, 3, figsize=(19, 6))

for ax, name in zip(axes, test_probabilities.keys()):

    predictions = test_predictions[(name, "Optimized")]

    cm = confusion_matrix(
        y_test, predictions, labels=[0, 1]
    )

    ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["BENIGN", "ATTACK"]
    ).plot(
        ax=ax,
        cmap="Blues",
        values_format="d",
        colorbar=False
    )

    ax.set_title(name, fontweight="bold")

plt.suptitle(
    "Final Test Confusion Matrices",
    fontsize=17,
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "final_confusion_matrices.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()


fig, axes = plt.subplots(1, 2, figsize=(16, 7))

for name, probabilities in test_probabilities.items():

    fpr, tpr, _ = roc_curve(y_test, probabilities)

    auc = roc_auc_score(y_test, probabilities)

    axes[0].plot(
        fpr, tpr,
        label=f"{name}: {auc:.4f}"
    )

    precision, recall, _ = precision_recall_curve(
        y_test, probabilities
    )

    ap = average_precision_score(
        y_test, probabilities
    )

    axes[1].plot(
        recall, precision,
        label=f"{name}: {ap:.4f}"
    )

axes[0].plot([0, 1], [0, 1], "--", color="gray")
axes[0].set_title("Test ROC Curves")
axes[0].set_xlabel("False Positive Rate")
axes[0].set_ylabel("True Positive Rate")

axes[1].axhline(
    y_test.mean(),
    linestyle="--",
    color="gray",
    label="Random baseline"
)

axes[1].set_title("Test Precision-Recall Curves")
axes[1].set_xlabel("Recall")
axes[1].set_ylabel("Precision")

for ax in axes:
    ax.legend()
    ax.grid(alpha=0.3)

plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "historical_model_evaluation_roc_pr_curves.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Final evaluation curves saved")

# %% Cell 8
attack_records = []

unique_attacks = np.unique(
    attack_types_test[y_test == 1]
)

for name in test_probabilities.keys():

    predictions = test_predictions[(name, "Optimized")]

    for attack_type in unique_attacks:

        mask = (
            (attack_types_test == attack_type)
            & (y_test == 1)
        )

        total = int(mask.sum())

        detected = int(
            np.sum(predictions[mask] == 1)
        )

        missed = total - detected

        attack_records.append({
            "Model": name,
            "Attack_Type": str(attack_type),
            "Total": total,
            "Detected": detected,
            "Missed": missed,
            "Detection_Rate": detected / total
        })

attack_df = pd.DataFrame(attack_records)

display(attack_df)

attack_df.to_csv(
    RESULTS_DIR / "unseen_attack_detection.csv",
    index=False
)

pivot_df = attack_df.pivot(
    index="Attack_Type",
    columns="Model",
    values="Detection_Rate"
)

ax = pivot_df.plot(
    kind="barh",
    figsize=(13, 8),
    width=0.8
)

ax.set_title(
    "Detection Rate by Unseen Attack Type",
    fontsize=16,
    fontweight="bold"
)

ax.set_xlabel("Detection Rate")
ax.set_ylabel("Attack Type")
ax.set_xlim(0, 1.15)

for container in ax.containers:
    ax.bar_label(
        container,
        fmt="%.2f",
        padding=3,
        fontsize=9
    )

plt.grid(axis="x", alpha=0.3)
plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "unseen_attack_detection.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("=" * 65)
print("PART D - FINAL EVALUATION SUMMARY")
print("=" * 65)

print("Models evaluated:", len(test_probabilities))
print("Test samples:", len(y_test))
print("Attack categories:", len(unique_attacks))

display(
    optimized_df[
        ["Model", "Precision", "Recall", "F1", "ROC_AUC", "PR_AUC_AP"]
    ].round(6)
)

print("SUCCESS: Unseen attack analysis completed")

# %% Cell 9
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)

display(final_test_df.round(6))

print("\nVALIDATION THRESHOLDS")
display(threshold_df.round(6))

print("\nFINAL TEST RESULTS")
display(optimized_df.round(6))

# %% Cell 10
audit_records = []

for folder in [
    "notebooks",
    "models",
    "results",
    "figures",
    "src"
]:

    directory = PROJECT_ROOT / folder

    print(f"\n{'=' * 60}")
    print(folder.upper())
    print("=" * 60)

    if not directory.exists():
        print("MISSING")
        continue

    for path in sorted(directory.rglob("*")):

        if path.is_file():

            size_mb = path.stat().st_size / 1024**2

            print(f"{path.name} | {size_mb:.3f} MB")

            audit_records.append({
                "Folder": folder,
                "File": str(path.relative_to(PROJECT_ROOT)),
                "Size_MB": size_mb
            })

audit_df = pd.DataFrame(audit_records)

audit_df.to_csv(
    RESULTS_DIR / "historical_project_files_audit.csv",
    index=False
)

print("\nTotal files:", len(audit_df))
print("SUCCESS: Project audit completed")

# %% Cell 11
dataset_records = []

for split in ["train", "validation", "test"]:

    X = np.load(
        DATA_DIR / f"X_{split}.npy",
        mmap_mode="r"
    )

    y = np.load(
        DATA_DIR / f"y_{split}.npy"
    ).reshape(-1)

    dataset_records.append({
        "Split": split,
        "Samples": len(y),
        "Features": X.shape[1],
        "Benign": int((y == 0).sum()),
        "Attack": int((y == 1).sum()),
        "Attack_Percentage": float(y.mean() * 100)
    })

dataset_summary = pd.DataFrame(dataset_records)

display(dataset_summary)

dataset_summary.to_csv(
    RESULTS_DIR / "final_dataset_summary.csv",
    index=False
)

print("Total samples:", dataset_summary["Samples"].sum())

print("SUCCESS: Dataset summary saved")

# %% Cell 12

