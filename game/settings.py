"""Player settings (volumes, mute, ...) kept in a small JSON file between
sessions. A missing or broken file just gives the defaults."""
import json

import config


def load_settings(path=None):
    settings = dict(config.SETTINGS_DEFAULT)
    try:
        with open(path or config.SETTINGS_FILE, encoding="utf-8") as f:
            saved = json.load(f)
        settings.update({k: v for k, v in saved.items() if k in settings})
    except (OSError, ValueError, AttributeError):
        pass
    return settings


def save_settings(settings, path=None):
    try:
        with open(path or config.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=1)
    except OSError:
        print("[settings] could not save settings")
