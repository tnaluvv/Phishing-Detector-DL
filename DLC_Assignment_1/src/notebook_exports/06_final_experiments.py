# Exported from 06_final_experiments.ipynb.
# The Jupyter notebook is the authoritative interactive version.

# %% Cell 1
import os
import gc
import time
import random
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import torch
import joblib

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    precision_recall_curve
)

SEED = 42

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

PROJECT_ROOT = Path.cwd()

if PROJECT_ROOT.name == "notebooks":
    PROJECT_ROOT = PROJECT_ROOT.parent

DATA_DIR = PROJECT_ROOT / "data" / "processed" / "final_clean"
RESULTS_DIR = PROJECT_ROOT / "results" / "final_experiments"
MODELS_DIR = PROJECT_ROOT / "models" / "final_experiments"
FIGURES_DIR = PROJECT_ROOT / "figures" / "final_experiments"

# Keep new experiments separate from previous results.
for directory in [RESULTS_DIR, MODELS_DIR, FIGURES_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

print("Project:", PROJECT_ROOT)
print("Data directory:", DATA_DIR)
print("Device:", device)
print("PyTorch:", torch.__version__)

if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))

print("SUCCESS: Environment ready")

# %% Cell 2
# Load the existing training and validation partitions.
X_train = np.load(
    DATA_DIR / "X_train.npy", mmap_mode="r"
)
y_train = np.load(
    DATA_DIR / "y_train.npy"
).ravel()

X_val = np.load(
    DATA_DIR / "X_validation.npy", mmap_mode="r"
)
y_val = np.load(
    DATA_DIR / "y_validation.npy"
).ravel()

for name, X, y in [
    ("TRAIN", X_train, y_train),
    ("VALIDATION", X_val, y_val)
]:
    assert len(X) == len(y)
    assert X.shape[1] == 67
    assert set(np.unique(y)) == {0, 1}

    print(name)
    print("Shape:", X.shape)
    print("Benign:", np.sum(y == 0))
    print("Attack:", np.sum(y == 1))
    print()

print("SUCCESS: Datasets loaded")

# %% Cell 3
def select_threshold(y_true, probabilities):
    # Select the threshold using validation F1 only.
    precision, recall, thresholds = precision_recall_curve(
        y_true, probabilities
    )

    scores = (
        2 * precision[:-1] * recall[:-1]
        / (precision[:-1] + recall[:-1] + 1e-12)
    )

    best_idx = np.argmax(scores)

    return float(thresholds[best_idx])


def calculate_metrics(y_true, probabilities, threshold):
    # Convert probability scores into binary predictions.
    predictions = (probabilities >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_true, predictions, labels=[0, 1]
    ).ravel()

    return {
        "Threshold": threshold,
        "PR_AUC_AP": average_precision_score(
            y_true, probabilities
        ),
        "ROC_AUC": roc_auc_score(
            y_true, probabilities
        ),
        "Precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "Recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "F1": f1_score(
            y_true, predictions, zero_division=0
        ),
        "Macro_F1": f1_score(
            y_true, predictions,
            average="macro", zero_division=0
        ),
        "Weighted_F1": f1_score(
            y_true, predictions,
            average="weighted", zero_division=0
        ),
        "FPR": fp / max(fp + tn, 1),
        "TN": int(tn),
        "FP": int(fp),
        "FN": int(fn),
        "TP": int(tp)
    }


print("SUCCESS: Evaluation functions ready")

# %% Cell 4
lr_records = []

best_lr = None
best_lr_ap = -1

# Compare regularization strengths on validation data.
for C in [0.01, 0.1, 1.0, 10.0]:

    print(f"\nTraining Logistic Regression: C={C}")

    model = LogisticRegression(
        C=C,
        class_weight="balanced",
        max_iter=1000,
        solver="lbfgs",
        random_state=42
    )

    start = time.perf_counter()
    model.fit(X_train, y_train)
    training_time = time.perf_counter() - start

    probabilities = model.predict_proba(X_val)[:, 1]

    threshold = select_threshold(y_val, probabilities)

    metrics = calculate_metrics(
        y_val, probabilities, threshold
    )

    metrics["Model"] = "Logistic Regression"
    metrics["C"] = C
    metrics["Training_Time"] = training_time

    lr_records.append(metrics)

    if metrics["PR_AUC_AP"] > best_lr_ap:
        best_lr_ap = metrics["PR_AUC_AP"]
        best_lr = model

        joblib.dump(
            best_lr,
            MODELS_DIR / "logistic_regression_tuned.joblib"
        )

    print("Validation AP:", metrics["PR_AUC_AP"])
    print("F1:", metrics["F1"])
    print("Training time:", training_time)

