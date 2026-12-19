# SPDX-License-Identifier: MPL-2.0
"""Find an installed Steam copy without touching Steam or HD2 settings."""

import os
import re
from pathlib import Path

from .common import Invalid


def find_game():
    if os.environ.get("HD2_GAME"):
        return Path(os.environ["HD2_GAME"]).expanduser()
    roots = [Path.home() / ".local/share/Steam", Path.home() / ".steam/steam"]
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                roots.insert(0, Path(winreg.QueryValueEx(key, "SteamPath")[0]))
        except OSError:
            pass
        roots.append(Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam")
    libraries = list(roots)
    for steam in roots:
        try:
            text = (steam / "steamapps/libraryfolders.vdf").read_text("utf-8-sig")
        except (OSError, UnicodeError):
            continue
        for path in re.findall(r'"path"\s+"([^"]+)"', text):
            libraries.append(Path(path.replace("\\\\", "\\")))
    for lib in dict.fromkeys(libraries):
        root = lib / "steamapps/common/Helldivers 2"
        if (root / "data/bundles.nxa").is_file():
            return root
    return None


def game_path(explicit):
    root = explicit or find_game()
    if not root:
        raise Invalid("Could not find Helldivers 2. Pass --game PATH or set HD2_GAME.")
    return Path(root)
