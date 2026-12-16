# Exported from 01_data_analysis.ipynb.
# The Jupyter notebook is the authoritative interactive version.

# %% Cell 1

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import torch
import sys
from pathlib import Path

print("Environment successfully configured")
print("Python:", sys.version.split()[0])
print("Pandas:", pd.__version__)
print("NumPy:", np.__version__)
print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())

if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))

# %% Cell 2

PROJECT_ROOT = Path.home() / "DLC_Assignment_1"
DATA_DIR = PROJECT_ROOT / "data"

csv_files = sorted(DATA_DIR.rglob("*.csv"))

print("Dataset directory:", DATA_DIR)
print("CSV files found:", len(csv_files))
print("-" * 70)

for file in csv_files:
    size_mb = file.stat().st_size / (1024 ** 2)
    print(f"{file.name} | {size_mb:.2f} MB")

assert len(csv_files) == 8, "Expected 8 CSV files"

# %% Cell 3
dataset_summary = []

for file in csv_files:
    rows = 0

    for chunk in pd.read_csv(file, chunksize=100_000):
        rows += len(chunk)
        columns = len(chunk.columns)

    dataset_summary.append({
        "File": file.name,
        "Rows": rows,
        "Columns": columns,
        "Size_MB": round(file.stat().st_size / 1024**2, 2)
    })

summary_df = pd.DataFrame(dataset_summary)

display(summary_df)

print("Total rows:", summary_df["Rows"].sum())
print("Total files:", len(summary_df))

summary_df.to_csv(
    PROJECT_ROOT / "results" / "dataset_summary.csv",
    index=False
)

# %% Cell 4
from collections import Counter

class_counts = Counter()

for file in csv_files:
    for chunk in pd.read_csv(
        file,
        chunksize=100_000,
        usecols=lambda c: c.strip() == "Label"
    ):
        chunk.columns = chunk.columns.str.strip()
        labels = chunk["Label"].str.strip()
        class_counts.update(labels.dropna().value_counts().to_dict())

class_df = pd.DataFrame(
    class_counts.items(),
    columns=["Attack Type", "Count"]
)

class_df = class_df.sort_values(
    "Count", ascending=False
).reset_index(drop=True)

class_df["Percentage"] = (
    class_df["Count"] / class_df["Count"].sum() * 100
).round(4)

display(class_df)

class_df.to_csv(
    PROJECT_ROOT / "results" / "class_distribution.csv",
    index=False
)

# %% Cell 5
plt.figure(figsize=(14, 8))

sns.barplot(
    data=class_df,
    x="Count",
    y="Attack Type",
    color="steelblue"
)

plt.xscale("log")
plt.title("CIC-IDS2017 Class Distribution", fontsize=16)
plt.xlabel("Number of Network Flows (Log Scale)")
plt.ylabel("Attack Type")
plt.grid(axis="x", alpha=0.3)
plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" / "class_distribution.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

# %% Cell 6
from collections import Counter

missing_counts = Counter()
positive_inf_counts = Counter()
negative_inf_counts = Counter()

total_rows = 0

for file in csv_files:
    print("Processing:", file.name)

    for chunk in pd.read_csv(file, chunksize=100_000):
        chunk.columns = chunk.columns.str.strip()

        total_rows += len(chunk)

        missing_counts.update(
            chunk.isna().sum().to_dict()
        )

        numeric = chunk.select_dtypes(include=np.number)

        positive_inf_counts.update(
            numeric.eq(np.inf).sum().to_dict()
        )

        negative_inf_counts.update(
            numeric.eq(-np.inf).sum().to_dict()
        )

quality_df = pd.DataFrame({
    "Missing_NaN": pd.Series(missing_counts),
    "Positive_Inf": pd.Series(positive_inf_counts),
    "Negative_Inf": pd.Series(negative_inf_counts)
}).fillna(0).astype("int64")

quality_df["Total_Issues"] = quality_df.sum(axis=1)

quality_df = quality_df.sort_values(
    "Total_Issues", ascending=False
)

print("\nDATA QUALITY AUDIT")
print("Total rows:", total_rows)
print("Total NaN:", sum(missing_counts.values()))
print("Total +Inf:", sum(positive_inf_counts.values()))
print("Total -Inf:", sum(negative_inf_counts.values()))

display(quality_df[quality_df["Total_Issues"] > 0])

quality_df.to_csv(
    PROJECT_ROOT / "results" / "data_quality_audit.csv"
)

# %% Cell 7
header = pd.read_csv(csv_files[0], nrows=0)

feature_names = [
    c for c in header.columns
    if c.strip() != "Label"
]

