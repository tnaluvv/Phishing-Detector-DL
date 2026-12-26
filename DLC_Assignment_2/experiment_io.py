"""Compatibility and write protection for the frozen DLC experiments."""
import hashlib
import json
import math
from pathlib import Path


def fingerprint(path):
    """Match the training platform's text layout. Never normalize model bytes."""
    path = Path(path)
    data = path.read_bytes()
    if path.name in {"url_split.csv", "hdfs_blocks.csv", "hdfs_thresholds.json"}:
        data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    elif path.name in {"url_cnn.py", "hdfs_gru.py"}:
        data = data.replace(b"\r\n", b"\n")
        # The two original modules ended with an extra CRLF after the final LF.
        if data.endswith(b"\n\n"):
            data = data[:-1] + b"\r\n"
        elif data.endswith(b"\n"):
            # Git cleanup removed the final empty line in the published modules.
            data += b"\r\n"
    return hashlib.sha256(data).hexdigest()


def require_hash(path, expected):
    if fingerprint(path) != expected:
        raise ValueError(f"Wrong file for this run: {path.name}. Restore the matching copy.")


def check_settings(saved, calculated, key="settings"):
    """Only allow small numerical differences in validation estimates."""
    if isinstance(calculated, dict):
        if not isinstance(saved, dict) or saved.keys() != calculated.keys():
            raise ValueError(f"Different fields in {key}")
        for name in calculated:
            check_settings(saved[name], calculated[name], f"{key}.{name}")
    elif isinstance(calculated, float):
        if not math.isclose(saved, calculated, abs_tol=1e-6, rel_tol=0):
            raise ValueError(f"Validation mismatch in {key}")
    elif saved != calculated:
        raise ValueError(f"Artifact mismatch in {key}")


def freeze(path, calculated):
    """Always keep the original decision thresholds, even on a different CPU."""
    if not path.exists():
        with path.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(calculated, f, indent=2)
    saved = json.loads(path.read_text(encoding="utf-8"))
    check_settings(saved, calculated)
    return saved


def require_replay(files, frozen):
    """Fail before training/scoring when a completed run is missing artifacts."""
    if frozen:
        missing = [p.name for p in files if not p.is_file()]
        if missing:
            raise FileNotFoundError("Incomplete frozen run. Restore " + ", ".join(missing)
                                    + " or use a separate clean training folder.")

def restore_hdfs_scores(root, held, lock):
    """Recreate local CSV caches from output scores only, never from new predictions."""
    import numpy as np

    archive = root / "results/hdfs_replay.npz"
    folder = root / "data/processed"
    original = folder / "hdfs_test_scores.csv"
    shuffled = folder / "hdfs_shuffled_scores.csv"
    if not archive.is_file() or (original.exists() and shuffled.exists()):
        return
    signature = fingerprint(lock)
    require_hash(folder / "hdfs_blocks.csv", json.loads(lock.read_text())["data_sha256"])
    with np.load(archive, allow_pickle=False) as stored:
        if stored["lock"].item() != signature:
            raise ValueError("HDFS replay belongs to another run")
        rows = held[["BlockId", "label", "test_status"]].copy()
        rows["count_lr"] = stored["count_lr"]
        rows["gru"] = stored["gru"]
        rows["lock_sha256"] = signature
        shuffled_rows = held[["BlockId"]].copy()
        shuffled_rows["score"] = stored["shuffled"]
        shuffled_rows["order_hash"] = stored["order"].item()
        shuffled_rows["lock_hash"] = signature
    for path, frame in [(original, rows), (shuffled, shuffled_rows)]:
        if not path.exists():
            frame.to_csv(path, index=False, mode="x")
