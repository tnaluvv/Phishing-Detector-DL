from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import precision_recall_curve, roc_curve, auc, average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "final_clean"
if not DATA.exists():
    fallback = Path.home() / "DLC_Assignment_1" / "data" / "processed" / "final_clean"
    if fallback.exists():
        DATA = fallback
RESULTS = ROOT / "results" / "final_experiments"
FIGURES = ROOT / "figures"


def main():
    sns.set_theme(style="whitegrid", context="talk")
    comparison = pd.read_csv(RESULTS / "final_weighted_model_comparison.csv")
    comparison["Model"] = comparison["Model"].replace({
        "Weighted MLP (mean of 3 seeds)": "Weighted MLP (3-seed mean)"
    })

    fig, axes = plt.subplots(1, 3, figsize=(17, 5))
    metrics = [("PR_AUC_AP", "Average precision"), ("Recall", "Recall"), ("FPR", "False-positive rate")]
    for ax, (column, title) in zip(axes, metrics):
        values = comparison[column].astype(float).to_numpy()
        bars = ax.bar(comparison["Model"], values, color=["#3b82f6", "#f59e0b", "#10b981"])
        ax.set_title(title)
        ax.set_ylabel(title)
        ax.tick_params(axis="x", rotation=18, labelsize=10)
        ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=9)
        ax.set_ylim(0, max(values) * 1.18 + 1e-9)
    fig.suptitle("Final test comparison: validation-selected operating points", y=1.06)
    fig.tight_layout()
    fig.savefig(FIGURES / "final_model_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    y = np.load(DATA / "y_test.npy", mmap_mode="r").ravel().astype(np.int8)
    X = np.load(DATA / "X_test.npy", mmap_mode="r")
    models = [
        ("Logistic Regression", joblib.load(ROOT / "models" / "final_experiments" / "logistic_regression_tuned.joblib").predict_proba(X)[:, 1]),
        ("Random Forest", joblib.load(ROOT / "models" / "final_experiments" / "random_forest_tuned.joblib").predict_proba(X)[:, 1]),
        ("Weighted MLP (seed 42)", np.load(RESULTS / "weighted_mlp_test_probabilities.npz")["seed_42"]),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    for name, probability in models:
        fpr, tpr, _ = roc_curve(y, probability)
        precision, recall, _ = precision_recall_curve(y, probability)
        axes[0].plot(fpr, tpr, label=f"{name} (AUC={roc_auc_score(y, probability):.3f})")
        axes[1].plot(recall, precision, label=f"{name} (AP={average_precision_score(y, probability):.3f})")
    prevalence = y.mean()
    axes[0].plot([0, 1], [0, 1], "--", color="gray", linewidth=1)
    axes[1].axhline(prevalence, linestyle="--", color="gray", linewidth=1, label=f"Test prevalence={prevalence:.4f}")
    axes[0].set(title="ROC curves on Thursday test", xlabel="False-positive rate", ylabel="True-positive rate")
    axes[1].set(title="Precision-recall curves on Thursday test", xlabel="Recall", ylabel="Precision")
    for ax in axes:
        ax.legend(fontsize=9, loc="best")
    fig.tight_layout()
    fig.savefig(FIGURES / "final_roc_pr_curves.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    baselines = pd.read_csv(RESULTS / "historical_unweighted_tuned_test_metrics.csv").set_index("Model")
    weighted_seed42 = pd.read_csv(RESULTS / "weighted_mlp_test_by_seed.csv").set_index("Seed").loc[42]
    matrices = [
        ("Logistic Regression", [baselines.loc["Logistic Regression", "TN"], baselines.loc["Logistic Regression", "FP"], baselines.loc["Logistic Regression", "FN"], baselines.loc["Logistic Regression", "TP"]]),
        ("Random Forest", [baselines.loc["Random Forest", "TN"], baselines.loc["Random Forest", "FP"], baselines.loc["Random Forest", "FN"], baselines.loc["Random Forest", "TP"]]),
        ("Weighted MLP (seed 42)", [weighted_seed42["TN"], weighted_seed42["FP"], weighted_seed42["FN"], weighted_seed42["TP"]]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(17, 5))
    for ax, (name, values) in zip(axes, matrices):
        matrix = np.asarray(values, dtype=np.int64).reshape(2, 2)
        sns.heatmap(matrix, annot=True, fmt=",d", cmap="Blues", cbar=False, ax=ax,
                    xticklabels=["Benign", "Attack"], yticklabels=["Benign", "Attack"])
        ax.set_title(name)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
    fig.suptitle("Test confusion matrices at validation-selected thresholds", y=1.04)
    fig.tight_layout()
    fig.savefig(FIGURES / "final_confusion_matrices.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print("Saved final comparison, ROC/PR curves, and confusion matrices.")


if __name__ == "__main__":
    main()
