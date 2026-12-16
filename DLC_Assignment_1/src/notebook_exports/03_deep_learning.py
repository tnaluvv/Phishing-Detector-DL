# Exported from 03_deep_learning.ipynb.
# The Jupyter notebook is the authoritative interactive version.

# %% Cell 1
import os
import gc
import time
import random
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import joblib

from pathlib import Path

import torch
import torch.nn as nn

from torch.utils.data import TensorDataset, DataLoader

# Reproducibility
SEED = 42

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

# Project directory
PROJECT_ROOT = Path.home() / "DLC_Assignment_1"

# Device selection
DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

print("=" * 60)
print("PART C - DEEP LEARNING")
print("=" * 60)

print("PyTorch version:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
print("Selected device:", DEVICE)

if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))

    gpu_memory = (
        torch.cuda.get_device_properties(0).total_memory
        / 1024**3
    )

    print(f"GPU memory: {gpu_memory:.2f} GB")
    print("CUDA version:", torch.version.cuda)

print("Project root:", PROJECT_ROOT)
print("Random seed:", SEED)

print("=" * 60)
print("SUCCESS: Deep Learning environment ready")

# %% Cell 2
BATCH_SIZE = 2048
MAX_EPOCHS = 30
LEARNING_RATE = 0.001
PATIENCE = 5
DROPOUT = 0.3

print("=" * 60)
print("PREPARED DATASET FILES")
print("=" * 60)

extensions = {
    ".npy", ".npz", ".parquet",
    ".joblib", ".pt", ".pkl"
}

for folder in ["data", "models", "results"]:

    directory = PROJECT_ROOT / folder

    print(f"\nDirectory: {folder}")

    for file in sorted(directory.rglob("*")):

        if file.is_file() and file.suffix.lower() in extensions:

            size_mb = file.stat().st_size / 1024**2

            print(
                f"{file.relative_to(PROJECT_ROOT)}"
                f" | {size_mb:.2f} MB"
            )

print("\nTraining configuration:")
print("Batch size:", BATCH_SIZE)
print("Maximum epochs:", MAX_EPOCHS)
print("Learning rate:", LEARNING_RATE)
print("Early stopping patience:", PATIENCE)
print("Dropout:", DROPOUT)

print("\nSUCCESS: Configuration ready")

# %% Cell 3
import numpy as np
import torch

from torch.utils.data import TensorDataset, DataLoader

DATA_DIR = PROJECT_ROOT / "data" / "processed" / "final_clean"

datasets = {}
loaders = {}

expected_samples = {
    "train": 1925866,
    "validation": 401437,
    "test": 387782
}

for split in ["train", "validation", "test"]:

    X = np.load(DATA_DIR / f"X_{split}.npy")
    y = np.load(DATA_DIR / f"y_{split}.npy")

    assert X.shape == (expected_samples[split], 67)
    assert len(X) == len(y)
    assert np.isfinite(X).all()
    assert np.isin(y, [0, 1]).all()

    X_tensor = torch.from_numpy(
        X.astype(np.float32, copy=False)
    )

    y_tensor = torch.from_numpy(
        y.astype(np.float32, copy=False)
    ).reshape(-1, 1)

    datasets[split] = TensorDataset(
        X_tensor,
        y_tensor
    )

    loaders[split] = DataLoader(
        datasets[split],
        batch_size=BATCH_SIZE,
        shuffle=(split == "train"),
        num_workers=0,
        pin_memory=torch.cuda.is_available(),
        drop_last=False
    )

    print(f"\n{split.upper()}")
    print("Features:", X_tensor.shape)
    print("Labels:", y_tensor.shape)
    print("Benign:", int((y_tensor == 0).sum()))
    print("Attack:", int((y_tensor == 1).sum()))
    print("Batches:", len(loaders[split]))

train_loader = loaders["train"]
val_loader = loaders["validation"]
test_loader = loaders["test"]

X_batch, y_batch = next(iter(train_loader))

print("\nBATCH VERIFICATION")
print("X batch:", X_batch.shape)
print("y batch:", y_batch.shape)
print("Data type:", X_batch.dtype)

print("\nSUCCESS: PyTorch DataLoaders ready")

# %% Cell 4
import torch
import torch.nn as nn

