"""JavaScript that ZapZap runs in an already loaded WhatsApp Web document.

Each function returns source for ``QWebEnginePage.runJavaScript``. Nothing
here touches Qt, so the exact text sent to the page can be tested without a
WebEngine. Values that come from outside are embedded with ``json.dumps`` so
they cannot break out of the string or object literal they go into.
"""

from __future__ import annotations

import json
import re

_DIGITS = re.compile(r"\d")


def unread_count_from_title(title: str) -> int:
    """Read the unread counter WhatsApp Web puts in the title, e.g. ``(3)``."""
    digits = "".join(_DIGITS.findall(title or ""))
    return int(digits) if digits else 0


def close_conversation() -> str:
    """Press Escape in the page, which closes the open conversation."""
    return """document.dispatchEvent(new KeyboardEvent("keydown", {'key': 'Escape'}));"""


def new_chat() -> str:
    """Press WhatsApp Web's own Ctrl+Alt+N shortcut."""
    return """
            var event = new KeyboardEvent('keydown', {
                key: 'n', code: 'KeyN', ctrlKey: true, altKey: true,
                bubbles: true, cancelable: true
            });
            document.dispatchEvent(event);
        """


def toast(message: str, duration_ms: int, font_size: str) -> str:
    """Show a transient, accessible status message above the page."""
    return f"""
        (function() {{
            var toast = document.createElement('div');
            toast.setAttribute('role', 'status');
            toast.style.position = 'fixed';
            toast.style.bottom = '20px';
            toast.style.left = '50%';
            toast.style.transform = 'translateX(-50%)';
            toast.style.padding = '10px 20px';
            toast.style.backgroundColor = '#333';
            toast.style.color = '#fff';
            toast.style.borderRadius = '5px';
            toast.style.fontSize = '{font_size}';
            toast.style.zIndex = '9999';
            toast.style.boxShadow = '0 2px 10px rgba(0, 0, 0, 0.1)';
            toast.innerText = {json.dumps(message)};

            document.body.appendChild(toast);

            // Remove o toast após o tempo especificado
            setTimeout(function() {{
                toast.remove();
            }}, {int(duration_ms)});
        }})();
        """


def apply_color_scheme(color_scheme: str) -> str:
    """Ask the theme controller to apply ``light`` or ``dark``.

    The script evaluates to ``None`` while the controller is not ready,
    ``False`` when it failed and the controller's result otherwise.
    """
    scheme = json.dumps(color_scheme)
    return f"""
            (() => {{
                try {{
                    if (typeof _zapZapWAWebThemeController === 'undefined') {{
                        // Injection is still pending.
                        return null;
                    }}

                    if (
                        typeof _zapZapWAWebThemeController.has_failed !== 'function' ||
                        typeof _zapZapWAWebThemeController.is_ready !== 'function' ||
                        typeof _zapZapWAWebThemeController.applyZapZapColorSchemeToWAWeb !== 'function' ||
                        _zapZapWAWebThemeController.has_failed()
                    ) {{
                        // Controller is unavailable or failed.
                        return false;
                    }}

                    if (!_zapZapWAWebThemeController.is_ready()) {{
                        // Controller is still initializing.
                        return null;
                    }}

                    _zapZapWAWebThemeController.currentColorScheme = {scheme};
                    return _zapZapWAWebThemeController.applyZapZapColorSchemeToWAWeb();
                }} catch (e) {{
                    console.error("[ZapZap WAWeb Theme Controller]", e);
                    return false;
                }}
            }})()
        """


def force_light_theme_storage() -> str:
    """Store WhatsApp Web's light theme, which ForceDarkMode expects."""
    return '''(() => {
                    localStorage["theme"] = JSON.stringify("light");
                    localStorage["system-theme-mode"] = JSON.stringify(false);
                })()'''


def set_notification_sound_suppressed(suppressed: bool) -> str:
    return (
        "window.__zapzapNotificationSound?.setSuppressed("
        + ("true" if suppressed else "false") + ")"
    )


def notification_sound_initial_state(suppressed: bool) -> str:
    """Prefix for the tone guard so each new document starts in the right state."""
    return (
        "window.__zapzapNotificationSoundInitial = "
        + ("true" if suppressed else "false") + ";\n"
    )


def set_pdf_click_mode(mode: str) -> str:
    return "window.__zapzapPdfClicks?.setMode(" + json.dumps(mode) + ")"