feature_audit = []

for feature in feature_names:
    counts = Counter()

    for file in csv_files:
        for chunk in pd.read_csv(
            file,
            usecols=[feature],
            chunksize=100_000
        ):
            values = chunk[feature].replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

            counts.update(values.value_counts().to_dict())

    valid_count = sum(counts.values())

    dominant_ratio = (
        max(counts.values()) / valid_count
        if valid_count else np.nan
    )

    feature_audit.append({
        "Feature": feature.strip(),
        "Unique_Values": len(counts),
        "Valid_Values": valid_count,
        "Dominant_Ratio": dominant_ratio,
        "Constant": len(counts) == 1,
        "Near_Constant": (
            len(counts) > 1 and dominant_ratio >= 0.99
        )
    })

    print("Audited:", feature.strip())

feature_audit_df = pd.DataFrame(feature_audit)

display(
    feature_audit_df[
        feature_audit_df["Constant"] |
        feature_audit_df["Near_Constant"]
    ]
)

feature_audit_df.to_csv(
    PROJECT_ROOT / "results" / "feature_variance_audit.csv",
    index=False
)

print("Constant features:",
      feature_audit_df["Constant"].sum())

print("Near-constant features:",
      feature_audit_df["Near_Constant"].sum())

# %% Cell 8
seen_hashes = set()
duplicate_audit = []

for file in csv_files:
    file_hashes = set()

    rows = 0
    within_duplicates = 0
    cross_duplicates = 0

    for chunk in pd.read_csv(
        file, chunksize=100_000
    ):
        chunk.columns = chunk.columns.str.strip()

        hashes = pd.util.hash_pandas_object(
            chunk, index=False
        ).to_numpy()

        for h in hashes:
            h = int(h)
            rows += 1

            if h in file_hashes:
                within_duplicates += 1
            elif h in seen_hashes:
                cross_duplicates += 1

            file_hashes.add(h)

    seen_hashes.update(file_hashes)

    duplicate_audit.append({
        "File": file.name,
        "Rows": rows,
        "Within_File_Duplicates": within_duplicates,
        "Cross_File_Duplicates": cross_duplicates,
        "Total_Duplicates": (
            within_duplicates + cross_duplicates
        )
    })

    print("Processed:", file.name)

duplicate_df = pd.DataFrame(duplicate_audit)

display(duplicate_df)

total_duplicates = duplicate_df[
    "Total_Duplicates"
].sum()

print("Total records:", duplicate_df["Rows"].sum())
print("Estimated duplicates:", total_duplicates)
print("Unique row hashes:", len(seen_hashes))

print(
    "Duplicate percentage:",
    round(
        total_duplicates /
        duplicate_df["Rows"].sum() * 100, 4
    )
)

duplicate_df.to_csv(
    PROJECT_ROOT / "results" / "duplicate_audit.csv",
    index=False
)

del seen_hashes, file_hashes

# %% Cell 9
schema = pd.read_csv(csv_files[0], nrows=1000)
schema.columns = schema.columns.str.strip()

identifier_fields = {
    "flow id",
    "source ip",
    "destination ip",
    "src ip",
    "dst ip",
    "source port",
    "destination port",
    "src port",
    "dst port",
    "timestamp"
}

schema_records = []

for column in schema.columns:

    if column.lower() == "label":
        decision = "Target only"
        reason = "Ground truth label"

    elif column.lower() in identifier_fields:
        decision = "Exclude from model"
        reason = "Potential identifier or session leakage"

    else:
        decision = "Candidate feature"
        reason = "Requires training-only audit"

    schema_records.append({
        "Feature": column,
        "Data_Type": str(schema[column].dtype),
        "Decision": decision,
        "Reason": reason
    })

schema_df = pd.DataFrame(schema_records)

display(schema_df)

print("Total columns:", len(schema_df))

print("\nIdentifier and leakage-prone fields:")

display(
    schema_df[
        schema_df["Decision"] != "Candidate feature"
    ]
)

schema_df.to_csv(
    PROJECT_ROOT / "results" / "schema_leakage_audit.csv",
    index=False
)

# %% Cell 10
capture_records = []
capture_class_records = []

