"""Dialog with what the privacy tools did since ZapZap started."""

from __future__ import annotations

from gettext import gettext as _

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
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
        self.resize(560, 680)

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
        self.services_title = Label(
            _("WhatsApp services in use"), "row_title", self
        )
        self.services = self._table((_("Service"), _("Requests")), 0)
        self.services.setAccessibleName(self.services_title.text())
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
        self.copy_button = Button(_("Copy list"), parent=self)
        self.copy_button.clicked.connect(
            lambda: QApplication.clipboard().setText(self.as_text())
        )
        close = Button(_("Close"), parent=self)
        close.clicked.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        for widget in (
            self.status, self.requests, self.hosts_title, self.hosts,
            self.services_title, self.services, self.links, note,
        ):
            layout.addWidget(widget)
        layout.setStretchFactor(self.hosts, 1)
        layout.setStretchFactor(self.services, 2)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.copy_button)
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

    @staticmethod
    def _rows(table):
        return [
            "\t".join(
                table.item(row, column).text()
                for column in range(table.columnCount())
            )
            for row in range(table.rowCount())
        ]

    def as_text(self) -> str:
        """Everything the dialog shows, ready to paste in a report."""
        lines = [self.status.text(), *self._rows(self.requests)]
        for title, table in (
            (self.hosts_title, self.hosts),
            (self.services_title, self.services),
        ):
            lines += ["", title.text(), *self._rows(table)]
        return "\n".join([*lines, "", self.links.text()])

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
        for table, counter in (
            (self.hosts, stats.other_hosts),
            (self.services, stats.services),
        ):
            entries = counter.most_common()
            table.setRowCount(len(entries))
            for row, (name, count) in enumerate(entries):
                self._set(table, row, 0, name)
                self._set(table, row, 1, count)
        self.links.setText(
            _("Links cleaned: {count}").format(count=stats.cleaned_links)
        )