def set_quick_accounts_state(visible: bool, other_unread: bool) -> str:
    state = json.dumps([bool(visible), bool(other_unread)])
    return (
        "window._zapZapQuickAccountsController && "
        f"window._zapZapQuickAccountsController.setState(...{state});"
    )


# Destinations of WhatsApp Web's own navigation column, by stable ID. The
# order is the order of the single-column sidebar and its "More" menu.
NATIVE_DESTINATIONS = (
    "chats",
    "calls",
    "status",
    "communities",
    "channels",
    "meta_ai",
    "media",
    "settings",
    "profile",
)
# The native column is hidden only when all of these were found. Meta AI and
# Media exist only in some regions and builds, so they are optional.
REQUIRED_NATIVE_DESTINATIONS = (
    "chats",
    "calls",
    "status",
    "communities",
    "channels",
    "settings",
    "profile",
)
_MAX_BADGE = 9999


def native_navigation_state(raw) -> dict:
    """Validate the state ``native_navigation.js`` reports.

    Anything unexpected turns into "not available", which keeps WhatsApp's
    own column on screen and the sidebar in its fallback layout.
    """
    state = {
        "available": False,
        "found": (),
        "active": None,
        "counts": {},
    }
    try:
        data = json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return state
    found = data.get("found")
    found = tuple(
        destination for destination in NATIVE_DESTINATIONS
        if isinstance(found, list) and destination in found
    )
    counts = {}
    raw_counts = data.get("counts")
    if isinstance(raw_counts, dict):
        for destination in found:
            value = raw_counts.get(destination)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                counts[destination] = min(value, _MAX_BADGE)
    active = data.get("active")
    state.update(
        available=(
            data.get("available") is True
            and all(item in found for item in REQUIRED_NATIVE_DESTINATIONS)
        ),
        found=found,
        active=active if active in found else None,
        counts=counts,
    )
    return state


def native_navigation_placeholders(enabled: bool) -> dict:
    """Values baked into ``native_navigation.js`` when it is registered."""
    return {
        "{enabled}": json.dumps(bool(enabled)),
        "{required}": json.dumps(list(REQUIRED_NATIVE_DESTINATIONS)),
    }


def set_native_navigation_enabled(enabled: bool) -> str:
    """Start or stop the native navigation controller in the loaded page."""
    return (
        "window._zapZapNativeNavigation && "
        f"window._zapZapNativeNavigation.setEnabled({json.dumps(bool(enabled))});"
    )


def open_native_destination(destination: str) -> str:
    """Click one of WhatsApp's own navigation items, by stable ID."""
    if destination not in NATIVE_DESTINATIONS:
        raise ValueError(f"Unknown WhatsApp destination: {destination!r}")
    return (
        "window._zapZapNativeNavigation ? "
        f"window._zapZapNativeNavigation.open({json.dumps(destination)}) : false;"
    )


def destroy_resizable_chat_list() -> str:
    return (
        "window._zapZapResizableChatList && "
        "window._zapZapResizableChatList.destroy();"
    )


def compact_chat_list() -> str:
    return (
        "window._zapZapResizableChatList && "
        "window._zapZapResizableChatList.compact();"
    )


def normalize_plain_text(text: str) -> str:
    """Preserve sheet rows, including blank rows, across line endings."""
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\u2029", "\n")


