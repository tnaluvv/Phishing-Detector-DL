"""Score an offline CSV using the frozen Task 2 CNN or Task 4 GRU."""
import argparse
import csv
import hashlib
import json
import math
import re
from itertools import batched
from pathlib import Path
from tempfile import NamedTemporaryFile

MODELS = Path(__file__).resolve().parent / "models"


def parse_events(text):
    """Accept space-separated IDs and the bracketed Loghub representation."""
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1].strip()
    fields = text.split(",") if "," in text else text.split()
    ids = []
    for field in fields:
        event = field.strip()
        if len(event) >= 2 and event[0] in ("'", '"') and event[-1] == event[0]:
            event = event[1:-1]
        if not re.fullmatch(r"E[0-9]+", event):
            raise ValueError("expected event IDs such as E5 E22 E5")
        ids.append(event)
    if not ids:
        raise ValueError("empty event sequence")
    return " ".join(ids)


def load_detector(column):
    import torch

    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    if column == "url":
        from url_cnn import CharCNN, encode, logits
        path = MODELS / "cnn.pt"
        config = json.loads((MODELS / "url_thresholds.json").read_text())["cnn"]
        threshold, expected = config["threshold"], config["sha256"]
        model_type = CharCNN
    else:
        from hdfs_gru import BlockGRU, encode_events, batch_logits
        path = MODELS / "gru.pt"
        config = json.loads((MODELS / "hdfs_thresholds.json").read_text())
        threshold, expected = config["points"]["gru"]["threshold"], config["gru_sha256"]
        model_type = BlockGRU

    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"{path.name} does not match the saved threshold file")
    if not 0 <= threshold <= 1:
        raise ValueError("invalid threshold")
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    vocab, limit = checkpoint["vocab"], checkpoint["length"]
    model = model_type(len(vocab) + 2)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()

    def score(values):
        if column == "url":
            return logits(model, encode(values, vocab, limit)).sigmoid().tolist()
        sequences = encode_events(values, vocab, limit)
        return batch_logits(model, sequences).double().sigmoid().tolist()

    return score, threshold


def predict_file(source, destination, *, overwrite=False):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve() or (
        destination.exists() and source.samefile(destination)
    ):
        raise ValueError("choose an output file different from the input")
    if destination.suffix.lower() != ".csv":
        raise ValueError("output must be a .csv file")
    if destination.exists() and not overwrite:
        raise FileExistsError(f"{destination} exists. Choose a new file or use --overwrite")

    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        names = [name.strip().lower() for name in header]
        candidates = set(names) & {"url", "events"}
        if len(candidates) != 1 or len(names) != len(set(names)) or "" in names:
            raise ValueError("use unique column names and exactly one of url or events")
        if {"score", "alert"} & set(names):
            raise ValueError("input already contains score or alert")
        column = candidates.pop()
        index = names.index(column)

        def records():
            for row in reader:
                if not row:
                    continue
                try:
                    if len(row) != len(header):
                        raise ValueError("incorrect column count, quote fields containing commas")
                    text = row[index]
                    if not text.strip():
                        raise ValueError(f"empty {column}")
                    yield row, parse_events(text) if column == "events" else text
                except ValueError as exc:
                    raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc

        destination.parent.mkdir(parents=True, exist_ok=True)
        total = alerts = 0
        tmp = NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                dir=destination.parent, delete=False)
        try:
            with tmp:
                writer = csv.writer(tmp)
                writer.writerow(header + ["score", "alert"])
                for batch in batched(records(), 256):
                    if total == 0:
                        score, threshold = load_detector(column)
                    values = [value for _, value in batch]
                    for (row, _), value in zip(batch, score(values), strict=True):
                        if not math.isfinite(value) or not 0 <= value <= 1:
                            raise ValueError("invalid model score")
                        alert = int(value >= threshold)
                        writer.writerow(row + [value, alert])
                        alerts += alert
                        total += 1
                if not total:
                    raise ValueError("CSV has no data rows")
            Path(tmp.name).replace(destination)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    return column, threshold, total, alerts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 CSV with url or events")
    parser.add_argument("output", type=Path, help="new CSV file")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing output CSV")
    args = parser.parse_args()
    try:
        column, threshold, total, alerts = predict_file(args.input, args.output,
                                                      overwrite=args.overwrite)
    except (OSError, ValueError, csv.Error, KeyError, RuntimeError, ImportError) as exc:
        parser.error(str(exc))
    model = "CNN" if column == "url" else "GRU"
    print(f"{model} | {total} rows | threshold {threshold:.9f} | {alerts} alerts")
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
