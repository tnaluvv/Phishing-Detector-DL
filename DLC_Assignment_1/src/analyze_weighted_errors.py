from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "final_clean"
if not DATA.exists():
    fallback_data = Path.home() / "DLC_Assignment_1" / "data" / "processed" / "final_clean"
    if fallback_data.exists():
        DATA = fallback_data
RESULTS = ROOT / "results" / "final_experiments"
MODELS = ROOT / "models" / "final_experiments"

class FinalMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(67, 256), nn.BatchNorm1d(256), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(256, 128), nn.BatchNorm1d(128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, 64), nn.BatchNorm1d(64), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(64, 1),
        )
    def forward(self, x): return self.network(x)

def load(name): return np.load(DATA / name, mmap_mode="r")

def main():
    X_test = load("X_test.npy")
    y_test = load("y_test.npy").ravel().astype(np.int8)
    kinds = load("attack_types_test.npy",).ravel()
    y_train = load("y_train.npy").ravel().astype(np.int8)
    X_train = load("X_train.npy")
    feature_names = list(joblib.load(ROOT / "models" / "selected_features.joblib"))

    rf = joblib.load(MODELS / "random_forest_tuned.joblib")
    rf_probs = rf.predict_proba(X_test)[:, 1]
    thresholds = pd.read_csv(RESULTS / "weighted_mlp_multi_seed.csv").set_index("Seed")["Threshold"]
    weighted_probs = np.load(RESULTS / "weighted_mlp_test_probabilities.npz")
    mlp42_probs = weighted_probs["seed_42"]
    mlp42_threshold = float(thresholds.loc[42])
    rf_threshold = float(pd.read_csv(RESULTS / "final_validation_comparison.csv").set_index("Model").loc["Random Forest", "Threshold"])

    rf_pred = rf_probs >= rf_threshold
    mlp_pred = mlp42_probs >= mlp42_threshold
    fn_infiltration = np.flatnonzero((y_test == 1) & (~rf_pred) & (kinds == "Infiltration"))
    fp_benign = np.flatnonzero((y_test == 0) & rf_pred)
    disagreement = np.flatnonzero((y_test == 1) & rf_pred & (~mlp_pred))
    preferred = [i for i in disagreement if str(kinds[i]).startswith("Web Attack")]
    if not preferred:
        preferred = list(disagreement)
    if not len(fn_infiltration) or not len(fp_benign) or not preferred:
        raise RuntimeError("Could not find all three requested error categories")
    case_indices = [int(fn_infiltration[0]), int(fp_benign[0]), int(preferred[0])]
    roles = ["RF_false_negative_unseen_Infiltration", "RF_false_positive_benign", "MLP_false_negative_RF_detects"]

    records = []
    for role, idx in zip(roles, case_indices):
        records.append({
            "Case": role,
            "Sample_Index": idx,
            "Actual_Label": int(y_test[idx]),
            "Attack_Type": str(kinds[idx]),
            "RF_Probability": float(rf_probs[idx]),
            "RF_Threshold": rf_threshold,
            "RF_Prediction": int(rf_pred[idx]),
            "Weighted_MLP_Seed_42_Probability": float(mlp42_probs[idx]),
            "MLP_Threshold_Seed_42": mlp42_threshold,
            "Weighted_MLP_Prediction": int(mlp_pred[idx]),
        })
    pd.DataFrame(records).to_csv(RESULTS / "weighted_error_cases.csv", index=False)

    # Compare each error vector to a reproducible random reference sample from
    # each training class in the standardized 67-dimensional feature space.
    rng = np.random.default_rng(20261216)
    benign_pool = np.flatnonzero(y_train == 0)
    attack_pool = np.flatnonzero(y_train == 1)
    ref_benign = rng.choice(benign_pool, size=min(25000, len(benign_pool)), replace=False)
    ref_attack = rng.choice(attack_pool, size=min(25000, len(attack_pool)), replace=False)
    train_benign = np.asarray(X_train[ref_benign], dtype=np.float32)
    train_attack = np.asarray(X_train[ref_attack], dtype=np.float32)
    feature_importance = rf.feature_importances_
    top_order = np.argsort(feature_importance)[::-1][:8]

    feature_records = []
    neighborhood_records = []
    for role, idx in zip(roles, case_indices):
        x = np.asarray(X_test[idx], dtype=np.float32)
        for rank, fi in enumerate(top_order, start=1):
            feature_records.append({
                "Case": role,
                "Sample_Index": idx,
                "Importance_Rank": rank,
                "Feature": feature_names[int(fi)],
                "RF_Feature_Importance": float(feature_importance[fi]),
                "Standardized_Value": float(x[fi]),
                "Train_Benign_Q05": float(np.quantile(train_benign[:, fi], .05)),
                "Train_Benign_Q50": float(np.quantile(train_benign[:, fi], .50)),
                "Train_Benign_Q95": float(np.quantile(train_benign[:, fi], .95)),
                "Train_Attack_Q05": float(np.quantile(train_attack[:, fi], .05)),
                "Train_Attack_Q50": float(np.quantile(train_attack[:, fi], .50)),
                "Train_Attack_Q95": float(np.quantile(train_attack[:, fi], .95)),
            })
        d_benign = np.linalg.norm(train_benign - x, axis=1)
        d_attack = np.linalg.norm(train_attack - x, axis=1)
        neighborhood_records.append({
            "Case": role,
            "Sample_Index": idx,
            "Nearest_Training_Benign_Distance": float(d_benign.min()),
            "Nearest_Training_Attack_Distance": float(d_attack.min()),
            "Reference_Sample_Per_Class": int(len(ref_benign)),
            "Distance_Method": "Euclidean distance on standardized 67-feature vectors; random reference sample seed 20261216",
        })
    pd.DataFrame(feature_records).to_csv(RESULTS / "weighted_error_case_features.csv", index=False)
    pd.DataFrame(neighborhood_records).to_csv(RESULTS / "weighted_error_case_neighborhoods.csv", index=False)

    print("RF threshold", rf_threshold, "weighted MLP seed42 threshold", mlp42_threshold)
    print(pd.DataFrame(records).to_string(index=False))
    print("\nNeighborhoods")
    print(pd.DataFrame(neighborhood_records).to_string(index=False))
    print("\nTop features and case values")
    print(pd.DataFrame(feature_records).groupby("Case").head(4).to_string(index=False))

if __name__ == "__main__": main()
