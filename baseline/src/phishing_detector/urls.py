"""Strict URL parsing and offline registered-domain grouping."""
import ipaddress
import re
import idna
from urllib.parse import urlsplit, urlunsplit

import tldextract

_extract = tldextract.TLDExtract(
    suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True
)


def normalize_url(raw: str) -> str:
    if not isinstance(raw, str) or any(ord(c) < 32 or ord(c) == 127 for c in raw):
        raise ValueError('URL must be text without control characters')
    raw = raw.strip()
    if not raw or '\\' in raw or any(c.isspace() for c in raw):
        raise ValueError('URL must not contain whitespace or backslashes')
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in ('http', 'https') or not parts.hostname:
            raise ValueError('An explicit HTTP(S) URL and host are required')
        host = parts.hostname
        try:
            host = str(ipaddress.ip_address(host))
        except ValueError:
            if all(re.fullmatch(r'(?:[0-9]+|0[xX][0-9a-fA-F]+)', part) for part in host.rstrip('.').split('.')):
                raise ValueError('Noncanonical or invalid IP literal; use a standard IPv4 address')
            host = idna.encode(host, uts46=True).decode('ascii').lower().rstrip('.')
            labels = host.split('.')
            if len(host) > 253 or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in labels):
                raise ValueError('Invalid hostname')
        port = parts.port  # Validate before serialization.
        authority = f'[{host}]' if ':' in host else host
        if port is not None:
            authority += f':{port}'
        if '@' in parts.netloc:
            authority = parts.netloc.rsplit('@', 1)[0] + '@' + authority
        # HTTP(S) requests use the same root resource for an empty path and '/'.
        # Other trailing slashes can identify different resources and are preserved.
        path = '' if parts.path == '/' else parts.path
        return urlunsplit((parts.scheme.lower(), authority, path, parts.query, ''))
    except (UnicodeError, ValueError) as exc:
        raise ValueError(f'Invalid URL: {exc}') from exc


def domain_group(url: str) -> str:
    host = urlsplit(normalize_url(url)).hostname
    result = _extract(host)
    return result.top_domain_under_public_suffix or host