lr_tuning_df = pd.DataFrame(lr_records)

lr_tuning_df.to_csv(
    RESULTS_DIR / "logistic_regression_tuning.csv",
    index=False
)

display(
    lr_tuning_df.sort_values(
        "PR_AUC_AP", ascending=False
    )
)

print("SUCCESS: Logistic Regression tuning completed")

# %% Cell 5
rf_records = []
best_rf = None
best_rf_ap = -1

rf_configs = [
    (12, 1),
    (12, 5),
    (24, 1),
    (24, 5),
    (None, 1),
    (None, 5)
]

for depth, leaf in rf_configs:

    print(f"\nTraining RF: depth={depth}, leaf={leaf}")

    model = RandomForestClassifier(
        n_estimators=100,
        max_depth=depth,
        min_samples_leaf=leaf,
        class_weight="balanced",
        random_state=42,
        n_jobs=4
    )

    start = time.perf_counter()
    model.fit(X_train, y_train)
    training_time = time.perf_counter() - start

    probabilities = model.predict_proba(X_val)[:, 1]
    threshold = select_threshold(y_val, probabilities)

    metrics = calculate_metrics(
        y_val, probabilities, threshold
    )

    metrics.update({
        "Model": "Random Forest",
        "Max_Depth": depth,
        "Min_Samples_Leaf": leaf,
        "Training_Time": training_time
    })

    rf_records.append(metrics)

    pd.DataFrame(rf_records).to_csv(
        RESULTS_DIR / "random_forest_tuning.csv",
        index=False
    )

    if metrics["PR_AUC_AP"] > best_rf_ap:
        best_rf_ap = metrics["PR_AUC_AP"]

        joblib.dump(
            model,
            MODELS_DIR / "random_forest_tuned.joblib"
        )

    print("Validation AP:", metrics["PR_AUC_AP"])
    print("F1:", metrics["F1"])
    print("Recall:", metrics["Recall"])
    print("Training time:", training_time)

    del model, probabilities
    gc.collect()

rf_tuning_df = pd.DataFrame(rf_records)

display(
    rf_tuning_df.sort_values(
        "PR_AUC_AP", ascending=False
    )
)

print("SUCCESS: Random Forest tuning completed")

# %% Cell 6
lr_best = lr_tuning_df.loc[
    lr_tuning_df["PR_AUC_AP"].idxmax()
]

rf_best = rf_tuning_df.loc[
    rf_tuning_df["PR_AUC_AP"].idxmax()
]

classical_best_df = pd.DataFrame([
    lr_best,
    rf_best
])

classical_best_df.to_csv(
    RESULTS_DIR / "best_classical_models.csv",
    index=False
)

display(classical_best_df[[
    "Model",
    "Threshold",
    "PR_AUC_AP",
    "ROC_AUC",
    "Precision",
    "Recall",
    "F1",
    "Macro_F1",
    "Weighted_F1",
    "FPR",
    "Training_Time"
]])

print("SUCCESS: Best classical models saved")

# %% Cell 7
metrics = [
    "PR_AUC_AP",
    "Precision",
    "Recall",
    "F1",
    "Macro_F1",
    "FPR"
]

ax = classical_best_df.set_index("Model")[metrics].T.plot(
    kind="bar",
    figsize=(13, 6),
    color=["royalblue", "darkorange"]
)

plt.title("Tuned Classical Models - Validation Performance")
plt.ylabel("Score")
plt.xlabel("Evaluation Metric")
plt.xticks(rotation=0)
plt.grid(axis="y", alpha=0.3)

