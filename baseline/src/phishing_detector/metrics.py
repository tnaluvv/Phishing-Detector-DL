"""Feature matrices and binary classification metrics (positive = phishing)."""
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from .features import extract_features


def matrix(records):
    return [list(extract_features(record.url).values()) for record in records]


def scores(labels, predictions) -> dict:
    precision, recall, f1, _ = precision_recall_fscore_support(labels, predictions, average='binary', zero_division=0)
    return {'precision': float(precision), 'recall': float(recall), 'f1': float(f1),
            'accuracy': float(accuracy_score(labels, predictions)), 'label_order': [0, 1],
            'confusion_matrix': confusion_matrix(labels, predictions, labels=[0, 1]).tolist(),
            'support': {str(label): sum(int(x == label) for x in labels) for label in (0, 1)},
            'n_records': len(labels)}
