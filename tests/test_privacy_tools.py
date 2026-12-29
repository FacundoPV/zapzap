import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PyQt6.QtCore import QEventLoop, QTimer, QUrl
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile

from qt_test_case import QtTestCase
from zapzap.core.config.settings.privacy import (
    PrivacySettings,
    privacy_settings_events,
)
from zapzap.features.browser.whatsapp import commands
from zapzap.features.privacy import request_filter, stats
from zapzap.features.privacy.dashboard import PrivacyDashboard
from zapzap.features.privacy.link_cleaner import clean_link
from zapzap.features.privacy.request_filter import PrivacyRequestInterceptor
from zapzap.features.privacy.stats import PrivacyStats, classify


class CleanLinkTests(unittest.TestCase):

    def assertCleaned(self, link, expected):
        cleaned = clean_link(QUrl(link))
        self.assertEqual(
            cleaned.toString(QUrl.ComponentFormattingOption.FullyEncoded),
            expected,
        )

    def test_removes_trackers_and_keeps_the_rest(self):
        self.assertCleaned(
            "https://example.com/a?utm_source=x&id=7&fbclid=y#part",
            "https://example.com/a?id=7#part",
        )
        self.assertCleaned(
            "https://example.com/?gclid=1", "https://example.com/"
        )
        self.assertCleaned(
            "https://youtu.be/abc?si=xyz&t=30", "https://youtu.be/abc?t=30"
        )

    def test_keeps_the_encoding_of_what_stays(self):
        self.assertCleaned(
            "https://example.com/?q=C%23+a%26b%3D1&utm_medium=x",
            "https://example.com/?q=C%23+a%26b%3D1",
        )

    def test_leaves_other_links_untouched(self):
        for link in (
            "https://example.com/?si=1&s=2&t=3",
            "https://notyoutube.com/?si=1",
            "https://example.com/?q=a%20b&&x",
            "mailto:a@example.com?subject=x&utm_source=y",
        ):
            with self.subTest(link=link):
                url = QUrl(link)
                self.assertIs(clean_link(url), url)


class ClassifyTests(unittest.TestCase):

    def test_only_telemetry_is_classified(self):
        for host, path, expected in (
            ("crashlogs.whatsapp.net", "/x", stats.CRASH_REPORTS),
            ("dit.whatsapp.net", "/", stats.TELEMETRY),
            ("privatestats.whatsapp.net", "/", stats.TELEMETRY),
            ("web.whatsapp.com", "/wam", stats.USAGE_LOGS),
            ("web.whatsapp.com", "/ajax/bz", stats.USAGE_LOGS),
            ("web.whatsapp.com", "/", None),
            ("web.whatsapp.com", "/wampum", None),
            ("web.whatsapp.com", "/ws/chat", None),
            ("mmg.whatsapp.net", "/wam", None),
            ("media.cdn.whatsapp.net", "/v/t62", None),
            ("dit.whatsapp.net.example.com", "/", None),
        ):
            with self.subTest(host=host, path=path):
                self.assertEqual(classify(host, path), expected)


class ServiceNameTests(unittest.TestCase):

    def test_names_never_carry_identifiers(self):
        for host, path, expected in (
            ("web.whatsapp.com", "/", "web.whatsapp.com"),
            ("web.whatsapp.com", "/ajax/route/x", "web.whatsapp.com/ajax/route"),
            ("web.whatsapp.com", "/send/34600111222", "web.whatsapp.com/send/…"),
            ("pps.whatsapp.net", "/v/t61.24694-24/1_n.jpg",
             "pps.whatsapp.net/v/…"),
            ("static.whatsapp.net", "/rsrc.php/v4/y",
             "static.whatsapp.net/rsrc.php/…"),
            ("media-mad1-1.cdn.whatsapp.net", "/o1/v/t62",
             "*.cdn.whatsapp.net"),
        ):
            with self.subTest(host=host, path=path):
                self.assertEqual(stats.service_name(host, path), expected)