for container in ax.containers:
    ax.bar_label(container, fmt="%.3f", fontsize=8)

plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "tuned_classical_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Comparison figure saved")

# %% Cell 8
import torch.nn as nn

from torch.utils.data import TensorDataset, DataLoader

BATCH_SIZE = 2048
MAX_EPOCHS = 30
PATIENCE = 5

train_dataset = TensorDataset(
    torch.tensor(X_train, dtype=torch.float32),
    torch.tensor(y_train, dtype=torch.float32).reshape(-1, 1)
)

val_dataset = TensorDataset(
    torch.tensor(X_val, dtype=torch.float32),
    torch.tensor(y_val, dtype=torch.float32).reshape(-1, 1)
)

val_loader = DataLoader(
    val_dataset,
    batch_size=4096,
    shuffle=False,
    num_workers=0
)

class FinalMLP(nn.Module):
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

print("SUCCESS: MLP datasets and architecture ready")

# %% Cell 9
def train_final_mlp(lr, weight_decay, seed):

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    generator = torch.Generator()
    generator.manual_seed(seed)

    train_loader = DataLoader(
        train_dataset,
        batch_size=BATCH_SIZE,
        shuffle=True,
        generator=generator,
        num_workers=0
    )

    model = FinalMLP().to(device)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=lr,
        weight_decay=weight_decay
    )

    criterion = nn.BCEWithLogitsLoss()

    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        mode="max",
        factor=0.5,
        patience=2
    )

    best_ap = -1
    best_state = None
    best_epoch = 0
    wait = 0

    start = time.perf_counter()

    for epoch in range(MAX_EPOCHS):

        model.train()

        for xb, yb in train_loader:

            xb = xb.to(device)
            yb = yb.to(device)

            optimizer.zero_grad()

            logits = model(xb)
            loss = criterion(logits, yb)

            loss.backward()

            torch.nn.utils.clip_grad_norm_(
                model.parameters(), 1.0
            )

            optimizer.step()

        model.eval()
        probabilities = []

        with torch.no_grad():
            for xb, _ in val_loader:
                p = torch.sigmoid(
                    model(xb.to(device))
                )

                probabilities.append(
                    p.cpu().numpy().ravel()
                )

        probabilities = np.concatenate(probabilities)

        ap = average_precision_score(
            y_val, probabilities
        )

        scheduler.step(ap)

        print(
            f"Seed={seed} | "
            f"Epoch={epoch+1:02d} | "
            f"AP={ap:.6f}"
        )

        if ap > best_ap:

            best_ap = ap
            best_epoch = epoch + 1

            best_state = {
                k: v.detach().cpu().clone()
                for k, v in model.state_dict().items()
            }

            best_probabilities = probabilities.copy()
            wait = 0

        else:
            wait += 1

        if wait >= PATIENCE:
            print("Early stopping")
            break

    training_time = time.perf_counter() - start

    threshold = select_threshold(
        y_val, best_probabilities
    )

    metrics = calculate_metrics(
        y_val,
        best_probabilities,
        threshold
    )

    metrics.update({
        "Model": "MLP",
        "Learning_Rate": lr,
        "Weight_Decay": weight_decay,
        "Seed": seed,
        "Best_Epoch": best_epoch,
        "Training_Time": training_time
    })

    del model, optimizer, train_loader

    gc.collect()

    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return metrics, best_state

print("SUCCESS: Training function ready")

# %% Cell 10
best_config = mlp_tuning_df.loc[
    mlp_tuning_df["PR_AUC_AP"].idxmax()
]

best_lr_value = float(best_config["Learning_Rate"])
best_wd_value = float(best_config["Weight_Decay"])

seed_records = [best_config.to_dict()]

for seed in [1024, 2026]:

    print(f"\nTraining MLP with seed {seed}")

    metrics, state = train_final_mlp(
        best_lr_value,
        best_wd_value,
        seed
    )

    seed_records.append(metrics)

    torch.save(
        state,
        MODELS_DIR / f"mlp_seed_{seed}.pt"
    )

    pd.DataFrame(seed_records).to_csv(
        RESULTS_DIR / "mlp_multi_seed.csv",
        index=False
    )