class IntrusionMLP(nn.Module):

    def __init__(self, input_dim=67, dropout=0.3):
        super().__init__()

        self.network = nn.Sequential(

            nn.Linear(input_dim, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(),
            nn.Dropout(dropout),

            nn.Linear(256, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(dropout),

            nn.Linear(128, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(dropout),

            nn.Linear(64, 1)
        )

    def forward(self, x):
        return self.network(x)


device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

model = IntrusionMLP(
    input_dim=67,
    dropout=DROPOUT
).to(device)

# Class imbalance handling
train_labels = datasets["train"].tensors[1]

num_negative = (train_labels == 0).sum().item()
num_positive = (train_labels == 1).sum().item()

pos_weight = torch.tensor(
    [num_negative / num_positive],
    dtype=torch.float32,
    device=device
)

criterion = nn.BCEWithLogitsLoss(
    pos_weight=pos_weight
)

# Model verification
model.eval()

with torch.no_grad():
    sample_output = model(X_batch.to(device))

model.train()

total_params = sum(
    p.numel() for p in model.parameters()
)

trainable_params = sum(
    p.numel()
    for p in model.parameters()
    if p.requires_grad
)

print("=" * 60)
print("MLP MODEL ARCHITECTURE")
print("=" * 60)

print(model)

print("\nDevice:", device)
print("Total parameters:", total_params)
print("Trainable parameters:", trainable_params)
print("Positive class weight:", pos_weight.item())
print("Input shape:", X_batch.shape)
print("Output shape:", sample_output.shape)
print("Loss function: BCEWithLogitsLoss")

print("\nSUCCESS: MLP architecture initialized")

# %% Cell 5
import time
import copy
import numpy as np
import pandas as pd

from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

# Training configuration
LEARNING_RATE = 0.001
WEIGHT_DECAY = 0.0001
MAX_EPOCHS = 30
PATIENCE = 5

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=LEARNING_RATE,
    weight_decay=WEIGHT_DECAY
)

scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
    optimizer,
    mode="max",
    factor=0.5,
    patience=2
)


# Training function
def train_one_epoch(model, loader):

    model.train()

    total_loss = 0.0
    total_samples = 0

    for X, y in loader:

        X = X.to(device)
        y = y.to(device).float().view(-1, 1)

        optimizer.zero_grad(set_to_none=True)

        logits = model(X)
        loss = criterion(logits, y)

        loss.backward()

        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            max_norm=1.0
        )

        optimizer.step()

        total_loss += loss.item() * X.size(0)
        total_samples += X.size(0)

    return total_loss / total_samples


# Validation function
@torch.no_grad()
def evaluate_model(model, loader):

    model.eval()

    total_loss = 0.0
    total_samples = 0

    all_labels = []
    all_probabilities = []

    for X, y in loader:

        X = X.to(device)
        y = y.to(device).float().view(-1, 1)

        logits = model(X)
        loss = criterion(logits, y)

        probabilities = torch.sigmoid(logits)

        total_loss += loss.item() * X.size(0)
        total_samples += X.size(0)

        all_labels.append(
            y.cpu().numpy().ravel()
        )

        all_probabilities.append(
            probabilities.cpu().numpy().ravel()
        )

    labels = np.concatenate(all_labels)
    probabilities = np.concatenate(all_probabilities)

    predictions = (probabilities >= 0.5).astype(int)

    return {
        "Loss": total_loss / total_samples,
        "Accuracy": accuracy_score(labels, predictions),
        "Precision": precision_score(
            labels, predictions, zero_division=0
        ),
        "Recall": recall_score(
            labels, predictions, zero_division=0
        ),
        "F1": f1_score(
            labels, predictions, zero_division=0
        ),
        "ROC_AUC": roc_auc_score(
            labels, probabilities
        ),
        "PR_AUC_AP": average_precision_score(
            labels, probabilities
        )
    }


print("=" * 60)
print("TRAINING CONFIGURATION")
print("=" * 60)

print("Optimizer: AdamW")
print("Learning rate:", LEARNING_RATE)
print("Weight decay:", WEIGHT_DECAY)
print("Maximum epochs:", MAX_EPOCHS)
print("Early stopping patience:", PATIENCE)
print("Scheduler: ReduceLROnPlateau")
print("Gradient clipping: 1.0")
print("Selection metric: Average Precision")
print("Device:", device)

print("\nSUCCESS: Training functions ready")

# %% Cell 6
from pathlib import Path

MODEL_PATH = PROJECT_ROOT / "models" / "mlp_best.pt"
HISTORY_PATH = PROJECT_ROOT / "results" / "mlp_training_history.csv"

MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)

