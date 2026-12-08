"""User preferences management with config file persistence."""

from __future__ import annotations

import configparser
import logging
import os
import shutil
from typing import Any

from flask_babel import _

from pikaraoke.lib.get_platform import get_data_directory


class PreferenceManager:
    """Single source of truth for user-configurable settings.

    Stores settings in config.ini under [USERPREFERENCES] section.
    Handles persistence, type conversion, and legacy config migration.
    """

    # Default values for all user preferences (single source of truth)
    DEFAULTS = {
        "hide_url": False,
        "hide_notifications": False,
        "high_quality": False,
        "splash_delay": 2,
        "volume": 0.85,
        "motd": "",
        "normalize_audio": False,
        "complete_transcode_before_play": False,
        "buffer_size": 150,
        "hide_overlay": False,
        "screensaver_timeout": 300,
        "disable_bg_music": False,
        "bg_music_volume": 0.3,
        "disable_bg_video": False,
        "disable_score": False,
        "limit_user_songs_by": 0,
        "queue_mode": "chronological",  # "chronological", "democratic", or "fair"
        "cdg_pixel_scaling": False,
        "avsync": 0,
        "browse_results_per_page": 500,
        "low_score_phrases": "",
        "mid_score_phrases": "",
        "high_score_phrases": "",
        "song_add_cooldown_count": -1,
        "song_add_cooldown_duration": -1,
        "queue_add_open": True,
        "queue_closing_time": "",
        "trim_silence_start": False,
        "trim_silence_end": False,
        "trim_silence_threshold_db": -50,
        "trim_silence_min_duration": 0.5,
        "show_microphone_status": True,
        "reset_microphones_after_song": False,
        "wait_for_microphone": True,
        "microphone_wait_timeout": 30,
        "microphone_timeout_action": "play",  # "play", "skip", or "keep_position"
        # Microphone tracking: count and comma-separated hex colors (index order)
        "microphone_count": 4,
        "microphone_colors": "#cc0000,#0047ab,#009900,#b8860b",
        "mixer_ip": "",
        "mixer_port": 10023,
        "effects_enabled": True,
        "pin_mode": "keep_position",  # "keep_position" or "pin_to_previous"
        "liked_song_weight": 0,  # 0-100: % extra weight for liked songs in randomizer
        "llm_auto_rename_enabled": True,  # auto-rename newly downloaded songs via local LLM
        "llm_rename_model": "qwen:14b",  # Ollama model used for auto-rename/tagging suggestions
        "llm_auto_tag_enabled": True,  # auto-tag (genre/mood/language/duet) newly downloaded songs
        "tag_min_count": 1,  # hide genre/mood/language tags used by fewer than this many songs
        "ui_theme": "none",  # theme id from static/themes or <data_dir>/themes ("none" = default look)
        "custom_css_enabled": False,  # apply host custom CSS/images from <data_dir>/custom
    }

    def __init__(self, config_file_path: str = "config.ini", target: object | None = None) -> None:
        """Initialize with config path and optional target object to sync.

        Args:
            config_file_path: Path to config.ini (relative paths go in data directory)
            target: Optional object to sync attributes on when preferences change
        """
        self._config_obj = configparser.ConfigParser()
        self._target = target  # Object to sync attributes on

        # Migrate config.ini from old default to new data directory
        if config_file_path == "config.ini":
            self._migrate_legacy_config()

        # Set the config file path
        if not os.path.isabs(config_file_path):
            self.config_file_path = os.path.join(get_data_directory(), config_file_path)
        else:
            self.config_file_path = config_file_path

        logging.debug(f"Using config file: {self.config_file_path}")

    def _migrate_legacy_config(self) -> None:
        """Migrate config.ini from cwd to data directory for backward compatibility."""
        legacy_config = "config.ini"  # Represents ./config.ini
        new_config_dir = get_data_directory()
        new_config_path = os.path.join(new_config_dir, "config.ini")

        # Move only if legacy exists and new one does not (don't overwrite)
        if os.path.exists(legacy_config) and not os.path.exists(new_config_path):
            logging.info(f"Migrating legacy config.ini from {os.getcwd()} to {new_config_dir}")
            try:
                shutil.move(legacy_config, new_config_path)
            except OSError as e:
                logging.error(f"Failed to migrate config file: {e}")

    def get(self, preference: str, default_value: Any = None) -> Any:
        """Get a preference value, auto-converting to bool/int/float."""
        # Silently ignores missing files
        self._config_obj.read(self.config_file_path, encoding="utf-8")

        if not self._config_obj.has_section("USERPREFERENCES"):
            return default_value

        try:
            pref = self._config_obj.get("USERPREFERENCES", preference)
            return self._convert_value(pref)
        except (configparser.NoOptionError, ValueError):
            return default_value

    def get_or_default(self, preference: str) -> Any:
        """Get a preference value, falling back to DEFAULTS if not set."""
        return self.get(preference, self.DEFAULTS.get(preference))

    def set(self, preference: str, val: Any) -> tuple[bool, str]:
        """Update a preference, persist to config, and sync target object.

        Returns (success, message) tuple.
        """
        logging.debug(f"Changing user preference << {preference} >> to {val}")
        try:
            # Read existing config to preserve other preferences
            self._config_obj.read(self.config_file_path, encoding="utf-8")

            if "USERPREFERENCES" not in self._config_obj:
                self._config_obj.add_section("USERPREFERENCES")

            userprefs = self._config_obj["USERPREFERENCES"]
            userprefs[preference] = str(val)

            with open(self.config_file_path, "w", encoding="utf-8") as conf:
                self._config_obj.write(conf)

            # Auto-sync target object if registered
            if self._target is not None:
                typed_val = self._convert_value(val)
                setattr(self._target, preference, typed_val)
                # If microphone topology changed, allow the target to reinitialize
                if preference in ("microphone_count", "microphone_colors"):
                    try:
                        reload_fn = getattr(self._target, "reload_microphones", None)
                        if callable(reload_fn):
                            reload_fn()
                    except Exception:
                        logging.exception("Failed to reload microphones after preference change")

            return (True, _("Your preferences were changed successfully"))
        except Exception as e:
            logging.debug(f"Failed to change user preference << {preference} >>: {e}")
            return (False, _("Something went wrong! Your preferences were not changed"))

    def clear(self) -> tuple[bool, str]:
        """Remove all user preferences by deleting the config file. Returns (success, message)."""
        try:
            if os.path.exists(self.config_file_path):
                os.remove(self.config_file_path)
                logging.info(f"Cleared preferences: deleted {self.config_file_path}")
            # Clear cached config object to prevent stale values from persisting
            self._config_obj.clear()
            return (True, _("Your preferences were cleared successfully"))
        except OSError as e:
            logging.error(f"Failed to clear preferences: {e}")
            return (False, _("Something went wrong! Your preferences were not cleared"))

    def _convert_value(self, val: Any) -> Any:
        """Convert a string to bool/int/float if applicable, otherwise return as-is."""
        if not isinstance(val, str):
            return val

        val_lower = val.lower()
        if val_lower in ("true", "yes", "on"):
            return True
        if val_lower in ("false", "no", "off"):
            return False

        # Try numeric conversion: integer first, then float
        stripped = val.lstrip("-")
        if stripped.isdigit():
            return int(val)
        if stripped.replace(".", "", 1).isdigit():
            return float(val)

        return val

    def apply_all(self, **cli_overrides: Any) -> None:
        """Hydrate target object with all preferences from config/defaults.

        Priority: config file (if set) > CLI argument (if provided) > DEFAULTS

        CLI arguments are only applied when a preference is not already set
        in the config file. When applied, they are persisted so the Web UI
        reflects the startup flags.

        Args:
            **cli_overrides: CLI arguments that should override config values
        """
        if self._target is None:
            return

        missing = object()

        for pref, default in self.DEFAULTS.items():
            cli_value = cli_overrides.get(pref)
            config_value = self.get(pref, missing)

            if config_value is not missing:
                setattr(self._target, pref, config_value)
                continue

            # CLI is "provided" if: boolean flag is True, or non-boolean has a value
            # (Boolean flags use store_true, so False means "not passed")
            cli_provided = cli_value is True if isinstance(default, bool) else cli_value is not None

            if cli_provided:
                setattr(self._target, pref, cli_value)
                self.set(pref, cli_value)  # Persist CLI arg to config
            else:
                setattr(self._target, pref, default)

        self._apply_queue_mode(cli_overrides)

    def _apply_queue_mode(self, cli_overrides: dict[str, Any]) -> None:
        """Resolve queue mode and sync legacy flags on the target.

                Priority:
                    1) queue_mode config value
                    2) default "chronological"
        """
        if self._target is None:
            return

        queue_mode = getattr(self._target, "queue_mode", None)

        config_queue_mode = self.get("queue_mode", None)
        if isinstance(config_queue_mode, str) and config_queue_mode in ("chronological", "democratic", "fair"):
            queue_mode = config_queue_mode
        else:
            queue_mode = "chronological"
            self.set("queue_mode", queue_mode)

        setattr(self._target, "queue_mode", queue_mode)

    def reset_all(self) -> tuple[bool, str]:
        """Clear config file and reset target to defaults.

        Returns (success, message) tuple.
        """
        success, message = self.clear()
        if success and self._target is not None:
            for pref, default in self.DEFAULTS.items():
                setattr(self._target, pref, default)
        return success, message