seed_df = pd.DataFrame(seed_records)

display(seed_df)

seed_summary = seed_df[[
    "PR_AUC_AP",
    "ROC_AUC",
    "Precision",
    "Recall",
    "F1",
    "Macro_F1",
    "FPR"
]].agg(["mean", "std"])

display(seed_summary)

seed_summary.to_csv(
    RESULTS_DIR / "mlp_seed_summary.csv"
)

print("SUCCESS: Multi-seed experiment completed")

# %% Cell 11
mlp_configs = [
    (0.001, 0.0001),
    (0.0005, 0.0001),
    (0.001, 0.001)
]

mlp_records = []
best_mlp_ap = -1

for lr, wd in mlp_configs:

    print("\n" + "=" * 60)
    print(f"Training MLP: lr={lr}, weight_decay={wd}")

    metrics, state = train_final_mlp(
        lr, wd, seed=42
    )

    mlp_records.append(metrics)

    pd.DataFrame(mlp_records).to_csv(
        RESULTS_DIR / "mlp_tuning.csv",
        index=False
    )

    if metrics["PR_AUC_AP"] > best_mlp_ap:

        best_mlp_ap = metrics["PR_AUC_AP"]

        torch.save(
            state,
            MODELS_DIR / "mlp_tuned.pt"
        )

    print("Best AP:", metrics["PR_AUC_AP"])
    print("F1:", metrics["F1"])

mlp_tuning_df = pd.DataFrame(mlp_records)

display(
    mlp_tuning_df.sort_values(
        "PR_AUC_AP", ascending=False
    )
)

print("SUCCESS: MLP tuning completed")

# %% Cell 12
best_config = mlp_tuning_df.loc[
    mlp_tuning_df["PR_AUC_AP"].idxmax()
]

best_lr_value = float(best_config["Learning_Rate"])
best_wd_value = float(best_config["Weight_Decay"])

seed_records = [best_config.to_dict()]

print("Best learning rate:", best_lr_value)
print("Best weight decay:", best_wd_value)

for seed in [1024, 2026]:

    print("\n" + "=" * 60)
    print(f"Training MLP with seed {seed}")

    metrics, state = train_final_mlp(
        best_lr_value,
        best_wd_value,
        seed
    )

    seed_records.append(metrics)

    torch.save(
        state,
        MODELS_DIR / f"mlp_seed_{seed}.pt"
    )

    pd.DataFrame(seed_records).to_csv(
        RESULTS_DIR / "mlp_multi_seed.csv",
        index=False
    )

seed_df = pd.DataFrame(seed_records)

display(seed_df)

seed_summary = seed_df[[
    "PR_AUC_AP",
    "ROC_AUC",
    "Precision",
    "Recall",
    "F1",
    "Macro_F1",
    "FPR"
]].agg(["mean", "std"])

display(seed_summary)

seed_summary.to_csv(
    RESULTS_DIR / "mlp_seed_summary.csv"
)

print("SUCCESS: Multi-seed experiment completed")

# %% Cell 13
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

RESULTS_DIR = Path(RESULTS_DIR)
FIGURES_DIR = Path(FIGURES_DIR)

metrics = [
    "PR_AUC_AP",
    "ROC_AUC",
    "Precision",
    "Recall",
    "F1",
    "Macro_F1",
    "FPR"
]

best_rows = []

for model_name, keyword in [
    ("Logistic Regression", "logistic"),
    ("Random Forest", "forest"),
    ("MLP", "mlp")
]:
    candidates = [
        p for p in RESULTS_DIR.glob("*.csv")
        if keyword in p.stem.lower()
        and "tuning" in p.stem.lower()
    ]

    for path in candidates:
        df = pd.read_csv(path)

        if "PR_AUC_AP" not in df.columns:
            continue

        best = df.loc[df["PR_AUC_AP"].idxmax()].copy()
        best["Model"] = model_name
        best_rows.append(best)

if not best_rows:
    raise RuntimeError("Tuning results not found")

final_validation = pd.DataFrame(best_rows)

