"""ビルドガイドの装飾。画像と共通のアイコンはHTMLに一度だけ埋め込む。"""
from base64 import b64encode
from collections.abc import Iterable
from pathlib import Path


ART = Path(__file__).resolve().parent.parent / "art"


def art_css(keys: Iterable[str]) -> str:
    def data(file: Path, kind: str) -> str:
        encoded = b64encode(file.read_bytes()).decode("ascii")
        return f"url(data:image/{kind};base64,{encoded})"

    css = [f':root{{--sky:{data(ART / "citadel.webp", "webp")}}}']
    for key in keys:
        portrait = ART / f"{key}.jpg"
        if portrait.is_file():
            css.append(f'[data-portrait="{key}"]{{--portrait:{data(portrait, "jpeg")}}}')
    return "\n".join(css)


# 24×24、色は配置先に合わせる。
_PATHS = {
    "home": "M3 10 12 2.8 21 10v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z",
    "users": "M16 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M9 3a4 4 0 1 0 0 8 4 4 0 1 0 0-8M16 3.4a4 4 0 0 1 0 7.2M18 14a5 5 0 0 1 4 5v2",
    "gem": "M2 9 6.5 3h11L22 9 12 21zM2 9h20M12 21 8 9l4-6 4 6z",
    "paw": "M12 11c-2.2 0-3.5 2.1-5 3.7C3.2 19 7 22.4 10 21l2-.6 2 .6c3 1.4 6.8-2 3-6.3C15.5 13.1 14.2 11 12 11ZM6.2 5.7a2.1 2.8 0 1 0 4.2 0 2.1 2.8 0 1 0-4.2 0M13.6 5.7a2.1 2.8 0 1 0 4.2 0 2.1 2.8 0 1 0-4.2 0M1.5 11a1.8 2.4 0 1 0 3.6 0 1.8 2.4 0 1 0-3.6 0M18.9 11a1.8 2.4 0 1 0 3.6 0 1.8 2.4 0 1 0-3.6 0",
    "book": "M12 6Q8 3 2 4v15q6-1 10 2 4-3 10-2V4q-6-1-10 2v15",
    "refresh": "M20.5 4v6h-6M3.5 20v-6h6M4.2 8a8.5 8.5 0 0 1 14.5-1.5l1.8 3M19.8 16a8.5 8.5 0 0 1-14.5 1.5l-1.8-3",
    "settings": "m10 2-.6 2.5-2 .9-2.3-1.2-2 3.5L5 9.5l-.3 2.1L2.2 13l1.3 4 2.6-.3 1.5 1.5-.2 2.5 4 1.3 1.3-2.2 2.1-.4 1.9 1.8 3.4-2.4-1-2.4.9-1.8 2.3-.7v-4l-2.4-.7-.9-1.8.9-2.3-3.4-2.4-1.9 1.8L13 4l-.6-2zM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0",
    "clock": "M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M12 6v6l4 2",
    "down": "m6 9 6 6 6-6",
    "next": "m9 5 7 7-7 7",
    "arrow": "M3 12h17m-7-7 7 7-7 7",
    "cross": "m6 6 12 12M6 18 18 6",
    "filter": "M3 7h4m4 0h10M3 17h10m4 0h4M7 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
    "grid": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "list": "M8 5h13M8 12h13M8 19h13M3 5h.7M3 12h.7M3 19h.7",
    "copy": "M9 8h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2ZM3 16V4a2 2 0 0 1 2-2h10",
    "power": "M3 3l4 .8 11 11-3.2 3.2-11-11zM12.8 19.8l7-7M16.5 16.5l4.5 4.5M14.8 7.6 18.5 4 22 3l-1 3.5-3.6 3.7M7 17l-4 4m1.4-7.2 5.8 5.8",
    "crown": "m2 6 5.5 4L12 3l4.5 7L22 6l-2.5 11h-15zM6 21h12",
    "check": "M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M7.5 12l3 3 6-6",
    "chart": "M3 20h18M5 16V9m7 7V4m7 12v-5",
    "external": "M14 3h7v7M21 3 11 13M9 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
}
SYMBOLS = '<svg class="glyphs" aria-hidden="true" width="0" height="0"><defs>' + "".join(
    f'<symbol id="ui-{name}" viewBox="0 0 24 24"><path d="{path}"/></symbol>'
    for name, path in _PATHS.items()
) + '</defs></svg>'


def icon(name: str) -> str:
    return f'<svg class="ui ui-{name}" aria-hidden="true" viewBox="0 0 24 24"><use href="#ui-{name}"/></svg>'


LOGO = """<svg class="brand-mark" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 54 44" fill="currentColor" aria-hidden="true">
<path d="M27 1 35 19 27 39 19 19zm0 8-4 10 4 11 4-11z" fill-rule="evenodd"/>
<path d="m1 4 18 9-2 5L6 12zm6 11 10 5 2 6-8-5zm6 10 8 4 4 12zm40-21-18 9 2 5 11-6zm-6 11-10 5-2 6 8-5zm-6 10-8 4-4 12z"/>
</svg>"""

# GitHub Pagesのルートにある別サイトの favicon.ico に依存しない。
FAVICON = "data:image/svg+xml;base64," + b64encode(
    LOGO.replace("currentColor", "#9785f7").encode()
).decode("ascii")