# Resolve DataLoaders
if "loaders" in globals():
    train_dl = loaders["train"]
    val_dl = loaders["validation"]
elif "dataloaders" in globals():
    train_dl = dataloaders["train"]
    val_dl = dataloaders["validation"]
else:
    train_dl = train_loader
    val_dl = val_loader

history = []

best_ap = -float("inf")
best_epoch = 0
epochs_without_improvement = 0

training_start = time.perf_counter()

print("=" * 85)
print("MLP TRAINING STARTED")
print("=" * 85)

for epoch in range(1, MAX_EPOCHS + 1):

    epoch_start = time.perf_counter()

    train_loss = train_one_epoch(
        model, train_dl
    )

    val_metrics = evaluate_model(
        model, val_dl
    )

    val_ap = val_metrics["PR_AUC_AP"]

    scheduler.step(val_ap)

    current_lr = optimizer.param_groups[0]["lr"]
    epoch_time = time.perf_counter() - epoch_start

    record = {
        "Epoch": epoch,
        "Train_Loss": train_loss,
        "Val_Loss": val_metrics["Loss"],
        "Val_Accuracy": val_metrics["Accuracy"],
        "Val_Precision": val_metrics["Precision"],
        "Val_Recall": val_metrics["Recall"],
        "Val_F1": val_metrics["F1"],
        "Val_ROC_AUC": val_metrics["ROC_AUC"],
        "Val_PR_AUC_AP": val_ap,
        "Learning_Rate": current_lr,
        "Epoch_Time": epoch_time
    }

    history.append(record)

    improved = val_ap > best_ap

    if improved:

        best_ap = val_ap
        best_epoch = epoch
        epochs_without_improvement = 0

        torch.save(
            model.state_dict(),
            MODEL_PATH
        )

        status = "BEST MODEL SAVED"

    else:

        epochs_without_improvement += 1
        status = (
            f"No improvement "
            f"{epochs_without_improvement}/{PATIENCE}"
        )

    print(
        f"Epoch {epoch:02d}/{MAX_EPOCHS} | "
        f"Train Loss: {train_loss:.4f} | "
        f"Val Loss: {val_metrics['Loss']:.4f} | "
        f"AP: {val_ap:.4f} | "
        f"F1: {val_metrics['F1']:.4f} | "
        f"Time: {epoch_time:.1f}s | "
        f"{status}",
        flush=True
    )

    pd.DataFrame(history).to_csv(
        HISTORY_PATH,
        index=False
    )

    if epochs_without_improvement >= PATIENCE:

        print("\nEarly stopping activated")
        break

training_time = time.perf_counter() - training_start

# Restore best model
model.load_state_dict(
    torch.load(
        MODEL_PATH,
        map_location=device,
        weights_only=True
    )
)

model.eval()

history_df = pd.DataFrame(history)

print("\n" + "=" * 85)
print("MLP TRAINING SUMMARY")
print("=" * 85)

print("Completed epochs:", len(history))
print("Best epoch:", best_epoch)
print("Best validation AP:", round(best_ap, 6))
print("Training time:", round(training_time, 2), "seconds")
print("Best model:", MODEL_PATH)
print("Training history:", HISTORY_PATH)

display(history_df)

print("\nSUCCESS: MLP training completed")

# %% Cell 7
import matplotlib.pyplot as plt
import pandas as pd

history_df = pd.read_csv(HISTORY_PATH)

fig, axes = plt.subplots(2, 2, figsize=(16, 11))

axes[0, 0].plot(
    history_df["Epoch"],
    history_df["Train_Loss"],
    label="Training Loss",
    marker="o"
)

axes[0, 0].plot(
    history_df["Epoch"],
    history_df["Val_Loss"],
    label="Validation Loss",
    marker="o"
)

axes[0, 0].set_title("Training and Validation Loss")
axes[0, 0].legend()

axes[0, 1].plot(
    history_df["Epoch"],
    history_df["Val_PR_AUC_AP"],
    marker="o",
    color="green"
)

axes[0, 1].set_title("Validation Average Precision")

axes[1, 0].plot(
    history_df["Epoch"],
    history_df["Val_ROC_AUC"],
    label="ROC-AUC"
)

axes[1, 0].plot(
    history_df["Epoch"],
    history_df["Val_F1"],
    label="F1-score"
)

axes[1, 0].set_title("Validation Performance")
axes[1, 0].legend()

axes[1, 1].plot(
    history_df["Epoch"],
    history_df["Learning_Rate"],
    marker="o"
)

