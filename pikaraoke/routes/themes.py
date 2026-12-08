"""UI theme, custom CSS and custom image routes."""

from __future__ import annotations

import logging
import os
from typing import Any

import flask_babel
from flask import Blueprint, abort, jsonify, request, send_from_directory, url_for

from pikaraoke.lib.current_app import get_karaoke_instance, is_admin
from pikaraoke.lib.theme_manager import CUSTOM_CSS_TARGETS, ThemeManager

_ = flask_babel.gettext

themes_bp = Blueprint("themes", __name__)

THEME_PREFERENCES = ("ui_theme", "custom_css_enabled")


def _asset_version(path: str) -> int:
    try:
        return int(os.path.getmtime(path))
    except OSError:
        return 0


def build_theme_assets(k, target: str) -> dict[str, Any]:
    """Return stylesheet/script URLs to load for a target ("ui" or "splash")."""
    tm: ThemeManager = k.theme_manager
    css: list[str] = []
    js: list[str] = []
    images: dict[str, str] = {}

    theme_id = getattr(k, "ui_theme", ThemeManager.NO_THEME) or ThemeManager.NO_THEME
    theme_dir = tm.theme_dir(theme_id) if theme_id != ThemeManager.NO_THEME else None
    if not theme_dir:
        theme_id = ThemeManager.NO_THEME
    else:
        for asset, bucket in ((f"{target}.css", css), (f"{target}.js", js)):
            path = os.path.join(theme_dir, asset)
            if os.path.isfile(path):
                bucket.append(
                    url_for("themes.theme_file", theme_id=theme_id, filename=asset, v=_asset_version(path))
                )
        theme = tm.get_theme(theme_id) or {}
        for slot, rel in theme.get("images", {}).items():
            images[slot] = url_for(
                "themes.theme_file",
                theme_id=theme_id,
                filename=rel,
                v=_asset_version(os.path.join(theme_dir, rel)),
            )

    if getattr(k, "custom_css_enabled", False) and tm.has_custom_css(target):
        css.append(url_for("themes.custom_css", target=target, v=tm.custom_css_version(target)))

    return {"theme": theme_id, "css": css, "js": js, "images": images}


def broadcast_theme_change(k) -> None:
    """Tell connected clients (mainly the splash screen) to reload theme assets."""
    if k.socketio:
        k.socketio.emit(
            "theme_changed",
            {"ui": build_theme_assets(k, "ui"), "splash": build_theme_assets(k, "splash")},
            namespace="/",
        )


@themes_bp.route("/theme/<theme_id>/<path:filename>")
def theme_file(theme_id: str, filename: str):
    """Serve a file belonging to a theme.
    ---
    tags:
      - Themes
    responses:
      200:
        description: Theme asset
      404:
        description: Unknown theme or file
    """
    k = get_karaoke_instance()
    theme_dir = k.theme_manager.theme_dir(theme_id)
    if not theme_dir or filename == "theme.json":
        abort(404)
    return send_from_directory(theme_dir, filename, max_age=0)


@themes_bp.route("/custom/<target>.css")
def custom_css(target: str):
    """Serve host custom CSS for the web app ("ui") or splash screen ("splash").
    ---
    tags:
      - Themes
    produces:
      - text/css
    """
    k = get_karaoke_instance()
    if target not in CUSTOM_CSS_TARGETS or not k.theme_manager.has_custom_css(target):
        abort(404)
    return send_from_directory(k.theme_manager.custom_dir, f"{target}.css", mimetype="text/css", max_age=0)


@themes_bp.route("/custom/images/<path:filename>")
def custom_image(filename: str):
    """Serve a host-uploaded custom image.
    ---
    tags:
      - Themes
    """
    k = get_karaoke_instance()
    response = send_from_directory(k.theme_manager.custom_images_dir, filename)
    # Uploaded SVGs are served from our origin: never let them run scripts.
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@themes_bp.route("/themes/assets")
def theme_assets():
    """Current theme asset URLs for both the web app and the splash screen.
    ---
    tags:
      - Themes
    """
    k = get_karaoke_instance()
    return jsonify({"ui": build_theme_assets(k, "ui"), "splash": build_theme_assets(k, "splash")})


@themes_bp.route("/themes/custom_css", methods=["POST"])
def save_custom_css():
    """Save host custom CSS (admin only).
    ---
    tags:
      - Themes
    parameters:
      - name: target
        in: formData
        type: string
        enum: [ui, splash]
      - name: css
        in: formData
        type: string
    """
    if not is_admin():
        return jsonify([False, _("You don't have permission to change preferences")]), 403
    k = get_karaoke_instance()
    target = request.form.get("target", "")
    if target not in CUSTOM_CSS_TARGETS:
        return jsonify([False, _("Unknown custom CSS target")]), 400
    try:
        k.theme_manager.set_custom_css(target, request.form.get("css", ""))
    except ValueError as e:
        return jsonify([False, str(e)]), 400
    except OSError as e:
        logging.error(f"Failed to save custom CSS: {e}")
        return jsonify([False, _("Something went wrong! Your preferences were not changed")]), 500
    broadcast_theme_change(k)
    return jsonify([True, _("Custom CSS saved")])


@themes_bp.route("/themes/images", methods=["GET"])
def list_images():
    """List host-uploaded custom images.
    ---
    tags:
      - Themes
    """
    k = get_karaoke_instance()
    return jsonify(
        [
            {"name": name, "url": url_for("themes.custom_image", filename=name)}
            for name in k.theme_manager.list_custom_images()
        ]
    )


@themes_bp.route("/themes/images", methods=["POST"])
def upload_image():
    """Upload a custom image (admin only).
    ---
    tags:
      - Themes
    consumes:
      - multipart/form-data
    parameters:
      - name: image
        in: formData
        type: file
    """
    if not is_admin():
        return jsonify([False, _("You don't have permission to change preferences")]), 403
    file = request.files.get("image")
    if not file or not file.filename:
        return jsonify([False, _("No image selected")]), 400
    k = get_karaoke_instance()
    try:
        name = k.theme_manager.save_custom_image(file.filename, file)
    except ValueError:
        return jsonify([False, _("Unsupported image type")]), 400
    except OSError as e:
        logging.error(f"Failed to save custom image: {e}")
        return jsonify([False, _("Error uploading image")]), 500
    return jsonify([True, _("Image uploaded"), {"name": name, "url": url_for("themes.custom_image", filename=name)}])


@themes_bp.route("/themes/images/<filename>", methods=["DELETE"])
def delete_image(filename: str):
    """Delete a custom image (admin only).
    ---
    tags:
      - Themes
    """
    if not is_admin():
        return jsonify([False, _("You don't have permission to change preferences")]), 403
    k = get_karaoke_instance()
    if k.theme_manager.delete_custom_image(filename):
        return jsonify([True, _("Image deleted")])
    return jsonify([False, _("Image not found")]), 404
