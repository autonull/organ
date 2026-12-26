"""organforge command-line interface (README §16; TODO M0-1 / M7-2).

Subcommands: serve|verify|doctor|train|infer|mount|revert|export-bundle|verify-bundle|skill|prove|demo|capability.

`serve` starts the bundled dashboard server (:8765). `verify` runs the pure-
stdlib CPU verifier. `doctor` prints the capability registry / doctor report
against a running server. `train`/`infer`/`mount`/`revert` talk to a running
dashboard server via the Workbench SDK (`organforge serve` must be running).
`export-bundle`/`verify-bundle` export/verify evidence bundles.
`skill` manages third-party skill scaffolding and validation.

`import organforge` pulls zero training/server deps; fastapi/uvicorn and the
SDK are imported lazily.
"""

from __future__ import annotations

import argparse
import json
import sys

SUBCOMMANDS = (
    "serve",
    "verify",
    "doctor",
    "train",
    "infer",
    "mount",
    "revert",
    "export-bundle",
    "verify-bundle",
    "skill",
    "prove",
    "demo",
    "capability",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="organforge",
        description="OrganForge — Cognition Workbench (see README.md)",
        add_help=False,  # Disable automatic help to allow subcommand help
    )
    parser.add_argument("-h", "--help", action="store_true", dest="show_help")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    for name in SUBCOMMANDS:
        sub.add_parser(name, help=f"{name}: run the {name} command", add_help=False)
    return parser


def _run_verify(argv: list[str]) -> int:
    from organforge.evidence.verify import main as verify_main

    return verify_main(argv)


def _run_serve(argv: list[str]) -> int:
    """Start the bundled dashboard server (:8765)."""
    import uvicorn  # lazy: optional server dependency

    from organforge.dashboard.server import create_app

    app = create_app()
    host = "127.0.0.1"
    port = 8765
    for i, a in enumerate(argv):
        if a == "--port" and i + 1 < len(argv):
            port = int(argv[i + 1])
        elif a == "--host" and i + 1 < len(argv):
            host = argv[i + 1]
    print(f"organforge serve: dashboard on http://{host}:{port}", file=sys.stderr)
    uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0


def _sdk(argv: list[str], method: str, payload_key: str) -> int:
    """Call a Workbench method against a running dashboard server.

    Requires one positional argument; exits nonzero with usage when missing.
    """
    from organforge.sdk import Workbench, WorkbenchError

    value = argv[0] if argv else None
    if not value:
        print(
            f"organforge {method}: missing required argument <{payload_key}>",
            file=sys.stderr,
        )
        print(f"  usage: organforge {method} <{payload_key}>", file=sys.stderr)
        return 2
    wb = Workbench()
    try:
        result = getattr(wb, method)(**{payload_key: value})
    except WorkbenchError as exc:
        print(f"organforge {method}: {exc}", file=sys.stderr)
        print("  (is `organforge serve` running on 127.0.0.1:8765?)",
              file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


def _not_implemented(cmd: str) -> int:
    """501-style error for commands not yet implemented (P0-6, P5)."""
    print(
        f"organforge {cmd}: not implemented (501) — lands in a later "
        f"milestone; see TODO2.md",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args, remainder = parser.parse_known_args(argv)
    if args.show_help:
        parser.print_help()
        return 0
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "verify":
        return _run_verify(remainder)
    if args.command == "serve":
        return _run_serve(remainder)
    if args.command == "doctor":
        from organforge.sdk import Workbench, WorkbenchError

        wb = Workbench()
        try:
            print(json.dumps(wb.doctor(), indent=2))
        except WorkbenchError as exc:
            print(f"organforge doctor: {exc}", file=sys.stderr)
            print("  (is `organforge serve` running on 127.0.0.1:8765?)",
                  file=sys.stderr)
            return 1
        return 0
    if args.command == "train":
        return _sdk(remainder, "train", "skill_id")
    if args.command == "infer":
        return _sdk(remainder, "infer", "prompt")
    if args.command == "mount":
        return _sdk(remainder, "mount", "organ_id")
    if args.command == "revert":
        return _sdk(remainder, "revert", "organ_id")
    if args.command == "export-bundle":
        from organforge.evidence.bundle import _cli_export_bundle
        return _cli_export_bundle(remainder)
    if args.command == "verify-bundle":
        from organforge.evidence.bundle import _cli_verify_bundle
        return _cli_verify_bundle(remainder)
    if args.command == "skill":
        from organforge.skills.sdk import _cli_skill
        # Pass the full argv after the command (including subcommand)
        skill_argv = sys.argv[2:] if len(sys.argv) > 2 else []
        return _cli_skill(skill_argv)
    if args.command == "prove":
        from organforge.evidence.prove import _cli_prove
        return _cli_prove(remainder)
    if args.command == "demo":
        from organforge.evidence.demo import _cli_demo
        return _cli_demo(remainder)
    if args.command == "capability":
        from organforge.cli.capability import _cli_capability
        return _cli_capability(remainder)
    print(f"organforge {args.command}: unknown command", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
