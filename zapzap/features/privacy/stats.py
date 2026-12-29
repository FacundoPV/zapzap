"""Which requests are telemetry, and the counters behind the dashboard.

Kept apart from the filter so that Settings does not load Qt WebEngine. The
counters live in memory only and store host names, not full addresses.
"""

from __future__ import annotations

from collections import Counter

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
_MAX_OTHER_HOSTS = 200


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


class PrivacyStats:
    """What the filter saw since ZapZap started, for every account."""

    def __init__(self):
        self.blocked = Counter()
        self.allowed = Counter()
        self.other_hosts = Counter()
        self.cleaned_links = 0

    def record_other_host(self, host: str) -> None:
        if not host or any(host_matches(host, d) for d in _WHATSAPP_DOMAINS):
            return
        if host in self.other_hosts or len(self.other_hosts) < _MAX_OTHER_HOSTS:
            self.other_hosts[host] += 1


privacy_stats = PrivacyStats()
