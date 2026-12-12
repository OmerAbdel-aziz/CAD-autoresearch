#!/usr/bin/env python3
"""Report the local CAD environment without assuming FreeCAD is importable."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running as ``python cad_autoresearch/scripts/check_environment.py``.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.cad.freecad_runtime import (  # noqa: E402
    command_version,
    get_freecad_info,
)


def build_report() -> dict:
    info = get_freecad_info()
    command_details = {}
    for name, path in info.commands.items():
        if path and name not in command_details:
            command_details[name] = {
                "path": path,
                "version": command_version(path),
            }
    report = info.to_dict()
    report["command_details"] = command_details
    report["status"] = "ready" if info.module_available else "unavailable"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument(
        "--require",
        action="store_true",
        help="exit non-zero when the FreeCAD Python modules are unavailable",
    )
    args = parser.parse_args(argv)

    report = build_report()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("Fan CAD environment")
        print("-------------------")
        print(f"WSL:              {report['wsl']}")
        print(f"Distribution:     {report['distro']}")
        print(f"Python:           {report['python_version']} ({report['python_executable']})")
        print(f"FreeCAD modules:  {'available' if report['module_available'] else 'unavailable'}")
        if report["module_version"]:
            print(f"FreeCAD version:  {'.'.join(report['module_version'])}")
        print(f"Display:          {report['display']}")
        print(f"Wayland:          {report['wayland_display']}")
        print(f"WSLg:             {report['wslg_present']}")
        print("Executables:")
        for name, path in report["commands"].items():
            print(f"  {name:12s} {path or '-'}")
        if report["command_details"]:
            print("Executable versions:")
            for name, detail in report["command_details"].items():
                print(f"  {name:12s} {detail['version'] or 'version check failed'}")
        if not report["module_available"]:
            print("\nRecommended setup:")
            print(f"  {report['recommended_install']}")
            print("  conda run -n fan-cad python cad_autoresearch/scripts/check_environment.py")
        else:
            print("\nFreeCAD is ready for CAD generation.")

    if args.require and not report["module_available"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