for file in csv_files:
    counts = Counter()
    rows = 0

    for chunk in pd.read_csv(
        file,
        usecols=lambda c: c.strip() == "Label",
        chunksize=100_000
    ):
        chunk.columns = chunk.columns.str.strip()
        labels = chunk["Label"].str.strip()

        rows += len(chunk)
        counts.update(labels.dropna().value_counts().to_dict())

    benign = counts.get("BENIGN", 0)
    attacks = sum(counts.values()) - benign

    capture_records.append({
        "Capture": file.name,
        "Day": file.name.split("-")[0],
        "Total": rows,
        "Benign": benign,
        "Attack": attacks,
        "Missing_Labels": rows - sum(counts.values()),
        "Attack_Percentage": round(attacks / rows * 100, 4)
    })

    for label, count in counts.items():
        capture_class_records.append({
            "Capture": file.name,
            "Attack_Type": label,
            "Count": count
        })

capture_df = pd.DataFrame(capture_records)
capture_classes_df = pd.DataFrame(capture_class_records)

display(capture_df)

capture_df.to_csv(
    PROJECT_ROOT / "results" / "capture_distribution.csv",
    index=False
)

capture_classes_df.to_csv(
    PROJECT_ROOT / "results" / "capture_class_distribution.csv",
    index=False
)

# %% Cell 11
plot_df = capture_df.copy()

plot_df["Capture"] = plot_df["Capture"].str.replace(
    ".pcap_ISCX.csv", "", regex=False
)

ax = plot_df.set_index("Capture")[
    ["Benign", "Attack"]
].plot(
    kind="barh",
    stacked=True,
    figsize=(14, 7),
    color=["#2563eb", "#ef4444"]
)

plt.title("Network Traffic Distribution by Capture")
plt.xlabel("Number of Network Flows")
plt.ylabel("Capture File")
plt.legend(title="Traffic Type")
plt.grid(axis="x", alpha=0.25)
plt.tight_layout()

plt.savefig(
    PROJECT_ROOT / "figures" / "capture_distribution.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

# %% Cell 12
day_df = capture_df.groupby("Day")[
    ["Total", "Benign", "Attack"]
].sum()

day_order = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday"
]

day_df = day_df.reindex(day_order)

day_df["Dataset_Percentage"] = (
    day_df["Total"] / day_df["Total"].sum() * 100
).round(2)

day_df["Attack_Percentage"] = (
    day_df["Attack"] / day_df["Total"] * 100
).round(2)

display(day_df)

day_df.to_csv(
    PROJECT_ROOT / "results" / "day_distribution.csv"
)

# %% Cell 13
split_days = {
    "Train": ["Monday", "Wednesday", "Friday"],
    "Validation": ["Tuesday"],
    "Test": ["Thursday"]
}

split_files = {
    split: [
        file for file in csv_files
        if file.name.split("-")[0] in days
    ]
    for split, days in split_days.items()
}

split_records = []

for split, days in split_days.items():
    subset = capture_df[
        capture_df["Day"].isin(days)
    ]

    total = subset["Total"].sum()
    benign = subset["Benign"].sum()
    attacks = subset["Attack"].sum()

    split_records.append({
        "Split": split,
        "Days": ", ".join(days),
        "Files": len(split_files[split]),
        "Total_Rows": total,
        "Benign": benign,
        "Attack": attacks,
        "Dataset_Percentage": round(
            total / capture_df["Total"].sum() * 100, 2
        ),
        "Attack_Percentage": round(
            attacks / total * 100, 2
        )
    })

split_df = pd.DataFrame(split_records)

display(split_df)

split_df.to_csv(
    PROJECT_ROOT / "results" / "split_summary.csv",
    index=False
)

# %% Cell 14
from itertools import combinations

overlap_records = []

for a, b in combinations(split_days.keys(), 2):

    day_overlap = set(split_days[a]) & set(split_days[b])

    file_overlap = (
        set(split_files[a]) &
        set(split_files[b])
    )

    overlap_records.append({
        "Comparison": f"{a} vs {b}",
        "Day_Overlap": len(day_overlap),
        "File_Overlap": len(file_overlap)
    })

    assert not day_overlap
    assert not file_overlap

all_assigned = [
    file
    for files in split_files.values()
    for file in files
]

assert len(all_assigned) == len(csv_files)
assert set(all_assigned) == set(csv_files)

overlap_df = pd.DataFrame(overlap_records)

display(overlap_df)

overlap_df.to_csv(
    PROJECT_ROOT / "results" / "split_overlap_audit.csv",
    index=False
)

print("SUCCESS: Zero capture-group overlap")
print("SUCCESS: All capture files assigned")

# %% Cell 15
day_to_split = {
    day: split
    for split, days in split_days.items()
    for day in days
}

shift_df = capture_classes_df.copy()

shift_df["Day"] = (
    shift_df["Capture"].str.split("-").str[0]
)

shift_df["Split"] = (
    shift_df["Day"].map(day_to_split)
)

