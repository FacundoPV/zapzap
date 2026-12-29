"""Which requests are telemetry, and the counters behind the dashboard.

Kept apart from the filter so that Settings does not load Qt WebEngine. The
counters live in memory only. They store host names and, for WhatsApp's own
services, the plain words at the start of the path; never full addresses.
"""

from __future__ import annotations

from collections import Counter
import re

from zapzap.features.privacy.link_cleaner import host_matches

CRASH_REPORTS = "crash_reports"
TELEMETRY = "telemetry"
USAGE_LOGS = "usage_logs"
CATEGORIES = (TELEMETRY, USAGE_LOGS, CRASH_REPORTS)

_TELEMETRY_HOSTS = {
    "crashlogs.whatsapp.net": CRASH_REPORTS,
    "dit.whatsapp.net": TELEMETRY,
    "privatestats.whatsapp.net": TELEMETRY,
}
_WEB_HOST = "web.whatsapp.com"
_USAGE_LOG_PATHS = ("/wam", "/ajax/bz")
_WHATSAPP_DOMAINS = ("whatsapp.com", "whatsapp.net")
_MAX_ENTRIES = 200
_MEDIA_DOMAINS = ("cdn.whatsapp.net", "fna.whatsapp.net")
# Identifiers, phone numbers and tokens carry digits or capitals.
_PLAIN_WORD = re.compile(r"[a-z][a-z_-]{0,39}(?:\.php)?")


def classify(host: str, path: str) -> str | None:
    """Return the telemetry category of a request, or None for the rest."""
    host = host.lower()
    category = _TELEMETRY_HOSTS.get(host)
    if category is None and host == _WEB_HOST:
        if any(
            path == prefix or path.startswith(prefix + "/")
            for prefix in _USAGE_LOG_PATHS
        ):
            category = USAGE_LOGS
    return category


def service_name(host: str, path: str) -> str:
    """Name a WhatsApp service without anything that identifies a user."""
    for domain in _MEDIA_DOMAINS:
        if host_matches(host, domain):
            return f"*.{domain}"
    name = host
    for part in [part for part in path.split("/") if part][:2]:
        if not _PLAIN_WORD.fullmatch(part):
            return f"{name}/…"
        name += f"/{part}"
    return name


class PrivacyStats:
    """What the filter saw since ZapZap started, for every account."""

    def __init__(self):
        self.blocked = Counter()
        self.allowed = Counter()
        self.other_hosts = Counter()
        self.services = Counter()
        self.cleaned_links = 0

    def record_contact(self, host: str, path: str) -> None:
        """Count a request that is not known telemetry and went through."""
        if not host:
            return
        if any(host_matches(host, domain) for domain in _WHATSAPP_DOMAINS):
            self._count(self.services, service_name(host, path))
        else:
            self._count(self.other_hosts, host)

    @staticmethod
    def _count(counter: Counter, name: str) -> None:
        if name in counter or len(counter) < _MAX_ENTRIES:
            counter[name] += 1


privacy_stats = PrivacyStats()
