"""UI themes, host-provided custom CSS and custom images.

A theme is a directory containing a ``theme.json`` manifest and any of:

- ``ui.css``      stylesheet applied to the user-facing web app (all pages but /splash)
- ``splash.css``  stylesheet applied to the TV splash screen
- ``splash.js``   script loaded on the splash screen (for animated overlays)
- any images / fonts referenced relatively from the CSS

``theme.json`` may also replace built-in images via an ``images`` map, e.g.
``{"images": {"favicon": "images/favicon.png", "dancer": "images/dancer.gif",
"logo": "images/logo.png"}}`` (see ``IMAGE_SLOTS``).

Built-in themes live in ``pikaraoke/static/themes/<id>/``. Hosts can drop their
own themes into ``<data_dir>/themes/<id>/``; a user theme with the same id
overrides the built-in one.

Independently of the selected theme, the host can write custom CSS for the web
app and splash screen and upload images (stored in ``<data_dir>/custom/``),
which are layered on top of the theme when ``custom_css_enabled`` is set.
"""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
from typing import Any

from pikaraoke.lib.get_platform import get_data_directory

THEME_ASSETS = ("ui.css", "splash.css", "splash.js")
# Built-in images a theme may replace: favicon (all pages), dancer (home page
# "now playing" gif) and logo (splash screen).
IMAGE_SLOTS = ("favicon", "dancer", "logo")
CUSTOM_CSS_TARGETS = ("ui", "splash")
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
MAX_CUSTOM_CSS_BYTES = 256 * 1024
_THEME_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


class ThemeManager:
    """Discovers themes and manages the host's custom CSS/images."""

    NO_THEME = "none"

    def __init__(self, builtin_dir: str | None = None, data_dir: str | None = None) -> None:
        self.builtin_dir = builtin_dir or os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "themes"
        )
        data_dir = data_dir or get_data_directory()
        self.user_dir = os.path.join(data_dir, "themes")
        self.custom_dir = os.path.join(data_dir, "custom")
        self.custom_images_dir = os.path.join(self.custom_dir, "images")
        for path in (self.user_dir, self.custom_images_dir):
            try:
                os.makedirs(path, exist_ok=True)
            except OSError as e:
                logging.warning(f"Could not create theme directory {path}: {e}")

    # ------------------------------------------------------------------ themes

    @staticmethod
    def is_valid_id(theme_id: str) -> bool:
        return bool(theme_id) and bool(_THEME_ID_RE.match(theme_id))

    def theme_dir(self, theme_id: str) -> str | None:
        """Return the directory for a theme (user dir wins over built-in)."""
        if not self.is_valid_id(theme_id):
            return None
        for base in (self.user_dir, self.builtin_dir):
            path = os.path.join(base, theme_id)
            if os.path.isfile(os.path.join(path, "theme.json")):
                return path
        return None

    def _load_manifest(self, theme_id: str, path: str) -> dict[str, Any]:
        try:
            with open(os.path.join(path, "theme.json"), encoding="utf-8") as f:
                manifest = json.load(f)
            if not isinstance(manifest, dict):
                manifest = {}
        except (OSError, ValueError) as e:
            logging.warning(f"Invalid theme manifest for '{theme_id}': {e}")
            manifest = {}
        return {
            "id": theme_id,
            "name": str(manifest.get("name") or theme_id.replace("-", " ").title()),
            "description": str(manifest.get("description") or ""),
            "author": str(manifest.get("author") or ""),
            "builtin": os.path.dirname(path) == self.builtin_dir,
            "assets": [a for a in THEME_ASSETS if os.path.isfile(os.path.join(path, a))],
            "images": self._image_overrides(path, manifest.get("images")),
        }

    @staticmethod
    def _image_overrides(path: str, images: Any) -> dict[str, str]:
        """Validate the manifest's image map: known slots, files inside the theme dir."""
        if not isinstance(images, dict):
            return {}
        root = os.path.realpath(path)
        result = {}
        for slot, rel in images.items():
            if slot not in IMAGE_SLOTS or not isinstance(rel, str):
                continue
            full = os.path.realpath(os.path.join(root, rel))
            if full.startswith(root + os.sep) and os.path.isfile(full):
                result[slot] = os.path.relpath(full, root).replace(os.sep, "/")
        return result

    def list_themes(self) -> list[dict[str, Any]]:
        """Return all available themes sorted by name."""
        ids: set[str] = set()
        for base in (self.builtin_dir, self.user_dir):
            if os.path.isdir(base):
                ids.update(
                    name
                    for name in os.listdir(base)
                    if self.is_valid_id(name) and os.path.isfile(os.path.join(base, name, "theme.json"))
                )
        themes = []
        for theme_id in ids:
            path = self.theme_dir(theme_id)
            if path:
                themes.append(self._load_manifest(theme_id, path))
        return sorted(themes, key=lambda t: t["name"].lower())

    def get_theme(self, theme_id: str) -> dict[str, Any] | None:
        path = self.theme_dir(theme_id)
        return self._load_manifest(theme_id, path) if path else None

    # -------------------------------------------------------------- custom css

    def _custom_css_path(self, target: str) -> str:
        if target not in CUSTOM_CSS_TARGETS:
            raise ValueError(f"Unknown custom CSS target: {target}")
        return os.path.join(self.custom_dir, f"{target}.css")

    def get_custom_css(self, target: str) -> str:
        try:
            with open(self._custom_css_path(target), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def set_custom_css(self, target: str, css: str) -> None:
        if len(css.encode("utf-8")) > MAX_CUSTOM_CSS_BYTES:
            raise ValueError("Custom CSS is too large")
        path = self._custom_css_path(target)
        if not css.strip():
            if os.path.exists(path):
                os.remove(path)
            return
        os.makedirs(self.custom_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(css)

    def has_custom_css(self, target: str) -> bool:
        return os.path.isfile(self._custom_css_path(target))

    def custom_css_version(self, target: str) -> int:
        try:
            return int(os.path.getmtime(self._custom_css_path(target)))
        except OSError:
            return 0

    # ----------------------------------------------------------- custom images

    def list_custom_images(self) -> list[str]:
        if not os.path.isdir(self.custom_images_dir):
            return []
        return sorted(
            name
            for name in os.listdir(self.custom_images_dir)
            if os.path.splitext(name)[1].lower() in ALLOWED_IMAGE_EXTENSIONS
            and os.path.isfile(os.path.join(self.custom_images_dir, name))
        )

    @staticmethod
    def sanitize_image_name(filename: str) -> str | None:
        """Return a safe filename or None if the extension is not allowed."""
        base, ext = os.path.splitext(os.path.basename(filename or ""))
        ext = ext.lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            return None
        base = re.sub(r"[^A-Za-z0-9_-]+", "-", base).strip("-").lower()[:60]
        return f"{base or uuid.uuid4().hex[:8]}{ext}"

    def save_custom_image(self, filename: str, stream) -> str:
        """Save an uploaded image; returns the stored filename."""
        safe = self.sanitize_image_name(filename)
        if not safe:
            raise ValueError("Unsupported image type")
        os.makedirs(self.custom_images_dir, exist_ok=True)
        stream.save(os.path.join(self.custom_images_dir, safe))
        return safe

    def delete_custom_image(self, filename: str) -> bool:
        safe = os.path.basename(filename)
        if safe != filename or safe not in self.list_custom_images():
            return False
        os.remove(os.path.join(self.custom_images_dir, safe))
        return True