shift_table = shift_df.pivot_table(
    index="Attack_Type",
    columns="Split",
    values="Count",
    aggfunc="sum",
    fill_value=0
)

shift_table = shift_table.reindex(
    columns=["Train", "Validation", "Test"],
    fill_value=0
)

display(shift_table)

shift_table.to_csv(
    PROJECT_ROOT / "results" / "attack_shift_audit.csv"
)

unseen_test_attacks = shift_table[
    (shift_table["Train"] == 0) &
    (shift_table["Test"] > 0)
]

print("Unseen attack types in Test:")
display(unseen_test_attacks)

# %% Cell 16
model_features = schema_df.loc[
    schema_df["Decision"] == "Candidate feature",
    "Feature"
].tolist()

split_hashes = {}

for split, files in split_files.items():
    hashes_set = set()

    for file in files:
        for chunk in pd.read_csv(
            file, chunksize=100_000
        ):
            chunk.columns = chunk.columns.str.strip()

            features = chunk[model_features].astype(
                "float64"
            )

            features = features.replace(
                [np.inf, -np.inf], np.nan
            )

            hashes = pd.util.hash_pandas_object(
                features, index=False
            ).to_numpy()

            hashes_set.update(map(int, hashes))

    split_hashes[split] = hashes_set

    print(split, "unique feature hashes:",
          len(hashes_set))

cross_split_records = []

for a, b in combinations(split_hashes.keys(), 2):

    overlap = len(
        split_hashes[a] & split_hashes[b]
    )

    cross_split_records.append({
        "Comparison": f"{a} vs {b}",
        "Overlapping_Feature_Hashes": overlap
    })

cross_split_df = pd.DataFrame(
    cross_split_records
)

display(cross_split_df)

cross_split_df.to_csv(
    PROJECT_ROOT / "results" /
    "cross_split_duplicate_audit.csv",
    index=False
)

# %% Cell 17
train_min = pd.Series(
    np.inf, index=model_features
)

train_max = pd.Series(
    -np.inf, index=model_features
)

train_valid = pd.Series(
    0, index=model_features, dtype="int64"
)

for file in split_files["Train"]:

    print("Processing:", file.name)

    for chunk in pd.read_csv(
        file, chunksize=100_000
    ):
        chunk.columns = chunk.columns.str.strip()

        X = chunk[model_features].astype("float64")

        X = X.replace(
            [np.inf, -np.inf], np.nan
        )

        train_valid += X.count()

        train_min = pd.concat(
            [train_min, X.min()], axis=1
        ).min(axis=1)

        train_max = pd.concat(
            [train_max, X.max()], axis=1
        ).max(axis=1)

constant_features = train_min[
    train_min == train_max
].index.tolist()

empty_features = train_valid[
    train_valid == 0
].index.tolist()

removed_features = set(
    constant_features + empty_features
)

selected_features = [
    feature for feature in model_features
    if feature not in removed_features
]

print("\nOriginal candidate features:",
      len(model_features))

print("Constant features:",
      len(constant_features))

print("Empty features:",
      len(empty_features))

print("Selected features:",
      len(selected_features))

print("\nRemoved features:")

for feature in sorted(removed_features):
    print(feature)

feature_selection_df = pd.DataFrame({
    "Feature": model_features,
    "Selected": [
        f in selected_features
        for f in model_features
    ]
})

display(feature_selection_df)

feature_selection_df.to_csv(
    PROJECT_ROOT / "results" /
    "training_feature_selection.csv",
    index=False
)

# %% Cell 18
print("=" * 60)
print("PART A - DATA ENGINEERING AUDIT")
print("=" * 60)

print("\n1. DATASET SUMMARY")
print("Total records:", summary_df["Rows"].sum())
print("Total CSV files:", len(csv_files))

print("\n2. DATA QUALITY")
display(quality_df[quality_df["Total_Issues"] > 0])

print("\n3. DUPLICATE RECORDS")
display(duplicate_df)

print("\n4. CROSS-SPLIT OVERLAP")
display(cross_split_df)

print("\n5. FEATURE SELECTION")
print("Original features:", len(model_features))
print("Removed features:", len(removed_features))
print("Selected features:", len(selected_features))

print("\n6. DATASET SPLIT")
display(split_df)

# %% Cell 19
import gc

split_hashes.clear()
gc.collect()

final_hashes = {}