final_validation = (
    final_validation
    .sort_values("PR_AUC_AP", ascending=False)
    .drop_duplicates("Model")
    .reset_index(drop=True)
)

columns = [
    c for c in ["Model", "Threshold"] + metrics
    if c in final_validation.columns
]

display(final_validation[columns])

final_validation.to_csv(
    RESULTS_DIR / "final_validation_comparison.csv",
    index=False
)

print("Models found:", len(final_validation))
print("Best model:", final_validation.iloc[0]["Model"])
print("SUCCESS: Final validation comparison saved")

# %% Cell 14
plot_metrics = [
    c for c in metrics
    if c in final_validation.columns
]

ax = final_validation.set_index("Model")[
    plot_metrics
].T.plot(
    kind="bar",
    figsize=(15, 7),
    color=["#2563EB", "#F59E0B", "#16A34A"],
    width=0.75
)

plt.title(
    "Final Tuned Models - Validation Performance",
    fontsize=16,
    fontweight="bold"
)

plt.xlabel("Evaluation Metrics")
plt.ylabel("Score")
plt.ylim(0, 1.15)
plt.xticks(rotation=0)
plt.grid(axis="y", alpha=0.25)
plt.legend(title="Model")

for container in ax.containers:
    ax.bar_label(
        container,
        fmt="%.3f",
        fontsize=9,
        padding=3
    )

plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "final_tuned_validation_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Final comparison figure saved")

# %% Cell 15
seed_results = pd.read_csv(
    RESULTS_DIR / "mlp_multi_seed.csv"
)

display(seed_results)

seed_metrics = [
    c for c in metrics
    if c in seed_results.columns
]

stability = pd.DataFrame({
    "Mean": seed_results[seed_metrics].mean(),
    "Std": seed_results[seed_metrics].std(),
    "Min": seed_results[seed_metrics].min(),
    "Max": seed_results[seed_metrics].max()
})

display(stability)

stability.to_csv(
    RESULTS_DIR / "final_mlp_stability.csv"
)

plt.figure(figsize=(12, 6))

plt.bar(
    stability.index,
    stability["Mean"],
    yerr=stability["Std"].fillna(0),
    capsize=6,
    color="#2563EB",
    alpha=0.85
)

plt.title(
    "MLP Stability Across Random Seeds",
    fontsize=15,
    fontweight="bold"
)

plt.ylabel("Mean Score ± Standard Deviation")
plt.xticks(rotation=15)
plt.grid(axis="y", alpha=0.25)
plt.tight_layout()

plt.savefig(
    FIGURES_DIR / "mlp_seed_stability.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Stability analysis completed")

# %% Cell 16
from pathlib import Path

root = Path.cwd()

if root.name == "notebooks":
    root = root.parent

for folder in ["models", "results", "figures"]:
    print("\n" + "=" * 65)
    print(folder.upper())
    print("=" * 65)

    directory = root / folder

    for path in sorted(directory.rglob("*")):
        if path.is_file():
            size = path.stat().st_size / 1024

            print(
                f"{path.relative_to(root)}"
                f" | {size:.2f} KB"
            )

print("\nSUCCESS: Artifact inspection completed")

# %% Cell 17
import torchimport pandas as pdfrom pathlib import Pathroot = Path.cwd()if root.name == "notebooks":    root = root.parentprint("FINAL VALIDATION RESULTS")matches = list(    (root / "results").rglob(        "final_validation_comparison.csv"    ))if matches:    print("File found:", matches[0])    display(pd.read_csv(matches[0]))else:    print("Comparison file not found")print("\nMLP CHECKPOINT")checkpoint = torch.load(    root / "models/final_experiments/mlp_tuned.pt",    map_location="cpu",    weights_only=True)print("Checkpoint type:", type(checkpoint))if isinstance(checkpoint, dict):    print("Checkpoint keys:")    print(list(checkpoint.keys()))print("\nAVAILABLE RESULT FILES")for path in sorted((root / "results").rglob("*.csv")):    print(path.relative_to(root))print("\nCURRENT DIRECTORIES")print("RESULTS_DIR:", globals().get("RESULTS_DIR"))print("FIGURES_DIR:", globals().get("FIGURES_DIR"))print("\nSUCCESS: Final inspection completed")

