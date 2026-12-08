"""Check URL scope and the independent domains supporting each URL shape."""
from __future__ import annotations

import ipaddress
import re
from typing import TYPE_CHECKING
from urllib.parse import SplitResult, urlsplit

from .urls import normalize_url

if TYPE_CHECKING:
    from .data import Record


CHAT_PATH = re.compile(r'/chat/(?i:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})/?')


def url_category(url: str) -> str:
    """Group normalized URLs by structure; a query takes precedence over a path."""
    return _category(urlsplit(normalize_url(url)))


def _category(parts: SplitResult) -> str:
    if parts.query:
        return 'query'
    return 'root' if parts.path in ('', '/') else 'path'


def _is_loopback_host(host: str) -> bool:
    if host == 'localhost' or host.endswith('.localhost'):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_loopback


def training_coverage(records: tuple[Record, ...]) -> dict:
    """Count independent domain groups from training records only.

    Callers must pass the training partition, never validation or test records.
    Record.group is the registered-domain grouping used to isolate partitions.
    """
    groups = {category: {'0': set(), '1': set()} for category in ('root', 'path', 'query')}
    for record in records:
        parts = urlsplit(normalize_url(record.url))
        label = str(record.label)
        groups[_category(parts)][label].add(record.group)
        if CHAT_PATH.fullmatch(parts.path):
            groups.setdefault('chat_uuid', {'0': set(), '1': set()})[label].add(record.group)
    return {
        category: {label: len(domains) for label, domains in labels.items()}
        for category, labels in groups.items()
    }


def unsupported_reason(url: str, coverage: dict, minimum_domains: int = 5) -> str | None:
    """Explain an out-of-scope host or insufficient training support for a URL shape."""
    parts = urlsplit(normalize_url(url))
    if _is_loopback_host(parts.hostname):
        return 'This local address points back to the device opening it. The checker evaluates public websites.'
    if CHAT_PATH.fullmatch(parts.path):
        # Older runs record only root/path/query counts. These cannot establish chat coverage.
        counts = coverage.get('chat_uuid', {})
        if min(counts.get('0', 0), counts.get('1', 0)) < minimum_domains:
            return ('This link contains a unique chat ID. The model has too few verified '
                    'training examples of this link format to assess it.')
    category = _category(parts)
    counts = coverage.get(category, {})
    legitimate = counts.get('0', 0)
    phishing = counts.get('1', 0)
    if legitimate < minimum_domains or phishing < minimum_domains:
        return (
            f'Insufficient training coverage for {category} URLs: '
            f'{legitimate} legitimate and {phishing} phishing independent domains; '
            f'at least {minimum_domains} per class are required.'
        )
    return None
