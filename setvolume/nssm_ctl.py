"""Install / start / stop via nssm.exe (must be on PATH)."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys

from . import settings

DESCRIPTION = (
    "Enforces a quiet Windows volume during configured hours. "
    "Status at http://127.0.0.1:7654/"
)


def nssm_exe() -> str:
    found = shutil.which("nssm")
    if not found:
        print(
            "nssm.exe is not on PATH. Build it from "
            "https://github.com/korygill/nssm and put nssm.exe on PATH.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return found


def run_nssm(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    cmd = [nssm_exe(), *args]
    print(" ".join(cmd), file=sys.stderr)
    completed = subprocess.run(cmd, check=False)
    if check and completed.returncode != 0:
        raise SystemExit(completed.returncode)
    return completed


def install(name: str) -> int:
    python = sys.executable
    appdir = str(settings.ROOT_DIR)
    logs = settings.DEFAULT_LOG_DIR
    logs.mkdir(parents=True, exist_ok=True)
    stdout = str(logs / "nssm.out.log")
    stderr = str(logs / "nssm.err.log")

    existing = run_nssm(["status", name], check=False)
    if existing.returncode == 0:
        print(
            f"Service {name!r} already exists. Use: python -m setvolume nssm reinstall",
            file=sys.stderr,
        )
        return 1

    run_nssm(["install", name, python, "-m", "setvolume", "serve"])
    run_nssm(["set", name, "AppDirectory", appdir])
    run_nssm(["set", name, "DisplayName", settings.DEFAULT_DISPLAY_NAME])
    run_nssm(["set", name, "Description", DESCRIPTION])
    run_nssm(["set", name, "AppStdout", stdout])
    run_nssm(["set", name, "AppStderr", stderr])
    run_nssm(["set", name, "AppRotateFiles", "0"])
    run_nssm(["set", name, "AppRestartDelay", "5000"])
    run_nssm(["set", name, "Start", "SERVICE_AUTO_START"])
    print(
        f"Installed {name}. Poll logs: {logs / 'service.err.log'}  "
        f"NSSM bootstrap: {stderr}\n"
        f"Start with: python -m setvolume nssm start",
        file=sys.stderr,
    )
    return 0


def remove(name: str) -> int:
    run_nssm(["stop", name], check=False)
    return run_nssm(["remove", name, "confirm"]).returncode


def reinstall(name: str) -> int:
    run_nssm(["stop", name], check=False)
    run_nssm(["remove", name, "confirm"], check=False)
    return install(name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m setvolume nssm",
        description="NSSM control for the quiet-hours volume service",
    )
    parser.add_argument(
        "action",
        choices=("install", "reinstall", "remove", "start", "stop", "restart", "status"),
    )
    parser.add_argument(
        "--name",
        default=settings.DEFAULT_SERVICE_NAME,
        help=f"Windows service name (default {settings.DEFAULT_SERVICE_NAME})",
    )
    args = parser.parse_args(argv)
    name = args.name

    if args.action == "install":
        return install(name)
    if args.action == "reinstall":
        return reinstall(name)
    if args.action == "remove":
        return remove(name)
    if args.action == "start":
        return run_nssm(["start", name]).returncode
    if args.action == "stop":
        return run_nssm(["stop", name]).returncode
    if args.action == "restart":
        run_nssm(["stop", name], check=False)
        return run_nssm(["start", name]).returncode
    return run_nssm(["status", name], check=False).returncode