axes[1, 1].set_title("Learning Rate Schedule")

for ax in axes.flat:
    ax.set_xlabel("Epoch")
    ax.grid(alpha=0.3)
    ax.axvline(
        best_epoch,
        color="red",
        linestyle="--",
        alpha=0.6
    )

plt.suptitle(
    "MLP Training History",
    fontsize=18,
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" / "mlp_training_history.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Training curves saved")

# %% Cell 8
import numpy as np

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    classification_report
)

model.eval()

all_labels = []
all_probabilities = []

with torch.inference_mode():

    for features, labels in val_dl:

        features = features.to(device)

        logits = model(features)

        probabilities = torch.sigmoid(logits)

        all_probabilities.append(
            probabilities.cpu().numpy().reshape(-1)
        )

        all_labels.append(
            labels.cpu().numpy().reshape(-1)
        )

mlp_val_y = np.concatenate(all_labels).astype(int)

mlp_val_probs = np.concatenate(all_probabilities)

mlp_val_pred = (
    mlp_val_probs >= 0.5
).astype(int)

mlp_metrics = {
    "Model": "MLP",
    "Split": "Validation",
    "Accuracy": accuracy_score(
        mlp_val_y, mlp_val_pred
    ),
    "Precision": precision_score(
        mlp_val_y, mlp_val_pred, zero_division=0
    ),
    "Recall": recall_score(
        mlp_val_y, mlp_val_pred, zero_division=0
    ),
    "F1": f1_score(
        mlp_val_y, mlp_val_pred, zero_division=0
    ),
    "ROC_AUC": roc_auc_score(
        mlp_val_y, mlp_val_probs
    ),
    "PR_AUC_AP": average_precision_score(
        mlp_val_y, mlp_val_probs
    ),
    "Training_Time": training_time
}

mlp_results_df = pd.DataFrame([mlp_metrics])

display(mlp_results_df)

print("\nClassification Report:")

print(
    classification_report(
        mlp_val_y,
        mlp_val_pred,
        labels=[0, 1],
        target_names=["BENIGN", "ATTACK"],
        digits=4,
        zero_division=0
    )
)

mlp_results_df.to_csv(
    PROJECT_ROOT / "results" / "mlp_validation_metrics.csv",
    index=False
)

print("SUCCESS: MLP validation completed")

# %% Cell 9
from sklearn.metrics import (
    confusion_matrix,
    ConfusionMatrixDisplay
)

cm = confusion_matrix(
    mlp_val_y,
    mlp_val_pred,
    labels=[0, 1]
)

tn, fp, fn, tp = cm.ravel()

print("MLP CONFUSION MATRIX")
print("=" * 50)

print(f"True Negatives:  {tn:,}")
print(f"False Positives: {fp:,}")
print(f"False Negatives: {fn:,}")
print(f"True Positives:  {tp:,}")

fig, ax = plt.subplots(figsize=(8, 7))

disp = ConfusionMatrixDisplay(
    confusion_matrix=cm,
    display_labels=["BENIGN", "ATTACK"]
)

disp.plot(
    ax=ax,
    cmap="Blues",
    values_format="d",
    colorbar=False
)

