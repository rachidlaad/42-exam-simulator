"""Console entry points."""

from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path
from typing import Sequence

from rich.console import Console

from .auth import authenticate
from .session import SessionError, load_state
from .workspace import create_workspace

console = Console()


def default_workspace() -> Path:
    configured = os.environ.get("EXAM_SIMULATOR_HOME")
    return Path(configured).expanduser().resolve() if configured else Path.cwd() / "exam"


def examshell(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="examshell")
    parser.add_argument("--mode", choices=("exam", "practice"), default="exam")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    args = parser.parse_args(argv)

    login = input("login: ")
    password = getpass.getpass("password: ")
    if not authenticate(login, password):
        console.print("[red]Authentication failed.[/red]")
        return 1

    workspace = args.workspace.expanduser().resolve()
    try:
        state = load_state(workspace)
    except SessionError:
        create_workspace(workspace, login=login, mode=args.mode)
        state = load_state(workspace)

    console.print("[green]Authentication successful.[/green]")
    console.print(f"Score: {state.score}/100")
    console.print(f"Active exercise: {state.current_exercise}")
    console.print(f"Workspace: {workspace}")
    return 0


def examshell_main() -> None:
    raise SystemExit(examshell())


def _not_implemented(name: str) -> None:
    console.print(f"{name} is introduced in a later implementation phase.")
    raise SystemExit(2)


def grademe_main() -> None:
    _not_implemented("grademe")


def status_main() -> None:
    _not_implemented("status")


def finish_main() -> None:
    _not_implemented("finish")


def import_main() -> None:
    _not_implemented("exam-import-subjects")


def reset_main() -> None:
    _not_implemented("exam-reset")