# %% Cell 18
RESULTS_DIR = root / "results/final_experiments"FIGURES_DIR = root / "figures/final_experiments"MODELS_DIR = root / "models/final_experiments"final_validation = pd.read_csv(    RESULTS_DIR / "final_validation_comparison.csv")print("FINAL MODEL THRESHOLDS")display(final_validation[    ["Model", "Threshold", "PR_AUC_AP", "F1"]])print("\nCHECKPOINT KEYS")print(list(checkpoint.keys()))print("\nSUCCESS: Ready for final evaluation")

# %% Cell 19
import timeX_test = np.load(    DATA_DIR / "X_test.npy",    mmap_mode="r")y_test = np.load(    DATA_DIR / "y_test.npy").ravel()thresholds = final_validation.set_index(    "Model")["Threshold"].to_dict()test_records = []# Classical modelsfor name, filename in [    ("Logistic Regression", "logistic_regression_tuned.joblib"),    ("Random Forest", "random_forest_tuned.joblib")]:    model = joblib.load(MODELS_DIR / filename)    start = time.perf_counter()    probabilities = model.predict_proba(X_test)[:, 1]    elapsed = time.perf_counter() - start    metrics = calculate_metrics(        y_test,        probabilities,        thresholds[name]    )    metrics["Model"] = name    metrics["Inference_Time"] = elapsed    test_records.append(metrics)    print("Completed:", name)# Deep Learning modelmodel = FinalMLP().to(device)model.load_state_dict(    torch.load(        MODELS_DIR / "mlp_tuned.pt",        map_location=device,        weights_only=True    ))model.eval()outputs = []start = time.perf_counter()with torch.inference_mode():    for i in range(0, len(X_test), 4096):        batch = torch.tensor(            X_test[i:i + 4096],            dtype=torch.float32,            device=device        )        probabilities = torch.sigmoid(model(batch))        outputs.append(probabilities.cpu().numpy())mlp_probabilities = np.concatenate(outputs).ravel()elapsed = time.perf_counter() - startmetrics = calculate_metrics(    y_test,    mlp_probabilities,    thresholds["MLP"])metrics["Model"] = "MLP"metrics["Inference_Time"] = elapsedtest_records.append(metrics)# Save final resultsfinal_test = pd.DataFrame(test_records)final_test.to_csv(    RESULTS_DIR / "final_tuned_test_metrics.csv",    index=False)display(final_test[[    "Model",    "PR_AUC_AP",    "ROC_AUC",    "Precision",    "Recall",    "F1",    "Macro_F1",    "FPR",    "FN",    "FP"]])print("SUCCESS: Final test evaluation completed")

# %% Cell 20
# Final Error Analysisrf = joblib.load(    MODELS_DIR / "random_forest_tuned.joblib")rf_probs = rf.predict_proba(X_test)[:, 1]rf_threshold = thresholds["Random Forest"]rf_preds = (rf_probs >= rf_threshold).astype(int)false_negatives = np.where(    (y_test == 1) & (rf_preds == 0))[0]false_positives = np.where(    (y_test == 0) & (rf_preds == 1))[0]attack_types = np.load(    DATA_DIR / "attack_types_test.npy",    allow_pickle=True).ravel()records = []for error_type, indices, count in [    ("False Negative", false_negatives, 2),    ("False Positive", false_positives, 1)]:    for idx in indices[:count]:        records.append({            "Model": "Random Forest",            "Sample_Index": int(idx),            "Error_Type": error_type,            "Actual_Label": int(y_test[idx]),            "Predicted_Label": int(rf_preds[idx]),            "Attack_Type": str(attack_types[idx]),            "Probability": float(rf_probs[idx]),            "Threshold": float(rf_threshold)        })error_df = pd.DataFrame(records)error_df.to_csv(    RESULTS_DIR / "final_error_analysis.csv",    index=False)display(error_df)print("Total false negatives:", len(false_negatives))print("Total false positives:", len(false_positives))print("SUCCESS: Error analysis completed")

# %% Cell 21