ax.set_title(
    "MLP - Validation Confusion Matrix",
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" / "mlp_confusion_matrix.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: Confusion matrix saved")

# %% Cell 10
from sklearn.metrics import (
    roc_curve,
    precision_recall_curve
)

fpr, tpr, _ = roc_curve(
    mlp_val_y,
    mlp_val_probs
)

precision, recall, thresholds = precision_recall_curve(
    mlp_val_y,
    mlp_val_probs
)

roc_auc = mlp_metrics["ROC_AUC"]
ap = mlp_metrics["PR_AUC_AP"]

baseline = mlp_val_y.mean()

fig, axes = plt.subplots(1, 2, figsize=(15, 6))

axes[0].plot(
    fpr,
    tpr,
    label=f"MLP (AUC = {roc_auc:.4f})"
)

axes[0].plot(
    [0, 1],
    [0, 1],
    "--",
    color="gray",
    label="Random classifier"
)

axes[0].set_title("ROC Curve")
axes[0].set_xlabel("False Positive Rate")
axes[0].set_ylabel("True Positive Rate")
axes[0].legend()
axes[0].grid(alpha=0.3)

axes[1].plot(
    recall,
    precision,
    label=f"MLP (AP = {ap:.4f})"
)

axes[1].axhline(
    baseline,
    linestyle="--",
    color="gray",
    label=f"Baseline = {baseline:.4f}"
)

axes[1].set_title("Precision-Recall Curve")
axes[1].set_xlabel("Recall")
axes[1].set_ylabel("Precision")
axes[1].legend()
axes[1].grid(alpha=0.3)

plt.suptitle(
    "MLP Validation Curves",
    fontsize=16,
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" / "mlp_roc_pr_curves.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("SUCCESS: ROC and PR curves saved")

# %% Cell 11
precision, recall, thresholds = precision_recall_curve(
    mlp_val_y,
    mlp_val_probs
)

f1_values = np.divide(
    2 * precision[:-1] * recall[:-1],
    precision[:-1] + recall[:-1],
    out=np.zeros_like(precision[:-1]),
    where=(precision[:-1] + recall[:-1]) != 0
)

best_idx = np.argmax(f1_values)

best_threshold = float(thresholds[best_idx])

optimized_pred = (
    mlp_val_probs >= best_threshold
).astype(int)

threshold_results = []

for threshold in [0.5, best_threshold]:

    predictions = (
        mlp_val_probs >= threshold
    ).astype(int)

    threshold_results.append({
        "Threshold": threshold,
        "Accuracy": accuracy_score(
            mlp_val_y, predictions
        ),
        "Precision": precision_score(
            mlp_val_y, predictions, zero_division=0
        ),
        "Recall": recall_score(
            mlp_val_y, predictions, zero_division=0
        ),
        "F1": f1_score(
            mlp_val_y, predictions, zero_division=0
        )
    })

threshold_df = pd.DataFrame(threshold_results)

display(threshold_df)

threshold_df.to_csv(
    PROJECT_ROOT / "results" / "mlp_threshold_comparison.csv",
    index=False
)

plt.figure(figsize=(11, 6))

plt.plot(
    thresholds,
    f1_values,
    label="Validation F1-score"
)

plt.axvline(
    best_threshold,
    color="red",
    linestyle="--",
    label=f"Optimal threshold = {best_threshold:.4f}"
)

plt.axvline(
    0.5,
    color="gray",
    linestyle="--",
    label="Default threshold"
)

plt.xlabel("Classification Threshold")
plt.ylabel("F1-score")
plt.title("MLP Threshold Optimization")
plt.legend()
plt.grid(alpha=0.3)

plt.savefig(
    PROJECT_ROOT / "figures" / "mlp_threshold_optimization.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("Optimal threshold:", best_threshold)
print("Best validation F1:", f1_values[best_idx])

print("SUCCESS: Threshold optimization completed")

# %% Cell 12
import json

RESULTS_DIR = PROJECT_ROOT / "results"

RESULTS_DIR.mkdir(
    parents=True,
    exist_ok=True
)

np.save(
    RESULTS_DIR / "mlp_validation_probabilities.npy",
    mlp_val_probs
)

np.save(
    RESULTS_DIR / "mlp_validation_predictions.npy",
    mlp_val_pred
)

np.save(
    RESULTS_DIR / "mlp_validation_optimized_predictions.npy",
    optimized_pred
)

mlp_summary = {
    "model": "MLP",
    "framework": "PyTorch",
    "input_features": 67,
    "hidden_layers": [256, 128, 64],
    "dropout": 0.3,
    "optimizer": "AdamW",
    "loss_function": "BCEWithLogitsLoss",
    "device": str(device),
    "completed_epochs": int(len(history_df)),
    "best_epoch": int(best_epoch),
    "training_time_seconds": float(training_time),
    "validation_samples": int(len(mlp_val_y)),
    "default_threshold": 0.5,
    "optimized_threshold": float(best_threshold),
    "validation_roc_auc": float(
        mlp_metrics["ROC_AUC"]
    ),
    "validation_average_precision": float(
        mlp_metrics["PR_AUC_AP"]
    ),
    "default_f1": float(
        mlp_metrics["F1"]
    ),
    "optimized_f1": float(
        f1_score(
            mlp_val_y,
            optimized_pred,
            zero_division=0
        )
    )
}

with open(
    RESULTS_DIR / "mlp_summary.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        mlp_summary,
        f,
        indent=4
    )

print("=" * 65)
print("PART C - DEEP LEARNING SUMMARY")
print("=" * 65)

for key, value in mlp_summary.items():
    print(f"{key}: {value}")

print("=" * 65)
print("SUCCESS: MLP results saved")
print("Test set reserved for final evaluation")

# %% Cell 13