for split, files in split_files.items():
    hashes_set = set()

    for file in files:
        for chunk in pd.read_csv(
            file, chunksize=100_000
        ):
            chunk.columns = chunk.columns.str.strip()

            X = chunk[selected_features].astype("float64")
            X = X.replace([np.inf, -np.inf], np.nan)
            X = X.mask(X == 0, 0.0)

            hashes = pd.util.hash_pandas_object(
                X, index=False
            ).to_numpy()

            hashes_set.update(map(int, hashes))

    final_hashes[split] = hashes_set

    print(split, "unique hashes:", len(hashes_set))

final_overlap = []

for a, b in combinations(final_hashes.keys(), 2):
    final_overlap.append({
        "Comparison": f"{a} vs {b}",
        "Overlap": len(final_hashes[a] & final_hashes[b])
    })

final_overlap_df = pd.DataFrame(final_overlap)

display(final_overlap_df)

final_overlap_df.to_csv(
    PROJECT_ROOT / "results" / "selected_feature_overlap.csv",
    index=False
)

# %% Cell 20
import gc

processed_dir = PROJECT_ROOT / "data" / "processed"
processed_dir.mkdir(parents=True, exist_ok=True)

cleaning_records = []
clean_hashes = {}

for split in ["Train", "Validation", "Test"]:

    print("Processing:", split)

    output_file = processed_dir / f"{split.lower()}_clean.csv"

    if output_file.exists():
        output_file.unlink()

    blocked_hashes = set()

    for previous_hashes in clean_hashes.values():
        blocked_hashes.update(previous_hashes)

    current_hashes = set()

    original_rows = 0
    removed_overlap = 0
    removed_missing_labels = 0
    saved_rows = 0
    first_chunk = True

    for file in split_files[split]:

        for chunk in pd.read_csv(
            file, chunksize=100_000
        ):
            chunk.columns = chunk.columns.str.strip()
            original_rows += len(chunk)

            valid_labels = chunk["Label"].notna()

            removed_missing_labels += int(
                (~valid_labels).sum()
            )

            chunk = chunk.loc[valid_labels].copy()

            X = chunk[selected_features].astype("float64")

            X = X.replace(
                [np.inf, -np.inf], np.nan
            )

            X = X.mask(X == 0, 0.0)

            hashes = pd.util.hash_pandas_object(
                X, index=False
            )

            keep_mask = ~hashes.isin(blocked_hashes)

            removed_overlap += int(
                (~keep_mask).sum()
            )

            clean_chunk = X.loc[keep_mask].copy()

            labels = chunk.loc[
                keep_mask, "Label"
            ].str.strip()

            labels = labels.str.replace(
                "\ufffd", "-", regex=False
            )

            clean_chunk["Attack_Type"] = labels

            clean_chunk["Label"] = (
                labels != "BENIGN"
            ).astype("int8")

            current_hashes.update(
                map(int, hashes.loc[keep_mask])
            )

            saved_rows += len(clean_chunk)

            clean_chunk.to_csv(
                output_file,
                mode="w" if first_chunk else "a",
                header=first_chunk,
                index=False
            )

            first_chunk = False

    clean_hashes[split] = current_hashes

    cleaning_records.append({
        "Split": split,
        "Original_Rows": original_rows,
        "Removed_Overlap": removed_overlap,
        "Removed_Missing_Labels": removed_missing_labels,
        "Saved_Rows": saved_rows
    })

    print("Saved:", saved_rows)
    print("Removed overlap:", removed_overlap)

    del blocked_hashes
    gc.collect()

cleaning_df = pd.DataFrame(cleaning_records)

display(cleaning_df)

cleaning_df.to_csv(
    PROJECT_ROOT / "results" / "cleaning_summary.csv",
    index=False
)

# %% Cell 21
verified_records = []

for a, b in combinations(clean_hashes.keys(), 2):

    overlap = len(
        clean_hashes[a] & clean_hashes[b]
    )

    verified_records.append({
        "Comparison": f"{a} vs {b}",
        "Overlap_After_Cleaning": overlap
    })

    assert overlap == 0, f"Overlap detected: {a}, {b}"

verified_df = pd.DataFrame(verified_records)

display(verified_df)

verified_df.to_csv(
    PROJECT_ROOT / "results" / "zero_overlap_verification.csv",
    index=False
)

print("SUCCESS: Zero cross-split feature hash overlap")

del clean_hashes, final_hashes
gc.collect()

# %% Cell 22
verified_records = []

for a, b in combinations(clean_hashes.keys(), 2):

    overlap = len(
        clean_hashes[a] & clean_hashes[b]
    )

    verified_records.append({
        "Comparison": f"{a} vs {b}",
        "Overlap_After_Cleaning": overlap
    })

    assert overlap == 0, f"Overlap detected: {a}, {b}"

