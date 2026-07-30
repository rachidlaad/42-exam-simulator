"""Console entry points."""

from __future__ import annotations

import argparse
import getpass
import os
import math
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence

from rich.console import Console
from rich.table import Table

from .auth import authenticate
from .catalog import get_exercise
from .config import exam_config
from .cooldown import CooldownActive, remaining_cooldown
from .grader import grade_pushed
from .git_server import latest_pushed_commit
from .importer import DEFAULT_URL, import_subjects
from .session import SessionError, SessionLocked, load_state, save_state
from .sandbox import SandboxUnavailable
from .traces import event
from .workspace import create_workspace

console = Console()


def default_workspace() -> Path:
    configured = os.environ.get("EXAM_SIMULATOR_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    current = Path.cwd().resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".exam" / "state.json").is_file():
            return candidate
    return current / "exam"


def examshell(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="examshell")
    parser.add_argument("--mode", choices=("exam", "practice"), default="exam")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    parser.add_argument(
        "--exercise", help="select/skip to an exercise in practice mode"
    )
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
    expected_count = int(exam_config().get("exercises_per_exam", 10))
    if state.mode == "exam" and len(state.selected_exercises) != expected_count:
        console.print(
            "[yellow]This workspace uses the legacy exam format. "
            "Run `exam-reset --yes` to archive it and start the "
            f"{expected_count}-exercise master exam.[/yellow]"
        )
        return 2
    if args.exercise:
        if state.mode != "practice":
            console.print("[red]--exercise is available only in practice mode.[/red]")
            return 2
        try:
            exercise = get_exercise(args.exercise)
        except KeyError:
            console.print(f"[red]Unknown exercise: {args.exercise}[/red]")
            return 2
        if not exercise.gradable:
            console.print(
                f"[red]{exercise.id} has no reviewed hidden grader yet.[/red]"
            )
            return 2
        state.current_exercise = exercise.id
        state.current_level = exercise.level
        state.current_index = 0
        state.selected_exercises = [exercise.id]
        state.finished = False
        save_state(workspace, state)

    console.print("[green]Authentication successful.[/green]")
    console.print(f"Score: {state.score}/100")
    console.print(
        f"Exercise: {min(state.current_index + 1, len(state.selected_exercises))}"
        f"/{len(state.selected_exercises)}"
    )
    console.print(f"Active exercise: {state.current_exercise}")
    console.print(f"Remaining time: {_remaining_label(state)}")
    console.print(f"Workspace: {workspace}")
    return 0


def examshell_main() -> None:
    raise SystemExit(examshell())


def _not_implemented(name: str) -> None:
    console.print(f"{name} is introduced in a later implementation phase.")
    raise SystemExit(2)


def grademe(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="grademe")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    args = parser.parse_args(argv)
    try:
        result = grade_pushed(args.workspace.expanduser().resolve())
    except SandboxUnavailable as exc:
        console.print(f"[red]{exc}[/red]")
        return 2
    except CooldownActive as exc:
        minutes, seconds = divmod(exc.seconds, 60)
        console.print(
            f"[yellow]You must wait {minutes:02d}:{seconds:02d} "
            "before grading again.[/yellow]"
        )
        return 1
    except SessionLocked as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        return 1
    except SessionError as exc:
        console.print(f"[red]{exc}[/red]")
        return 2
    if result.accepted:
        console.print("[bold green]ACCEPTED[/bold green]")
        return 0
    console.print(f"[bold red]NOT ACCEPTED[/bold red] ({result.reason})")
    try:
        state = load_state(args.workspace.expanduser().resolve())
    except SessionError:
        state = None
    if state and state.mode == "practice" and result.detail:
        console.print(f"[dim]{result.detail}[/dim]")
    return 1


def grademe_main() -> None:
    raise SystemExit(grademe())


def status_main() -> None:
    raise SystemExit(status_command())


def finish_main() -> None:
    raise SystemExit(finish_command())


def import_main() -> None:
    raise SystemExit(import_command())


def reset_main() -> None:
    raise SystemExit(reset_command())


def import_command(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="exam-import-subjects")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    report = import_subjects(
        url=args.url,
        destination=args.destination,
        force=args.force,
    )
    console.print(f"Imported: {len(report.imported)}")
    console.print(f"Preserved reviewed: {len(report.preserved_reviewed)}")
    console.print(f"Unreliable sections: {len(report.issues)}")
    if report.used_fallback:
        console.print("[yellow]Network unavailable; local fallback catalog retained.[/yellow]")
    elif report.used_cache:
        console.print("[yellow]Network unavailable; cached HTML used.[/yellow]")
    return 0


def _elapsed_seconds(state) -> int:
    started = datetime.fromisoformat(state.started_at)
    return max(0, math.floor((datetime.now(UTC) - started).total_seconds()))


def _format_duration(seconds: int) -> str:
    hours, remainder = divmod(max(0, seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _remaining_label(state) -> str:
    if state.mode == "practice" or not state.duration_seconds:
        return "unlimited"
    return _format_duration(state.duration_seconds - _elapsed_seconds(state))


def status_command(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="status")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    args = parser.parse_args(argv)
    workspace = args.workspace.expanduser().resolve()
    try:
        state = load_state(workspace)
    except SessionError as exc:
        console.print(f"[red]{exc}[/red]")
        return 2
    table = Table(show_header=False)
    rows = (
        ("Login", state.login),
        ("Mode", state.mode),
        ("Score", f"{state.score}/100"),
        (
            "Progress",
            f"{min(state.current_index + 1, len(state.selected_exercises))}"
            f"/{len(state.selected_exercises)} exercises",
        ),
        ("Current exercise", state.current_exercise or "complete"),
        ("Current level", str(state.current_level)),
        ("Elapsed time", _format_duration(_elapsed_seconds(state))),
        ("Remaining time", _remaining_label(state)),
        ("Pushed commit", latest_pushed_commit(workspace) or "none"),
        (
            "Attempts",
            str(sum(state.attempt_counts.values())),
        ),
        ("Cooldown", f"{remaining_cooldown(state)} seconds"),
        ("Passed exercises", ", ".join(state.passed_exercises) or "none"),
        ("Finished", "yes" if state.finished else "no"),
    )
    for label, value in rows:
        table.add_row(label, value)
    console.print(table)
    event(workspace, "status_called")
    return 0


def finish_command(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="finish")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    workspace = args.workspace.expanduser().resolve()
    try:
        state = load_state(workspace)
    except SessionError as exc:
        console.print(f"[red]{exc}[/red]")
        return 2
    if not args.yes:
        answer = input("Finish this exam? [y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            console.print("Exam continues.")
            return 1
    if not state.finished:
        state.finished = True
        state.finished_at = datetime.now(UTC).isoformat()
        save_state(workspace, state)
        event(workspace, "session_finish", final_score=state.score)
    console.print(f"Exam finished. Final score: {state.score}/100")
    return 0


def reset_command(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="exam-reset")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    parser.add_argument("--mode", choices=("exam", "practice"), default="exam")
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    workspace = args.workspace.expanduser().resolve()
    if workspace.exists() and not args.yes:
        answer = input(
            "Archive this session and create a fresh exam? [y/N] "
        ).strip().lower()
        if answer not in {"y", "yes"}:
            console.print("Reset cancelled.")
            return 1
    archive: Path | None = None
    if workspace.exists():
        try:
            state = load_state(workspace)
            suffix = state.session_id.split("-", 1)[0]
        except SessionError:
            suffix = "unknown"
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        archive = workspace.with_name(f"{workspace.name}-archive-{stamp}-{suffix}")
        if archive.exists():
            console.print(f"[red]Archive target already exists: {archive}[/red]")
            return 2
        shutil.move(str(workspace), str(archive))
    create_workspace(workspace, mode=args.mode)
    if archive:
        console.print(f"Previous session archived at: {archive}")
    console.print(f"Fresh {args.mode} session created at: {workspace}")
    return 0