def plain_text_paste(text: str) -> str:
    """Insert text into the editor that owns the current DOM selection.

    Evaluates to ``True`` when the text was inserted.
    """
    payload = json.dumps(text)
    return f"""
(() => {{
    const text = {payload};
    const active = document.activeElement;
    const selection = window.getSelection();

    const editableAncestor = (node) => {{
        let element = node;
        if (element && element.nodeType !== Node.ELEMENT_NODE) {{
            element = element.parentElement;
        }}
        while (element && element !== document.documentElement) {{
            if (element.isContentEditable) return element;
            element = element.parentElement;
        }}
        return null;
    }};

    const tag = active ? active.tagName : "";
    const inputType = String((active && active.type) || "text").toLowerCase();
    const textInput = active && (
        tag === "TEXTAREA"
        || (
            tag === "INPUT"
            && !["button", "checkbox", "file", "hidden", "image", "radio",
                 "reset", "submit"].includes(inputType)
        )
    );

    if (textInput) {{
        try {{
            active.focus({{preventScroll: true}});
        }} catch (_error) {{
            active.focus();
        }}
        const start = active.selectionStart ?? active.value.length;
        const end = active.selectionEnd ?? start;
        active.setRangeText(text, start, end, "end");
        active.dispatchEvent(new InputEvent("input", {{
            bubbles: true,
            inputType: "insertText",
            data: text,
        }}));
        return true;
    }}

    const editor = (
        (active && active.isContentEditable ? active : null)
        || editableAncestor(selection && selection.anchorNode)
        || editableAncestor(selection && selection.focusNode)
    );
    if (!editor) return false;

    let range = null;
    if (selection && selection.rangeCount > 0) {{
        const candidate = selection.getRangeAt(0).cloneRange();
        const container = candidate.commonAncestorContainer;
        const containerElement = (
            container.nodeType === Node.ELEMENT_NODE
                ? container
                : container.parentElement
        );
        if (
            containerElement
            && (containerElement === editor || editor.contains(containerElement))
        ) {{
            range = candidate;
        }}
    }}

    try {{
        editor.focus({{preventScroll: true}});
    }} catch (_error) {{
        editor.focus();
    }}

    if (!selection) return false;
    selection.removeAllRanges();
    if (!range) {{
        range = document.createRange();
        range.selectNodeContents(editor);
        range.collapse(false);
    }}
    selection.addRange(range);

    // WhatsApp's composer uses a controlled (Lexical) editor. Dispatch a
    // plain-text paste to its own handler first, so its internal state
    // receives true paragraph breaks. A synthetic paste has no browser
    // default action, so only count it as handled if a listener cancels it.
    try {{
        if (editor.hasAttribute("data-lexical-editor")) {{
            const pasteData = new DataTransfer();
            pasteData.setData("text/plain", text);
            const pasteEvent = new ClipboardEvent("paste", {{
                clipboardData: pasteData, bubbles: true, cancelable: true,
            }});
            editor.dispatchEvent(pasteEvent);
            if (pasteEvent.defaultPrevented) return true;
        }}
    }} catch (_error) {{
        // Older Chromium builds fall back to DOM insertion.
    }}

    try {{
        // WhatsApp may flatten a single insertText event containing LF.
        // Separate insertLineBreak commands preserve empty spreadsheet rows.
        if (text.includes("\\n")) {{
            const lines = text.split("\\n");
            let inserted = false;
            for (let index = 0; index < lines.length; index++) {{
                if (index > 0) {{
                    if (!document.execCommand("insertLineBreak", false, null)) {{
                        return inserted;
                    }}
                    inserted = true;
                }}
                if (lines[index]) {{
                    if (!document.execCommand("insertText", false, lines[index])) {{
                        return inserted;
                    }}
                    inserted = true;
                }}
            }}
            return true;
        }}
        if (document.execCommand("insertText", false, text)) {{
            return true;
        }}
    }} catch (_error) {{
        // Fall back to direct range insertion below.
    }}

    range = selection.getRangeAt(0);
    range.deleteContents();
    const node = document.createTextNode(text);
    range.insertNode(node);
    range.setStartAfter(node);
    range.collapse(true);
    selection.removeAllRanges();
    selection.addRange(range);

    editor.dispatchEvent(new InputEvent("input", {{
        bubbles: true,
        inputType: "insertText",
        data: text,
    }}));
    return true;
}})();
"""