verified_df = pd.DataFrame(verified_records)

display(verified_df)

verified_df.to_csv(
    PROJECT_ROOT / "results" / "zero_overlap_verification.csv",
    index=False
)

print("SUCCESS: Zero cross-split feature hash overlap")

del clean_hashes, final_hashes
gc.collect()

# %% Cell 23
clean_stats = []
clean_class_records = []

for split in ["Train", "Validation", "Test"]:
    path = processed_dir / f"{split.lower()}_clean.csv"

    counts = Counter()
    rows = 0

    for chunk in pd.read_csv(
        path,
        usecols=["Label", "Attack_Type"],
        chunksize=100_000
    ):
        rows += len(chunk)
        counts.update(
            chunk["Attack_Type"].value_counts().to_dict()
        )

    benign = counts.get("BENIGN", 0)
    attacks = sum(counts.values()) - benign

    clean_stats.append({
        "Split": split,
        "Total_Rows": rows,
        "Benign": benign,
        "Attack": attacks,
        "Attack_Percentage": round(attacks / rows * 100, 4)
    })

    for label, count in counts.items():
        clean_class_records.append({
            "Split": split,
            "Attack_Type": label,
            "Count": count
        })

clean_stats_df = pd.DataFrame(clean_stats)
clean_classes_df = pd.DataFrame(clean_class_records)

display(clean_stats_df)
display(clean_classes_df)

clean_stats_df.to_csv(
    PROJECT_ROOT / "results" / "clean_dataset_statistics.csv",
    index=False
)

clean_classes_df.to_csv(
    PROJECT_ROOT / "results" / "clean_class_distribution.csv",
    index=False
)

# %% Cell 24
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
import joblib
import gc

train_path = processed_dir / "train_clean.csv"

X_train_raw = pd.read_csv(
    train_path,
    usecols=selected_features,
    dtype="float64"
)[selected_features]

X_train_raw = X_train_raw.replace(
    [np.inf, -np.inf], np.nan
)

final_features = [
    c for c in selected_features
    if X_train_raw[c].nunique(dropna=True) > 1
]

X_train_raw = X_train_raw[final_features]

imputer = SimpleImputer(strategy="median")

imputer.fit(X_train_raw)

print("Imputer fitted on Training Set only")
print("Training rows:", len(X_train_raw))
print("Final features:", len(final_features))

joblib.dump(
    imputer,
    PROJECT_ROOT / "models" / "imputer.joblib"
)

del X_train_raw
gc.collect()

print("SUCCESS: Imputer saved")

# %% Cell 25
scaler = StandardScaler()

for chunk in pd.read_csv(
    train_path,
    usecols=final_features,
    chunksize=100_000
):
    X = chunk[final_features].astype("float64")

    X = X.replace(
        [np.inf, -np.inf], np.nan
    )

    X = imputer.transform(X)

    scaler.partial_fit(X)

joblib.dump(
    scaler,
    PROJECT_ROOT / "models" / "scaler.joblib"
)

joblib.dump(
    final_features,
    PROJECT_ROOT / "models" / "selected_features.joblib"
)

print("SUCCESS: StandardScaler fitted")
print("Training samples:", scaler.n_samples_seen_)
print("Number of features:", scaler.n_features_in_)
print("Scaler and feature list saved")

# %% Cell 26
import numpy as np
import pandas as pd
import gc

final_dir = processed_dir / "final"
final_dir.mkdir(parents=True, exist_ok=True)

transform_records = []

for split in ["Train", "Validation", "Test"]:

    print(f"\nProcessing {split}...")

    name = split.lower()
    path = processed_dir / f"{name}_clean.csv"

    n_rows = sum(
        len(chunk)
        for chunk in pd.read_csv(
            path,
            usecols=["Label"],
            chunksize=100_000
        )
    )

    X_out = np.lib.format.open_memmap(
        final_dir / f"X_{name}.npy",
        mode="w+",
        dtype=np.float32,
        shape=(n_rows, len(final_features))
    )

    y_out = np.lib.format.open_memmap(
        final_dir / f"y_{name}.npy",
        mode="w+",
        dtype=np.int64,
        shape=(n_rows,)
    )

    attack_types = []
    offset = 0

    for chunk in pd.read_csv(
        path,
        chunksize=100_000
    ):

        X = chunk[final_features].astype("float64")
        X = X.replace([np.inf, -np.inf], np.nan)

        X = imputer.transform(X)
        X = scaler.transform(X)
        X = X.astype(np.float32)

        y = chunk["Label"].to_numpy(dtype=np.int64)

        assert np.isfinite(X).all()
        assert np.isin(y, [0, 1]).all()

        end = offset + len(chunk)

        X_out[offset:end] = X
        y_out[offset:end] = y

        attack_types.extend(
            chunk["Attack_Type"].astype(str).tolist()
        )

        offset = end

    assert offset == n_rows

    X_out.flush()
    y_out.flush()

    np.save(
        final_dir / f"attack_types_{name}.npy",
        np.asarray(attack_types, dtype=str)
    )

    transform_records.append({
        "Split": split,
        "Rows": n_rows,
        "Features": len(final_features),
        "Benign": int((y_out == 0).sum()),
        "Attack": int((y_out == 1).sum()),
        "Data_Type": "float32"
    })

    print(f"SUCCESS: {split} saved")
    print("Shape:", X_out.shape)

    del X_out, y_out, attack_types
    gc.collect()

