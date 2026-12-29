"""Block WhatsApp Web's telemetry requests and count what pages contact."""

from __future__ import annotations

import logging

from PyQt6.QtWebEngineCore import QWebEngineUrlRequestInterceptor

from zapzap.core.config.settings.privacy import (
    PrivacySettings,
    privacy_settings_events,
)
from zapzap.features.privacy.stats import (
    PrivacyStats,
    classify,
    privacy_stats,
)

logger = logging.getLogger(__name__)


class PrivacyRequestInterceptor(QWebEngineUrlRequestInterceptor):
    """Cancel telemetry while the setting is on; count it either way."""

    def __init__(self, parent=None, stats: PrivacyStats = privacy_stats):
        super().__init__(parent)
        self._stats = stats
        self._refresh()
        privacy_settings_events.changed.connect(self._refresh)

    def _refresh(self) -> None:
        # Read once: interceptRequest runs for every single request.
        self._block = PrivacySettings().block_telemetry_enabled

    def interceptRequest(self, info) -> None:
        # An exception leaving a virtual called from C++ aborts the process.
        try:
            url = info.requestUrl()
            if url.scheme() not in ("http", "https", "ws", "wss"):
                return
            host = url.host().lower()
            category = classify(host, url.path())
            if category is None:
                self._stats.record_contact(host, url.path())
            elif self._block:
                info.block(True)
                self._stats.blocked[category] += 1
            else:
                self._stats.allowed[category] += 1
        except Exception:
            logger.exception("The privacy filter could not inspect a request")