# Not tied to #side: the archived chats and other lists open in other panels.
_CHAT_ROW = '[data-testid="cell-frame-container"]:not(:hover)'
_CHAT_TITLE = '[data-testid="cell-frame-title"]'
_CHAT_HEADER = "#main header:not(:hover)"
_MESSAGE = "#main [data-id]:not(:hover)"
# The chat with oneself is another kind of row, without the usual names inside:
# any of the options blurs all of it.
_OWN_ROW = '[data-testid="message-yourself-row"]:not(:hover) > *'
# Calls and statuses are rows of their own kind too.
_CALL_ROW = (
    '[data-testid="calls-drawer"] [data-testid^="list-item-"]'
    ':has([data-testid="cell-frame-secondary"]):not(:hover) > *'
)
_STATUS_ROW = '[data-testid="status-row-cell"]:not(:hover) > *'
# The panel about a contact or group repeats names, photos, links and numbers
# all over, so each block is blurred whole. Its rows keep their own rule: the
# members do not all show up at once.
_INFO_BLOCK = '[data-testid="chat-info-drawer"] section > *:not(:hover)'
# The other panels on the right, such as the shared files.
_SIDE_PHOTO = (
    '[data-testid="drawer-right"] :is(img, [style*=background-image])'
    ':not([data-plain-text], [data-testid="chat-info-drawer"] *, '
    '[data-testid="cell-frame-container"] *, :hover)'
)
# The day labels between messages: text outside any message, the header and
# the box where the user writes.
_DAY_LABEL = (
    "#main span:not(header *, footer *, [contenteditable] *, [data-id] *, "
    ":has(*), :hover)"
)
# Pictures outside messages, such as the senders' photos in a group.
_LOOSE_PHOTO = (
    "#main img:not([data-plain-text], [data-id] *, header *, :hover)"
)
# Contacts without a photo show their initial as text, so the avatar is found
# by its place: what comes before the branch that holds the name. That covers
# the community name written above the name of its groups as well.
_ROW_AVATAR = f"{_CHAT_ROW} :has(~ * {_CHAT_TITLE}, ~ {_CHAT_TITLE})"
_HEADER_AVATAR = f"{_CHAT_HEADER} div:has(~ div span[dir])"
# Under the name of a group WhatsApp lists its members. The buttons follow the
# name too, and stay visible.
_HEADER_SUBTITLE = (
    f"{_CHAT_HEADER} div:has(span[dir]) "
    '~ *:not(button, [role="button"], :has(button, [role="button"]))'
)
_BLUR_SELECTORS = {
    # The preview has no stable name: it is what follows the title's branch.
    "messages": (
        _OWN_ROW,
        _STATUS_ROW,
        _MESSAGE,
        f"{_CHAT_ROW} div:has({_CHAT_TITLE}) ~ div",
        # The date, beside the name.
        f"{_CHAT_ROW} {_CHAT_TITLE} ~ *",
        _DAY_LABEL,
    ),
    # Emojis are images too, and carry their character in data-plain-text.
    "photos": (
        _OWN_ROW,
        _CALL_ROW,
        _STATUS_ROW,
        _INFO_BLOCK,
        _SIDE_PHOTO,
        _LOOSE_PHOTO,
        _ROW_AVATAR,
        _HEADER_AVATAR,
        f"{_CHAT_ROW} img:not([data-plain-text])",
        f"{_CHAT_HEADER} img:not([data-plain-text])",
        f"{_MESSAGE} img:not([data-plain-text])",
        f"{_MESSAGE} video",
    ),
    "names": (
        _OWN_ROW,
        _CALL_ROW,
        _STATUS_ROW,
        _INFO_BLOCK,
        f"{_CHAT_ROW} {_CHAT_TITLE}",
        f"{_CHAT_HEADER} span[dir]",
        _HEADER_SUBTITLE,
        f"{_ROW_AVATAR}:not(:has(img))",
        f"{_HEADER_AVATAR}:not(:has(img))",
    ),
}


def privacy_blur(*, messages: bool, photos: bool, names: bool) -> str:
    """Blur the chosen parts of the page until the pointer is over them."""
    chosen = {"messages": messages, "photos": photos, "names": names}
    selectors = [
        selector
        for part, enabled in chosen.items()
        if enabled
        for selector in _BLUR_SELECTORS[part]
    ]
    css = f"{', '.join(selectors)} {{ filter: blur(7px); }}" if selectors else ""
    return _page_style("zapzap-privacy-blur", css)


def hide_promotions(enabled: bool) -> str:
    """Hide the invitations to install WhatsApp's own desktop app.

    One is the button under the chat list, the other a card in the empty
    screen. The notices above the list stay: some of them are useful.
    """
    css = (
        '#side > #pane-side ~ [role="button"], '
        '[data-testid="intro_panel_v2_title_card"] '
        "{ display: none !important; }"
    )
    return _page_style("zapzap-hide-promotions", css if enabled else "")


def _page_style(style_id: str, css: str) -> str:
    """Set the content of one style element, or remove it without ``css``.

    Running it again replaces the previous content, so turning an option off
    leaves the page as it was.
    """
    return f"""
        (() => {{
            const id = {json.dumps(style_id)};
            const css = {json.dumps(css)};
            let style = document.getElementById(id);
            if (!css) {{
                style?.remove();
                return;
            }}
            if (!style) {{
                style = document.createElement("style");
                style.id = id;
                (document.head || document.documentElement).append(style);
            }}
            style.textContent = css;
        }})();
        """
