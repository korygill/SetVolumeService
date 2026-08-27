"""
python -m setvolume 0          set volume now (0–100)
python -m setvolume serve      quiet-hours loop + http://127.0.0.1:7654/
python -m setvolume nssm …     install / start / stop the Windows service
"""

from __future__ import annotations

import argparse
import sys

from . import apply, nssm_ctl, service, settings


def _add_serve_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--host",
        default=settings.env("VOLUME_HTTP_HOST", settings.DEFAULT_HTTP_HOST),
    )
    parser.add_argument(
        "--port",
        type=int,
        default=settings.int_env("VOLUME_HTTP_PORT", settings.DEFAULT_HTTP_PORT),
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=settings.int_env("VOLUME_INTERVAL", settings.DEFAULT_INTERVAL),
        help="Seconds between checks (default 60). Need not land on :00.",
    )
    parser.add_argument(
        "--quiet",
        dest="speak",
        action="store_false",
        default=settings.bool_env("VOLUME_SPEAK", True),
        help="Do not speak when the volume changes",
    )


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if argv and argv[0] == "nssm":
        return nssm_ctl.main(argv[1:])

    if argv and argv[0] in ("serve", "service"):
        parser = argparse.ArgumentParser(
            prog="python -m setvolume serve",
            description="Enforce quiet-hours volume and serve a localhost status page.",
        )
        _add_serve_flags(parser)
        args = parser.parse_args(argv[1:])
        return service.run(args.host, args.port, args.interval, args.speak)

    parser = argparse.ArgumentParser(
        description="Set the Windows master volume (0–100), or run as a service.",
    )
    parser.add_argument(
        "level",
        type=int,
        nargs="?",
        help="Volume level 0–100. Omit this and use 'serve' / 'nssm' for the service.",
    )
    parser.add_argument(
        "--quiet",
        dest="speak",
        action="store_false",
        default=True,
        help="Do not speak the change",
    )
    args = parser.parse_args(argv)
    if args.level is None:
        parser.print_help()
        return 2
    if args.level < 0 or args.level > 100:
        parser.error("Volume level must be an integer between 0 and 100.")
    try:
        apply.apply_volume(args.level, speak_change=args.speak)
        return 0
    except Exception as exc:
        print(f"Unable to set volume. Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
