from __future__ import annotations

import gc
import json
import platform
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "processed" / "final_clean"
if not DATA_DIR.exists():
    fallback_data = Path.home() / "DLC_Assignment_1" / "data" / "processed" / "final_clean"
    if fallback_data.exists():
        DATA_DIR = fallback_data
RESULTS_DIR = PROJECT_ROOT / "results" / "final_experiments"
MODELS_DIR = PROJECT_ROOT / "models" / "final_experiments"

BATCH_SIZE = 8192
MAX_EPOCHS = 30
PATIENCE = 5
CONFIGS = [(0.001, 0.0001), (0.0005, 0.0001), (0.001, 0.001)]
SEEDS = [42, 1024, 2026]


class FinalMLP(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(67, 256), nn.BatchNorm1d(256), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(256, 128), nn.BatchNorm1d(128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, 64), nn.BatchNorm1d(64), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(64, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.network(x)


def load_array(filename: str, dtype: np.dtype | None = None) -> np.ndarray:
    arr = np.load(DATA_DIR / filename, mmap_mode="r")
    if dtype is not None:
        arr = np.array(arr, dtype=dtype, copy=True, order="C")
    return arr


def predict(model: nn.Module, X: np.ndarray, device: torch.device) -> tuple[np.ndarray, float]:
    model.eval()
    output = []
    if device.type == "cuda":
        torch.cuda.synchronize()
    start = time.perf_counter()
    with torch.inference_mode():
        for start_idx in range(0, len(X), 4096):
            batch = torch.as_tensor(
                np.asarray(X[start_idx:start_idx + 4096], dtype=np.float32),
                dtype=torch.float32,
                device=device,
            )
            output.append(torch.sigmoid(model(batch)).cpu().numpy().ravel())
    if device.type == "cuda":
        torch.cuda.synchronize()
    elapsed = time.perf_counter() - start
    return np.concatenate(output), elapsed


def choose_threshold(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    precision, recall, thresholds = precision_recall_curve(y, p)
    f1 = 2 * precision[:-1] * recall[:-1] / (precision[:-1] + recall[:-1] + 1e-12)
    index = int(np.argmax(f1))
    return float(thresholds[index]), float(f1[index])


def metric_record(y: np.ndarray, p: np.ndarray, threshold: float) -> dict[str, float]:
    pred = (p >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "Threshold": threshold,
        "Accuracy": float(accuracy_score(y, pred)),
        "PR_AUC_AP": float(average_precision_score(y, p)),
        "ROC_AUC": float(roc_auc_score(y, p)),
        "Precision": float(precision_score(y, pred, zero_division=0)),
        "Recall": float(recall_score(y, pred, zero_division=0)),
        "F1": float(f1_score(y, pred, zero_division=0)),
        "Macro_F1": float(f1_score(y, pred, average="macro", zero_division=0)),
        "Weighted_F1": float(f1_score(y, pred, average="weighted", zero_division=0)),
        "FPR": float(fp / (fp + tn)) if fp + tn else 0.0,
        "TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp),
    }


def train_one(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    pos_weight: float,
    learning_rate: float,
    weight_decay: float,
    seed: int,
    device: torch.device,
) -> tuple[dict[str, float], dict[str, torch.Tensor]]:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    X_train_t = torch.from_numpy(X_train).to(device)
    y_train_t = torch.from_numpy(y_train.astype(np.float32).reshape(-1, 1)).to(device)
    X_val_t = torch.from_numpy(X_val).to(device)

    model = FinalMLP().to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=learning_rate, weight_decay=weight_decay
    )
    criterion = nn.BCEWithLogitsLoss(
        pos_weight=torch.tensor([pos_weight], dtype=torch.float32, device=device)
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=2
    )

    best_ap = -1.0
    best_state: dict[str, torch.Tensor] | None = None
    best_probabilities: np.ndarray | None = None
    best_epoch = 0
    wait = 0
    epoch_records = []
    if device.type == "cuda":
        torch.cuda.synchronize()
    train_start = time.perf_counter()

    for epoch in range(MAX_EPOCHS):
        model.train()
        permutation = torch.randperm(len(y_train_t), device=device)
        for start_idx in range(0, len(y_train_t), BATCH_SIZE):
            batch_idx = permutation[start_idx:start_idx + BATCH_SIZE]
            xb = X_train_t.index_select(0, batch_idx)
            yb = y_train_t.index_select(0, batch_idx)
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(xb), yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

        model.eval()
        val_probabilities = []
        with torch.inference_mode():
            for start_idx in range(0, len(X_val_t), 65536):
                probabilities = torch.sigmoid(
                    model(X_val_t[start_idx:start_idx + 65536])
                )
                val_probabilities.append(probabilities.cpu().numpy().ravel())
        val_probabilities = np.concatenate(val_probabilities)
        ap = float(average_precision_score(y_val, val_probabilities))
        scheduler.step(ap)
        epoch_records.append({"Seed": seed, "Epoch": epoch + 1, "Validation_AP": ap})
        print(f"seed={seed} epoch={epoch + 1} val_AP={ap:.6f}", flush=True)

        if ap > best_ap:
            best_ap = ap
            best_epoch = epoch + 1
            best_state = {
                key: value.detach().cpu().clone()
                for key, value in model.state_dict().items()
            }
            best_probabilities = val_probabilities.copy()
            wait = 0
        else:
            wait += 1
        if wait >= PATIENCE:
            break

    if device.type == "cuda":
        torch.cuda.synchronize()
    training_time = time.perf_counter() - train_start
    assert best_state is not None and best_probabilities is not None
    threshold, threshold_f1 = choose_threshold(y_val, best_probabilities)
    record = metric_record(y_val, best_probabilities, threshold)
    record.update({
        "Model": "Weighted MLP",
        "Seed": seed,
        "Learning_Rate": learning_rate,
        "Weight_Decay": weight_decay,
        "Pos_Weight": pos_weight,
        "Best_Epoch": best_epoch,
        "Training_Time_s": training_time,
        "Validation_Threshold_F1": threshold_f1,
    })
    pd.DataFrame(epoch_records).to_csv(
        RESULTS_DIR / f"weighted_mlp_epochs_seed_{seed}.csv", index=False
    )
    del model, optimizer, X_train_t, y_train_t, X_val_t
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return record, best_state


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Host:", platform.platform(), flush=True)
    print("CPU:", platform.processor(), flush=True)
    print("Device:", device, flush=True)
    if device.type == "cuda":
        print("GPU:", torch.cuda.get_device_name(0), flush=True)
    print("PyTorch:", torch.__version__, flush=True)

    X_train = load_array("X_train.npy", np.float32)
    y_train = load_array("y_train.npy").ravel().astype(np.int64)
    X_val = load_array("X_validation.npy", np.float32)
    y_val = load_array("y_validation.npy").ravel().astype(np.int64)
    X_test = load_array("X_test.npy", np.float32)
    y_test = load_array("y_test.npy").ravel().astype(np.int64)
    positive = int(y_train.sum())
    negative = int(len(y_train) - positive)
    pos_weight = negative / positive
    print(
        f"train={X_train.shape}, val={X_val.shape}, test={X_test.shape}; "
        f"train positives={positive}, negatives={negative}, pos_weight={pos_weight:.6f}",
        flush=True,
    )

    tune_records = []
    tune_states: dict[tuple[float, float], dict[str, torch.Tensor]] = {}
    for learning_rate, weight_decay in CONFIGS:
        print(
            f"\nTuning weighted MLP: lr={learning_rate}, wd={weight_decay}",
            flush=True,
        )
        record, state = train_one(
            X_train, y_train, X_val, y_val, pos_weight,
            learning_rate, weight_decay, 42, device,
        )
        tune_records.append(record)
        tune_states[(learning_rate, weight_decay)] = state
        pd.DataFrame(tune_records).to_csv(
            RESULTS_DIR / "weighted_mlp_tuning.csv", index=False
        )

    tune_df = pd.DataFrame(tune_records).sort_values("PR_AUC_AP", ascending=False)
    tune_df.to_csv(RESULTS_DIR / "weighted_mlp_tuning.csv", index=False)
    selected = tune_df.iloc[0]
    best_lr = float(selected["Learning_Rate"])
    best_wd = float(selected["Weight_Decay"])
    seed_records = []
    seed_states = {}

    for seed in SEEDS:
        if seed == 42:
            candidates = [r for r in tune_records
                          if r["Learning_Rate"] == best_lr
                          and r["Weight_Decay"] == best_wd]
            record = candidates[0]
            state = tune_states[(best_lr, best_wd)]
        else:
            print(f"\nTraining weighted MLP seed={seed}", flush=True)
            record, state = train_one(
                X_train, y_train, X_val, y_val, pos_weight,
                best_lr, best_wd, seed, device,
            )
        seed_records.append(record)
        seed_states[seed] = state
        torch.save(
            state, MODELS_DIR / f"mlp_weighted_seed_{seed}.pt"
        )
        pd.DataFrame(seed_records).to_csv(
            RESULTS_DIR / "weighted_mlp_multi_seed.csv", index=False
        )

    seed_df = pd.DataFrame(seed_records)
    metric_columns = [
        "PR_AUC_AP", "ROC_AUC", "Precision", "Recall", "F1",
        "Macro_F1", "Weighted_F1", "FPR", "Training_Time_s",
    ]
    summary = seed_df[metric_columns].agg(["mean", "std"]).T
    summary.to_csv(RESULTS_DIR / "weighted_mlp_seed_summary.csv")

    test_rows = []
    test_probabilities = {}
    for seed in SEEDS:
        model = FinalMLP().to(device)
        model.load_state_dict(seed_states[seed])
        probabilities, inference_time = predict(model, X_test, device)
        threshold = float(seed_records[SEEDS.index(seed)]["Threshold"])
        metrics = metric_record(y_test, probabilities, threshold)
        metrics.update({
            "Model": "Weighted MLP",
            "Seed": seed,
            "Inference_Time_s": inference_time,
            "Inference_ms_per_1000_flows": inference_time / len(y_test) * 1000 * 1000,
        })
        test_rows.append(metrics)
        test_probabilities[seed] = probabilities
        torch.save(seed_states[seed], MODELS_DIR / f"mlp_weighted_seed_{seed}.pt")
        del model
        gc.collect()

    # Benchmark MLP inference on the same CPU used by the scikit-learn baselines.
    cpu_model = FinalMLP().cpu()
    cpu_model.load_state_dict(seed_states[42])
    _, _ = predict(cpu_model, X_test, torch.device("cpu"))  # warm-up
    cpu_inference_times = [
        predict(cpu_model, X_test, torch.device("cpu"))[1]
        for _ in range(3)
    ]
    cpu_inference_mean = float(np.mean(cpu_inference_times))
    pd.DataFrame({"Run": range(1, 4), "Inference_Time_s": cpu_inference_times}).to_csv(
        RESULTS_DIR / "weighted_mlp_cpu_inference_profile.csv", index=False
    )
    del cpu_model

    test_df = pd.DataFrame(test_rows)
    test_df.to_csv(RESULTS_DIR / "weighted_mlp_test_by_seed.csv", index=False)
    test_summary = test_df[[
        "PR_AUC_AP", "ROC_AUC", "Precision", "Recall", "F1",
        "Macro_F1", "Weighted_F1", "FPR", "Inference_Time_s",
        "Inference_ms_per_1000_flows",
    ]].agg(["mean", "std"]).T
    test_summary.to_csv(RESULTS_DIR / "weighted_mlp_test_summary.csv")

    # Compare the mean across weighted MLP seeds with the previously selected
    # validation-threshold baselines; the old unweighted MLP remains historical.
    baseline_csv = RESULTS_DIR / "historical_unweighted_tuned_test_metrics.csv"
    baseline_df = pd.read_csv(baseline_csv)
    training_times = pd.read_csv(RESULTS_DIR / "best_classical_models.csv").set_index("Model")["Training_Time"]
    comparison_rows = []
    for _, row in baseline_df[baseline_df["Model"] != "MLP"].iterrows():
        comparison_rows.append({
            "Model": row["Model"],
            "Threshold": row["Threshold"],
            "PR_AUC_AP": row["PR_AUC_AP"],
            "ROC_AUC": row["ROC_AUC"],
            "Precision": row["Precision"],
            "Recall": row["Recall"],
            "F1": row["F1"],
            "Macro_F1": row["Macro_F1"],
            "Weighted_F1": row["Weighted_F1"],
            "FPR": row["FPR"],
            "Training_Time_s": float(training_times.loc[row["Model"]]),
            "Inference_Time_s": row["Inference_Time"],
            "Inference_ms_per_1000_flows": row["Inference_Time"] / len(y_test) * 1000 * 1000,
            "Inference_ms_per_1000_flows_CPU": row["Inference_Time"] / len(y_test) * 1000 * 1000,
            "Trainable_Parameters": np.nan,
        })
    weighted_mean = test_df.mean(numeric_only=True)
    val_mean = seed_df.mean(numeric_only=True)
    comparison_rows.append({
        "Model": "Weighted MLP (mean of 3 seeds)",
        "Threshold": np.nan,
        "PR_AUC_AP": weighted_mean["PR_AUC_AP"],
        "ROC_AUC": weighted_mean["ROC_AUC"],
        "Precision": weighted_mean["Precision"],
        "Recall": weighted_mean["Recall"],
        "F1": weighted_mean["F1"],
        "Macro_F1": weighted_mean["Macro_F1"],
        "Weighted_F1": weighted_mean["Weighted_F1"],
        "FPR": weighted_mean["FPR"],
        "Training_Time_s": val_mean["Training_Time_s"],
        "Inference_Time_s": weighted_mean["Inference_Time_s"],
        "Inference_ms_per_1000_flows": weighted_mean["Inference_ms_per_1000_flows"],
        "Inference_ms_per_1000_flows_CPU": cpu_inference_mean / len(y_test) * 1000 * 1000,
        "Trainable_Parameters": sum(p.numel() for p in FinalMLP().parameters() if p.requires_grad),
    })
    final_comparison = pd.DataFrame(comparison_rows)
    mlp_row = final_comparison.index[-1]
    for metric in [
        "PR_AUC_AP", "ROC_AUC", "Precision", "Recall", "F1",
        "Macro_F1", "Weighted_F1", "FPR", "Training_Time_s",
        "Inference_Time_s", "Inference_ms_per_1000_flows",
    ]:
        final_comparison.loc[mlp_row, f"{metric}_SD"] = float(
            test_df[metric].std(ddof=1) if metric in test_df.columns
            else seed_df[metric].std(ddof=1)
        )
    final_comparison.to_csv(RESULTS_DIR / "final_weighted_model_comparison.csv", index=False)
    final_comparison.to_csv(RESULTS_DIR / "final_test_metrics.csv", index=False)

    np.savez_compressed(
        RESULTS_DIR / "weighted_mlp_test_probabilities.npz",
        **{f"seed_{seed}": probs for seed, probs in test_probabilities.items()},
    )
    with open(RESULTS_DIR / "weighted_mlp_run_metadata.json", "w", encoding="utf-8") as f:
        json.dump({
            "device": str(device),
            "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
            "pytorch": torch.__version__,
            "train_rows": int(len(y_train)),
            "train_positive_count": positive,
            "train_negative_count": negative,
            "pos_weight": pos_weight,
            "selected_learning_rate": best_lr,
            "selected_weight_decay": best_wd,
            "seeds": SEEDS,
            "threshold_selection": "maximum positive-class F1 on validation; fixed on test",
            "batch_size": BATCH_SIZE,
            "host_platform": platform.platform(),
            "cpu": platform.processor(),
            "mlp_cpu_inference_seconds_mean_3_runs": cpu_inference_mean,
        }, f, indent=2)
    print("\nWeighted MLP experiment finished.", flush=True)
    print("Selected config:", best_lr, best_wd, "pos_weight:", pos_weight, flush=True)
    print(test_df.to_string(index=False), flush=True)
    print("\nTest mean ± SD:", flush=True)
    print(test_summary.to_string(), flush=True)


if __name__ == "__main__":
    main()
