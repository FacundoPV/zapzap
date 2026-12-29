"""Remove known tracking parameters from links opened outside ZapZap."""

from __future__ import annotations

import re

from PyQt6.QtCore import QUrl

_GLOBAL = re.compile(
    r"(?:utm_[a-z_]+|fbclid|gclid|gclsrc|dclid|gbraid|wbraid|msclkid|yclid"
    r"|twclid|ttclid|li_fat_id|igshid|igsh|mc_cid|mc_eid|_hsenc|_hsmi|mkt_tok"
    r"|vero_id|oly_anon_id|oly_enc_id)",
    re.IGNORECASE,
)
_BY_SITE = (
    (("youtube.com", "youtu.be"), frozenset({"si", "feature", "pp"})),
    (("spotify.com",), frozenset({"si"})),
    (("twitter.com", "x.com"), frozenset({"s", "t", "ref_src", "ref_url"})),
    (("tiktok.com",), frozenset({"_r", "_t", "is_from_webapp", "sender_device"})),
    (("reddit.com",), frozenset({"share_id", "rdt"})),
    (("facebook.com",), frozenset({"mibextid"})),
)
_QUERY_FORMAT = QUrl.ComponentFormattingOption.FullyEncoded


def host_matches(host: str, domain: str) -> bool:
    """Whether ``host`` is ``domain`` or one of its subdomains."""
    return host == domain or host.endswith("." + domain)


def clean_link(url: QUrl) -> QUrl:
    """Return ``url`` without tracking parameters, or ``url`` itself.

    Works on the encoded text: the parameters that stay keep their exact
    encoding, and a link without trackers is returned untouched.
    """
    if url.scheme().lower() not in ("http", "https") or not url.hasQuery():
        return url
    host = url.host().lower()
    names = set()
    for domains, site_names in _BY_SITE:
        if any(host_matches(host, domain) for domain in domains):
            names |= site_names

    parts = url.query(_QUERY_FORMAT).split("&")
    kept = [
        part
        for part in parts
        if (name := part.split("=", 1)[0]) not in names
        and not _GLOBAL.fullmatch(name)
    ]
    if len(kept) == len(parts):
        return url
    cleaned = QUrl(url)
    # None removes the "?" as well.
    cleaned.setQuery("&".join(kept) if kept else None)
    return cleaned
