"""Privacy settings domain."""

from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

from zapzap.core.config.settings.base import BaseSettings


class PrivacySettingsEvents(QObject):
    """Notify open accounts when a setting that applies live changes."""

    changed = pyqtSignal()


privacy_settings_events = PrivacySettingsEvents()


class PrivacySettings(BaseSettings):
    """Semantic access to privacy settings."""

    _WEBRTC_SHIELD = ("privacy/webrtc_shield", False)
    _STRICT_PROXY = ("privacy/strict_proxy", False)
    _BLOCK_TELEMETRY = ("privacy/block_telemetry", True)
    _CLEAN_LINKS = ("privacy/clean_links", True)
    _BLUR_MESSAGES = ("privacy/blur_messages", False)
    _BLUR_PHOTOS = ("privacy/blur_photos", False)
    _BLUR_NAMES = ("privacy/blur_names", False)
    _HIDE_PROMOTIONS = ("privacy/hide_promotions", True)

    def toggle_blur(self) -> None:
        """Turn every blur option off, or all of them on when none is."""
        blur = (self._BLUR_MESSAGES, self._BLUR_PHOTOS, self._BLUR_NAMES)
        enabled = not any(self._get_bool(setting) for setting in blur)
        for setting in blur:
            self._set_bool(setting, enabled)
        privacy_settings_events.changed.emit()

    def _set_live(self, setting, value: bool) -> None:
        self._set_bool(setting, value)
        privacy_settings_events.changed.emit()

    @property
    def webrtc_shield_enabled(self) -> bool:
        return self._get_bool(self._WEBRTC_SHIELD)

    @webrtc_shield_enabled.setter
    def webrtc_shield_enabled(self, value: bool) -> None:
        self._set_bool(self._WEBRTC_SHIELD, value)

    @property
    def strict_proxy_enabled(self) -> bool:
        """Whether explicit proxies should block non-proxied WebRTC UDP."""
        return self._get_bool(self._STRICT_PROXY)

    @strict_proxy_enabled.setter
    def strict_proxy_enabled(self, value: bool) -> None:
        self._set_bool(self._STRICT_PROXY, value)

    @property
    def block_telemetry_enabled(self) -> bool:
        """Whether WhatsApp Web's telemetry requests are cancelled."""
        return self._get_bool(self._BLOCK_TELEMETRY)

    @block_telemetry_enabled.setter
    def block_telemetry_enabled(self, value: bool) -> None:
        self._set_live(self._BLOCK_TELEMETRY, value)

    @property
    def clean_links_enabled(self) -> bool:
        """Whether links lose tracking parameters before opening."""
        return self._get_bool(self._CLEAN_LINKS)

    @clean_links_enabled.setter
    def clean_links_enabled(self, value: bool) -> None:
        self._set_live(self._CLEAN_LINKS, value)

    @property
    def blur_messages_enabled(self) -> bool:
        """Whether messages and previews stay blurred until hovered."""
        return self._get_bool(self._BLUR_MESSAGES)

    @blur_messages_enabled.setter
    def blur_messages_enabled(self, value: bool) -> None:
        self._set_live(self._BLUR_MESSAGES, value)

    @property
    def blur_photos_enabled(self) -> bool:
        """Whether photos and media stay blurred until hovered."""
        return self._get_bool(self._BLUR_PHOTOS)

    @blur_photos_enabled.setter
    def blur_photos_enabled(self, value: bool) -> None:
        self._set_live(self._BLUR_PHOTOS, value)

    @property
    def blur_names_enabled(self) -> bool:
        """Whether chat names stay blurred until hovered."""
        return self._get_bool(self._BLUR_NAMES)

    @blur_names_enabled.setter
    def blur_names_enabled(self, value: bool) -> None:
        self._set_live(self._BLUR_NAMES, value)

    @property
    def hide_promotions_enabled(self) -> bool:
        """Whether invitations to install WhatsApp's own app are hidden."""
        return self._get_bool(self._HIDE_PROMOTIONS)

    @hide_promotions_enabled.setter
    def hide_promotions_enabled(self, value: bool) -> None:
        self._set_live(self._HIDE_PROMOTIONS, value)