transform_df = pd.DataFrame(transform_records)

display(transform_df)

transform_df.to_csv(
    PROJECT_ROOT / "results" / "final_dataset_summary.csv",
    index=False
)

# %% Cell 27
validation_records = []

for split in ["train", "validation", "test"]:

    X = np.load(
        final_dir / f"X_{split}.npy",
        mmap_mode="r"
    )

    y = np.load(
        final_dir / f"y_{split}.npy",
        mmap_mode="r"
    )

    attack_types = np.load(
        final_dir / f"attack_types_{split}.npy",
        mmap_mode="r"
    )

    finite = all(
        np.isfinite(X[i:i+100_000]).all()
        for i in range(0, len(X), 100_000)
    )

    assert len(X) == len(y) == len(attack_types)
    assert X.shape[1] == 67
    assert finite
    assert np.isin(y, [0, 1]).all()

    validation_records.append({
        "Split": split,
        "Samples": len(X),
        "Features": X.shape[1],
        "NaN_or_Inf": not finite,
        "Valid_Labels": True,
        "Status": "PASSED"
    })

validation_df = pd.DataFrame(validation_records)

display(validation_df)

validation_df.to_csv(
    PROJECT_ROOT / "results" / "final_validation.csv",
    index=False
)

print("SUCCESS: All dataset integrity checks passed")

# %% Cell 28
from itertools import combinations
import numpy as np
import pandas as pd
import gc

transformed_hashes = {}

for split in ["train", "validation", "test"]:

    X = np.load(
        final_dir / f"X_{split}.npy",
        mmap_mode="r"
    )

    hashes = set()

    for start in range(0, len(X), 100_000):

        batch = np.array(
            X[start:start + 100_000],
            copy=True
        )

        # Normalize positive and negative zero
        batch[batch == 0] = 0.0

        batch_hashes = pd.util.hash_pandas_object(
            pd.DataFrame(batch),
            index=False
        ).to_numpy()

        hashes.update(batch_hashes.tolist())

    transformed_hashes[split] = hashes

    print(f"{split}: {len(hashes):,} unique hashes")

    del X
    gc.collect()

post_transform_records = []

for a, b in combinations(transformed_hashes.keys(), 2):

    overlap = len(
        transformed_hashes[a] & transformed_hashes[b]
    )

    post_transform_records.append({
        "Comparison": f"{a} vs {b}",
        "Overlap": overlap,
        "Status": "PASSED" if overlap == 0 else "REVIEW"
    })

post_transform_df = pd.DataFrame(
    post_transform_records
)

display(post_transform_df)

post_transform_df.to_csv(
    PROJECT_ROOT / "results" /
    "post_transformation_overlap.csv",
    index=False
)

if post_transform_df["Overlap"].sum() == 0:
    print("SUCCESS: Zero post-transformation overlap")
else:
    print("WARNING: Additional overlap detected")

del transformed_hashes
gc.collect()

# %% Cell 29
from itertools import combinations
import numpy as np
import pandas as pd
import gc

final_clean_dir = processed_dir / "final_clean"
final_clean_dir.mkdir(parents=True, exist_ok=True)

seen_hashes = set()
cleaning_records = []

