"""Dialog with what the privacy tools did since ZapZap started."""

from __future__ import annotations

from gettext import gettext as _

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from zapzap.core.config.settings.privacy import PrivacySettings
from zapzap.features.privacy.stats import (
    CATEGORIES,
    CRASH_REPORTS,
    TELEMETRY,
    USAGE_LOGS,
    PrivacyStats,
    privacy_stats,
)
from zapzap.ui.primitives import Button, Label


class PrivacyDashboard(QDialog):
    """Live, read-only view of the counters. Nothing here is stored or sent."""

    REFRESH_MS = 1000

    def __init__(self, parent=None, stats: PrivacyStats = privacy_stats):
        super().__init__(parent)
        self._stats = stats
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(_("Privacy dashboard"))
        self.resize(520, 520)

        self.status = Label("", "row_title", self)
        self.status.setWordWrap(True)
        self.requests = self._table(
            (_("Request"), _("Blocked requests"), _("Allowed")), len(CATEGORIES)
        )
        self.requests.setAccessibleName(_("Telemetry requests"))
        labels = {
            TELEMETRY: _("Telemetry"),
            USAGE_LOGS: _("Usage logs"),
            CRASH_REPORTS: _("Crash reports"),
        }
        for row, category in enumerate(CATEGORIES):
            self._set(self.requests, row, 0, labels[category])
        self.hosts_title = Label(
            _("Contacted sites that are not WhatsApp"), "row_title", self
        )
        self.hosts = self._table((_("Site"), _("Requests")), 0)
        self.hosts.setAccessibleName(self.hosts_title.text())
        self.links = Label("", "row_description", self)
        note = Label(
            _(
                "Counted since ZapZap started. Nothing is saved or sent. "
                "WhatsApp also reports usage inside its encrypted "
                "connection, which cannot be blocked or counted here."
            ),
            "row_description",
            self,
        )
        note.setWordWrap(True)
        close = Button(_("Close"), parent=self)
        close.clicked.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        for widget in (
            self.status, self.requests, self.hosts_title, self.hosts,
            self.links, note,
        ):
            layout.addWidget(widget)
        layout.setStretchFactor(self.hosts, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(self.REFRESH_MS)
        self.refresh()
        self.requests.setFixedHeight(
            self.requests.horizontalHeader().sizeHint().height()
            + sum(
                self.requests.rowHeight(row)
                for row in range(self.requests.rowCount())
            )
            + 2 * self.requests.frameWidth()
        )

    def _table(self, headers, rows):
        table = QTableWidget(rows, len(headers), self)
        table.setHorizontalHeaderLabels(headers)
        table.verticalHeader().hide()
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        header = table.horizontalHeader()
        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        return table

    @staticmethod
    def _set(table, row, column, value):
        text = str(value)
        item = table.item(row, column)
        if item is None:
            item = QTableWidgetItem()
            if column:
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight
                    | Qt.AlignmentFlag.AlignVCenter
                )
            table.setItem(row, column, item)
        if item.text() != text:
            item.setText(text)

    def refresh(self):
        stats = self._stats
        blocked = sum(stats.blocked.values())
        if PrivacySettings().block_telemetry_enabled:
            status = _("Telemetry blocking is on. Blocked requests: {count}")
        else:
            status = _("Telemetry blocking is off. Blocked requests: {count}")
        self.status.setText(status.format(count=blocked))
        for row, category in enumerate(CATEGORIES):
            self._set(self.requests, row, 1, stats.blocked[category])
            self._set(self.requests, row, 2, stats.allowed[category])
        hosts = stats.other_hosts.most_common()
        self.hosts.setRowCount(len(hosts))
        for row, (host, count) in enumerate(hosts):
            self._set(self.hosts, row, 0, host)
            self._set(self.hosts, row, 1, count)
        self.links.setText(
            _("Links cleaned: {count}").format(count=stats.cleaned_links)
        )
