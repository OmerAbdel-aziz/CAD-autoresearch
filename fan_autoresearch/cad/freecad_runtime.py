"""FreeCAD discovery helpers.

FreeCAD is never imported at module import time.  Callers use
:func:`require_freecad` immediately before CAD work, which produces a clear
error instead of an opaque ``ModuleNotFoundError``.
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import os
import platform
import shutil
import subprocess
from typing import Any


class FreeCadUnavailableError(RuntimeError):
    """Raised when a CAD operation is requested without FreeCAD."""


@dataclass(frozen=True)
class FreeCadInfo:
    module_available: bool
    module_version: tuple[str, str, str] | None
    python_executable: str
    python_version: str
    commands: dict[str, str | None]
    display: str | None
    wayland_display: str | None
    wslg_present: bool
    wsl: bool
    distro: str
    recommended_install: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "module_available": self.module_available,
            "module_version": list(self.module_version) if self.module_version else None,
            "python_executable": self.python_executable,
            "python_version": self.python_version,
            "commands": dict(self.commands),
            "display": self.display,
            "wayland_display": self.wayland_display,
            "wslg_present": self.wslg_present,
            "wsl": self.wsl,
            "distro": self.distro,
            "recommended_install": self.recommended_install,
        }


COMMAND_NAMES = ("FreeCADCmd", "freecadcmd", "FreeCAD", "freecad")


def recommended_install_command() -> str:
    return (
        "conda create -y -n fan-cad --override-channels -c conda-forge "
        '"freecad=1.1.3" "python=3.11" pytest numpy matplotlib'
    )


def find_commands() -> dict[str, str | None]:
    commands: dict[str, str | None] = {}
    override = os.environ.get("FREECAD_CMD")
    commands["FREECAD_CMD"] = override or None
    for name in COMMAND_NAMES:
        commands[name] = shutil.which(name)
    return commands


def freecad_module_version() -> tuple[str, str, str] | None:
    if importlib.util.find_spec("FreeCAD") is None:
        return None
    try:
        import FreeCAD  # type: ignore

        version = FreeCAD.Version()
        if len(version) >= 3:
            return (str(version[0]), str(version[1]), str(version[2]))
        return tuple(str(v) for v in version)  # type: ignore[return-value]
    except Exception:
        return None


def is_wsl() -> bool:
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    try:
        return "microsoft" in platform.uname().release.lower()
    except Exception:
        return False


def distro_name() -> str:
    try:
        with open("/etc/os-release", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return platform.platform()


def get_freecad_info() -> FreeCadInfo:
    return FreeCadInfo(
        module_available=freecad_module_version() is not None,
        module_version=freecad_module_version(),
        python_executable=os.sys.executable,
        python_version=platform.python_version(),
        commands=find_commands(),
        display=os.environ.get("DISPLAY"),
        wayland_display=os.environ.get("WAYLAND_DISPLAY"),
        wslg_present=os.path.isdir("/mnt/wslg"),
        wsl=is_wsl(),
        distro=distro_name(),
        recommended_install=recommended_install_command(),
    )


def require_freecad() -> None:
    info = get_freecad_info()
    if info.module_available:
        return
    command_hint = ""
    available = [f"{name}={path}" for name, path in info.commands.items() if path]
    if available:
        command_hint = (
            "\nA FreeCAD executable was found but this Python cannot import its "
            "modules:\n  "
            + "\n  ".join(available)
            + "\nRun the CAD script with FreeCADCmd, or use a Python environment "
            "that provides the FreeCAD modules."
        )
    raise FreeCadUnavailableError(
        "FreeCAD Python modules are unavailable in this interpreter "
        f"({info.python_executable}).\n"
        f"Recommended isolated environment:\n  {info.recommended_install}\n"
        "Then run:\n  conda run -n fan-cad python <script>"
        f"{command_hint}"
    )


def command_version(command: str) -> str | None:
    """Return a short version string for a FreeCAD executable, if usable."""

    try:
        result = subprocess.run(
            [command, "--version"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = (result.stdout or result.stderr).strip()
    return text.splitlines()[0] if text else None