for split in ["train", "validation", "test"]:

    print(f"\nProcessing {split}...")

    X = np.load(
        final_dir / f"X_{split}.npy",
        mmap_mode="r"
    )

    y = np.load(
        final_dir / f"y_{split}.npy",
        mmap_mode="r"
    )

    attacks = np.load(
        final_dir / f"attack_types_{split}.npy",
        mmap_mode="r"
    )

    keep = np.ones(len(X), dtype=bool)
    current_hashes = set()

    for start in range(0, len(X), 100_000):

        end = min(start + 100_000, len(X))

        batch = np.array(X[start:end], copy=True)
        batch[batch == 0] = 0.0

        hashes = pd.util.hash_pandas_object(
            pd.DataFrame(batch),
            index=False
        ).to_numpy().tolist()

        mask = np.array(
            [h not in seen_hashes for h in hashes],
            dtype=bool
        )

        keep[start:end] = mask

        current_hashes.update(
            h for h, valid in zip(hashes, mask)
            if valid
        )

    seen_hashes.update(current_hashes)

    retained = int(keep.sum())
    removed = len(X) - retained

    X_out = np.lib.format.open_memmap(
        final_clean_dir / f"X_{split}.npy",
        mode="w+",
        dtype=np.float32,
        shape=(retained, X.shape[1])
    )

    offset = 0

    for start in range(0, len(X), 100_000):

        end = min(start + 100_000, len(X))
        batch = X[start:end][keep[start:end]]

        X_out[offset:offset + len(batch)] = batch
        offset += len(batch)

    assert offset == retained

    X_out.flush()

    np.save(
        final_clean_dir / f"y_{split}.npy",
        y[keep]
    )

    np.save(
        final_clean_dir / f"attack_types_{split}.npy",
        attacks[keep]
    )

    cleaning_records.append({
        "Split": split,
        "Before": len(X),
        "Removed": removed,
        "After": retained,
        "Features": X.shape[1]
    })

    print("Before:", len(X))
    print("Removed:", removed)
    print("After:", retained)

    del X, y, attacks, X_out
    del current_hashes, keep
    gc.collect()

cleaning_df = pd.DataFrame(cleaning_records)

display(cleaning_df)

cleaning_df.to_csv(
    PROJECT_ROOT / "results" /
    "final_overlap_removal.csv",
    index=False
)

del seen_hashes
gc.collect()

print("SUCCESS: Final overlap removal completed")

# %% Cell 30
from itertools import combinations

verified_hashes = {}

for split in ["train", "validation", "test"]:

    X = np.load(
        final_clean_dir / f"X_{split}.npy",
        mmap_mode="r"
    )

    hashes = set()

    for start in range(0, len(X), 100_000):

        batch = np.array(
            X[start:start + 100_000],
            copy=True
        )

        batch[batch == 0] = 0.0

        batch_hashes = pd.util.hash_pandas_object(
            pd.DataFrame(batch),
            index=False
        ).to_numpy()

        hashes.update(batch_hashes.tolist())

    verified_hashes[split] = hashes

    print(f"{split}: {len(hashes):,} unique hashes")

    del X
    gc.collect()

verification_records = []

for a, b in combinations(verified_hashes.keys(), 2):

    overlap = len(
        verified_hashes[a] & verified_hashes[b]
    )

    verification_records.append({
        "Comparison": f"{a} vs {b}",
        "Final_Overlap": overlap,
        "Status": "PASSED" if overlap == 0 else "FAILED"
    })

final_verification_df = pd.DataFrame(
    verification_records
)

display(final_verification_df)

final_verification_df.to_csv(
    PROJECT_ROOT / "results" /
    "final_zero_overlap_verification.csv",
    index=False
)

assert final_verification_df["Final_Overlap"].sum() == 0

del verified_hashes
gc.collect()

print("SUCCESS: Zero final cross-split hash overlap")

# %% Cell 31
class_records = []

for split in ["train", "validation", "test"]:

    before = np.load(
        final_dir / f"attack_types_{split}.npy",
        mmap_mode="r"
    )

    after = np.load(
        final_clean_dir / f"attack_types_{split}.npy",
        mmap_mode="r"
    )

    before_counts = pd.Series(before).value_counts()
    after_counts = pd.Series(after).value_counts()

    for label, count in before_counts.items():

        remaining = int(after_counts.get(label, 0))

        class_records.append({
            "Split": split,
            "Attack_Type": label,
            "Before": int(count),
            "After": remaining,
            "Removed": int(count) - remaining,
            "Retention_Percentage": round(
                remaining / count * 100, 2
            ),
            "Status": (
                "PRESERVED" if remaining > 0
                else "LOST"
            )
        })

class_preservation_df = pd.DataFrame(class_records)

display(class_preservation_df)

class_preservation_df.to_csv(
    PROJECT_ROOT / "results" /
    "final_class_preservation.csv",
    index=False
)

lost_classes = class_preservation_df[
    class_preservation_df["Status"] == "LOST"
]

if lost_classes.empty:
    print("SUCCESS: All original classes preserved")
else:
    print("WARNING: Some classes disappeared")
    display(lost_classes)

# %% Cell 32