class ToggleBlurTests(unittest.TestCase):

    def test_all_off_when_any_is_on_and_all_on_otherwise(self):
        settings = PrivacySettings()
        values = {}
        with patch.object(
            settings, "_get_bool", side_effect=lambda s: values.get(s, False)
        ), patch.object(settings, "_set_bool", side_effect=values.__setitem__):
            settings.toggle_blur()
            self.assertEqual(list(values.values()), [True] * 3)
            values[settings._BLUR_NAMES] = False
            settings.toggle_blur()
            self.assertEqual(list(values.values()), [False] * 3)


class FakeInfo:

    def __init__(self, url):
        self._url = QUrl(url)
        self.blocked = False

    def requestUrl(self):
        return self._url

    def block(self, value):
        self.blocked = value


class PrivacyToolsQtTests(QtTestCase):

    def _interceptor(self, blocking):
        with patch.object(
            request_filter,
            "PrivacySettings",
            return_value=SimpleNamespace(block_telemetry_enabled=blocking),
        ):
            return PrivacyRequestInterceptor(stats=PrivacyStats())

    def test_blocks_telemetry_and_counts(self):
        interceptor = self._interceptor(True)
        telemetry = FakeInfo("https://dit.whatsapp.net/deidentified")
        chat = FakeInfo("https://web.whatsapp.com/")
        other = FakeInfo("https://example.com/a?private=1")
        for info in (telemetry, chat, other):
            interceptor.interceptRequest(info)
        self.assertTrue(telemetry.blocked)
        self.assertFalse(chat.blocked)
        self.assertFalse(other.blocked)
        self.assertEqual(sum(interceptor._stats.blocked.values()), 1)
        self.assertEqual(dict(interceptor._stats.other_hosts),
                         {"example.com": 1})
        self.assertEqual(dict(interceptor._stats.services),
                         {"web.whatsapp.com": 1})

    def test_only_counts_while_disabled(self):
        interceptor = self._interceptor(False)
        info = FakeInfo("https://dit.whatsapp.net/")
        interceptor.interceptRequest(info)
        self.assertFalse(info.blocked)
        self.assertEqual(sum(interceptor._stats.allowed.values()), 1)

    def test_an_error_never_leaves_the_virtual(self):
        interceptor = self._interceptor(True)
        with self.assertLogs(request_filter.logger, "ERROR"):
            interceptor.interceptRequest(object())

    def test_changing_the_setting_applies_live(self):
        with patch.object(PrivacySettings, "_get_bool", return_value=True):
            interceptor = PrivacyRequestInterceptor(stats=PrivacyStats())
        with patch.object(PrivacySettings, "_get_bool", return_value=False):
            privacy_settings_events.changed.emit()
        info = FakeInfo("https://dit.whatsapp.net/")
        interceptor.interceptRequest(info)
        self.assertFalse(info.blocked)

    def test_dashboard_shows_the_counters(self):
        counters = PrivacyStats()
        counters.blocked[stats.TELEMETRY] = 3
        counters.record_contact("example.com", "/a")
        counters.record_contact("web.whatsapp.com", "/ajax/route")
        dialog = PrivacyDashboard(stats=counters)
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.requests.item(0, 1).text(), "3")
        self.assertEqual(dialog.hosts.rowCount(), 1)
        self.assertEqual(dialog.hosts.item(0, 0).text(), "example.com")
        self.assertEqual(dialog.services.item(0, 0).text(),
                         "web.whatsapp.com/ajax/route")
        text = dialog.as_text()
        self.assertIn("example.com\t1", text)
        self.assertIn("web.whatsapp.com/ajax/route\t1", text)

    def test_blur_applies_and_goes_away(self):
        profile = QWebEngineProfile(self.app)
        page = QWebEnginePage(profile, profile)
        self.addCleanup(profile.deleteLater)
        self._wait(page.loadFinished, lambda: page.setHtml("""
            <div id="side"><div data-testid="cell-frame-container">
              <div id="avatar"><img id="photo"></div>
              <div><div id="first"><div id="name"
                data-testid="cell-frame-title">Ana</div>
                <div id="date">Monday</div></div>
                <div id="preview">hola<img id="emoji" data-plain-text="x">
                </div></div>
            </div><div data-testid="cell-frame-container">
              <div id="initial">M</div>
              <div><div data-testid="cell-frame-title">Marta</div></div>
            </div><div data-testid="message-yourself-row">
              <div id="own">Yo<img></div></div></div>
            <div id="archived"><div data-testid="cell-frame-container">
              <div id="aavatar">G</div>
              <div><span id="community">Barrio</span>
                <div><div id="aname" data-testid="cell-frame-title">General
                </div></div><div id="apreview">hola</div></div>
            </div></div>
            <div data-testid="calls-drawer"><div data-testid="list-item-0">
              Recent</div><div data-testid="list-item-1"><div id="call">Ana
              <div data-testid="cell-frame-secondary">Missed</div></div></div>
            </div>
            <div data-testid="status-row-cell"><div id="status">Ana</div></div>
            <div data-testid="drawer-right"><img id="shared">
              <div data-testid="chat-info-drawer"><header id="ititle">Info
              </header><section><div id="icard"><svg></svg><a href="#">a@b.c
              </a></div><div id="iblock"><div role="button">Block Ana</div>
              </div></section></div></div>
            <div id="main"><header>
              <div id="havatar"><img id="hphoto"></div>
              <div role="button"><div><span id="hname" dir="auto">Grupo</span>
                </div><div id="members"><span>Ana, Luis</span></div></div>
              <div id="actions"><button id="call">x</button></div></header>
              <div><span id="day">Today</span></div>
              <footer><span id="hint">Type</span></footer>
              <p contenteditable><span id="draft">Hi</span></p>
              <div><img id="sender"><div data-id="1" id="msg">
                <img id="pic"></div></div></div>
        """))
        expected = {
            "messages": {"own", "msg", "preview", "apreview", "status",
                         "date", "day"},
            "photos": {"own", "avatar", "photo", "initial", "havatar",
                       "hphoto", "sender", "pic", "aavatar", "community",
                       "call", "status", "icard", "iblock", "shared"},
            "names": {"own", "name", "initial", "hname", "members",
                      "aavatar", "community", "aname", "call", "status",
                      "icard", "iblock"},
        }
        off = dict.fromkeys(expected, False)
        for part, ids in expected.items():
            with self.subTest(part=part):
                page.runJavaScript(commands.privacy_blur(**{**off, part: True}))
                self.assertEqual(self._blurred(page), ids)
        page.runJavaScript(commands.privacy_blur(**off))
        self.assertEqual(self._blurred(page), set())

    def test_promotions_hide_and_come_back(self):
        profile = QWebEngineProfile(self.app)
        page = QWebEnginePage(profile, profile)
        self.addCleanup(profile.deleteLater)
        self._wait(page.loadFinished, lambda: page.setHtml("""
            <div id="side"><div id="notice" role="button">Notice</div>
              <div id="pane-side">Chats</div>
              <div id="promo" role="button">Get the app</div></div>
            <section data-testid="intro-panel">
              <div id="card" data-testid="intro_panel_v2_title_card">App</div>
              <div id="actions">Add contact</div></section>
        """))
        page.runJavaScript(commands.hide_promotions(True))
        self.assertEqual(self._ids(page, "display === 'none'"),
                         {"promo", "card"})
        page.runJavaScript(commands.hide_promotions(False))
        self.assertEqual(self._ids(page, "display === 'none'"), set())

    def _blurred(self, page):
        return self._ids(page, "filter !== 'none'")

    def _ids(self, page, condition):
        result = []
        loop = QEventLoop()
        page.runJavaScript(
            "JSON.stringify([...document.querySelectorAll('body [id]')]"
            f".filter(e => getComputedStyle(e).{condition})"
            ".map(e => e.id))",
            lambda value: (result.append(value), loop.quit()),
        )
        QTimer.singleShot(10000, loop.quit)
        loop.exec()
        return set(json.loads(result[0]))

    @staticmethod
    def _wait(signal, start):
        loop = QEventLoop()
        signal.connect(loop.quit)
        QTimer.singleShot(10000, loop.quit)
        start()
        loop.exec()


if __name__ == "__main__":
    unittest.main()
