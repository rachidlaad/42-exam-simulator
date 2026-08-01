"""Console entry points."""

from __future__ import annotations

import argparse
from collections import Counter
import getpass
import os
import math
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence

from rich.console import Console
from rich.table import Table
from rich.text import Text

from .auth import authenticate
from .catalog import get_exercise
from .config import exam_format_config, points_for_level
from .cooldown import CooldownActive, remaining_cooldown
from .grader import grade_pushed
from .git_server import latest_pushed_commit
from .importer import DEFAULT_URL, import_subjects
from .session import SessionError, SessionLocked, load_state, save_state
from .sandbox import SandboxUnavailable
from .traces import event, grading_results
from .workspace import create_workspace

console = Console()

DIFFICULTY_LABELS = {
    1: "Beginner",
    2: "Intermediate",
    3: "Advanced",
    4: "Expert",
    5: "Master",
    6: "Extreme",
}


def default_workspace() -> Path:
    configured = os.environ.get("EXAM_SIMULATOR_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    current = Path.cwd().resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".exam" / "state.json").is_file():
            return candidate
    return current / "exam"


def _add_hard_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-hard",
        "--hard",
        dest="minimum_level",
        type=int,
        choices=(1, 2, 3, 4, 5, 6),
        nargs="?",
        const=3,
        metavar="N",
        help="use only exercises from Level N and above (default: 3)",
    )


def _add_final_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-final",
        "--final",
        action="store_true",
        help="start the 8-hour, 20-exercise final exam",
    )


def _add_onlycatalog_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-onlycatalog",
        "--onlycatalog",
        action="store_true",
        help="select exercises only from the original reviewed catalog",
    )


def _add_timeoff_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-timeoff",
        "--timeoff",
        action="store_true",
        help="disable the session deadline",
    )


def examshell(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="examshell")
    parser.add_argument("--mode", choices=("exam", "practice"), default="exam")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    parser.add_argument(
        "--exercise", help="select/skip to an exercise in practice mode"
    )
    _add_hard_option(parser)
    _add_timeoff_option(parser)
    _add_final_option(parser)
    _add_onlycatalog_option(parser)
    args = parser.parse_args(argv)

    requested_format = "final" if args.final else "standard"
    if args.minimum_level is not None:
        maximum_level = 6 if args.final and not args.onlycatalog else 4
        minimum_level = 3 if args.final else 1
        if not minimum_level <= args.minimum_level <= maximum_level:
            parser.error(
                f"-hard must be between {minimum_level} and {maximum_level} "
                f"for the {requested_format} exam"
            )

    login = input("login: ")
    password = getpass.getpass("password: ")
    if not authenticate(login, password):
        console.print("[red]Authentication failed.[/red]")
        return 1

    workspace = args.workspace.expanduser().resolve()
    try:
        state = load_state(workspace)
    except SessionError:
        create_workspace(
            workspace,
            login=login,
            mode=args.mode,
            minimum_level=args.minimum_level or (3 if args.final else 1),
            time_limit_enabled=not args.timeoff,
            exam_format=requested_format,
            catalog_only=args.onlycatalog,
        )
        state = load_state(workspace)
    if args.final and state.exam_format != "final":
        console.print(
            "[red]This workspace contains a standard exam and was not "
            "overwritten. Run `exam-reset -final -hard --yes` in this "
            "workspace, or start the final exam in a separate workspace.[/red]"
        )
        return 2
    if args.onlycatalog and not state.catalog_only:
        console.print(
            "[red]This workspace uses the expanded exercise pool and was not "
            "overwritten. Run `exam-reset -final -hard -onlycatalog --yes`, "
            "or start the catalog-only exam in a separate workspace.[/red]"
        )
        return 2
    if (
        args.minimum_level is not None
        and state.minimum_level != args.minimum_level
    ):
        console.print(
            "[red]This workspace already contains a "
            f"Level {state.minimum_level}+ session. It was not overwritten. "
            f"Run `exam-reset -hard {args.minimum_level} --yes` in this "
            "workspace to archive it and start the requested difficulty.[/red]"
        )
        return 2
    if (
        args.timeoff
        and state.mode == "exam"
        and state.duration_seconds
        and not state.finished
    ):
        state.duration_seconds = 0
        save_state(workspace, state)
        event(workspace, "timer_disabled", source="examshell")
    session_config = exam_format_config(state.exam_format)
    expected_count = int(session_config.get("exercises_per_exam", 10))
    if state.mode == "exam" and len(state.selected_exercises) != expected_count:
        console.print(
            "[yellow]This workspace uses the legacy exam format. "
            "Run `exam-reset --yes` to archive it and start the "
            f"{expected_count}-exercise {state.exam_format} exam.[/yellow]"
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
        expected_exercise_format = (
            "standard" if state.catalog_only else state.exam_format
        )
        if exercise.exam_format != expected_exercise_format:
            console.print(
                f"[red]{exercise.id} belongs to the {exercise.exam_format} "
                f"catalog, not this {state.exam_format} session.[/red]"
            )
            return 2
        if exercise.level < state.minimum_level:
            console.print(
                f"[red]{exercise.id} is below this session's minimum "
                f"difficulty (Level {state.minimum_level}).[/red]"
            )
            return 2
        state.current_exercise = exercise.id
        state.current_level = exercise.level
        state.current_index = 0
        state.selected_exercises = [exercise.id]
        state.finished = False
        save_state(workspace, state)

    console.print("[green]Authentication successful.[/green]")
    console.print(f"Format: {state.exam_format}")
    console.print(
        f"Exercise pool: {'original catalog' if state.catalog_only else 'expanded'}"
    )
    console.print(f"Score: {state.score}/{state.score_target}")
    console.print(
        f"Exam level: {min(state.current_index + 1, len(state.selected_exercises))}"
        f"/{len(state.selected_exercises)}"
    )
    console.print(
        f"Difficulty: {DIFFICULTY_LABELS.get(state.current_level, 'Unknown')} "
        f"({state.current_level}/{6 if state.exam_format == 'final' else 4})"
    )
    console.print(
        "Minimum difficulty: "
        f"{DIFFICULTY_LABELS.get(state.minimum_level, 'Unknown')} "
        f"({state.minimum_level}/{6 if state.exam_format == 'final' else 4})"
    )
    console.print(
        f"Timer: {'enabled' if state.duration_seconds else 'disabled'}"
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
    if result.detail:
        console.print("[bold]Failure diagnostics[/bold]")
        console.print(result.detail, style="dim", markup=False)
    return 1


def grademe_main() -> None:
    raise SystemExit(grademe())


def status_main() -> None:
    raise SystemExit(status_command())


def finish_main() -> None:
    raise SystemExit(finish_command(prog="finish"))


def finished_main() -> None:
    raise SystemExit(finish_command(prog="finished"))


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
    results = grading_results(workspace)
    failures = [record for record in results if not record.get("accepted")]
    failure_reasons = Counter(record["reason"] for record in failures)
    total_attempts = sum(state.attempt_counts.values())
    total_failures = max(total_attempts - len(state.passed_exercises), len(failures))
    current_attempts = (
        state.attempt_counts.get(state.current_exercise, 0)
        if state.current_exercise
        else 0
    )
    cooldown_seconds = remaining_cooldown(state)
    cooldown_minutes, cooldown_remainder = divmod(cooldown_seconds, 60)

    table = Table(title="Exam status", show_header=False)
    rows = (
        ("Login", state.login),
        ("Mode", state.mode),
        ("Format", state.exam_format),
        (
            "Exercise pool",
            "original catalog" if state.catalog_only else "expanded",
        ),
        (
            "Minimum difficulty",
            f"{DIFFICULTY_LABELS.get(state.minimum_level, 'Unknown')} "
            f"({state.minimum_level}/{6 if state.exam_format == 'final' else 4})",
        ),
        ("Timer", "enabled" if state.duration_seconds else "disabled"),
        ("Points", f"{state.score}/{state.score_target}"),
        (
            "Progress",
            f"{min(state.current_index + 1, len(state.selected_exercises))}"
            f"/{len(state.selected_exercises)} exercises",
        ),
        ("Current exercise", state.current_exercise or "complete"),
        (
            "Exam level",
            f"Level {min(state.current_index + 1, len(state.selected_exercises))} "
            f"of {len(state.selected_exercises)}",
        ),
        (
            "Difficulty",
            f"{DIFFICULTY_LABELS.get(state.current_level, 'Unknown')} "
            f"({state.current_level}/{6 if state.exam_format == 'final' else 4})",
        ),
        ("Elapsed time", _format_duration(_elapsed_seconds(state))),
        ("Remaining time", _remaining_label(state)),
        ("Pushed commit", latest_pushed_commit(workspace) or "none"),
        ("Total grading attempts", str(total_attempts)),
        ("Total failed attempts", str(total_failures)),
        ("Current exercise attempts", str(current_attempts)),
        ("Consecutive failures", str(state.consecutive_failures)),
        ("Cooldown", f"{cooldown_minutes:02d}:{cooldown_remainder:02d}"),
        (
            "Last grading result",
            results[-1]["reason"] if results else "none",
        ),
        ("Finished", "yes" if state.finished else "no"),
    )
    for label, value in rows:
        table.add_row(label, value)
    console.print(table)

    failure_table = Table(title="Failure summary")
    failure_table.add_column("Reason")
    failure_table.add_column("Count", justify="right")
    if failure_reasons:
        preferred_order = (
            "compilation error",
            "forbidden function",
            "wrong output",
            "timeout",
            "runtime error",
        )
        for reason in preferred_order:
            if failure_reasons[reason]:
                failure_table.add_row(reason, str(failure_reasons[reason]))
        for reason in sorted(set(failure_reasons) - set(preferred_order)):
            failure_table.add_row(reason, str(failure_reasons[reason]))
    else:
        failure_table.add_row("No failed grading attempts", "0")
    console.print(failure_table)

    if failures:
        latest_failure = failures[-1]
        latest_table = Table(title="Most recent failed attempt", show_header=False)
        latest_table.add_row("Exercise", str(latest_failure.get("exercise", "unknown")))
        latest_table.add_row("Reason", str(latest_failure["reason"]))
        latest_table.add_row(
            "Diagnostics",
            Text(
                str(latest_failure.get("detail") or "No diagnostic detail recorded"),
                style="dim",
            ),
        )
        console.print(latest_table)

    history_table = Table(title="Previous exercises")
    history_table.add_column("Exam level", justify="right")
    history_table.add_column("Exercise")
    history_table.add_column("Difficulty")
    history_table.add_column("Points", justify="right")
    history_table.add_column("Attempts", justify="right")
    history_table.add_column("Failures", justify="right")
    if state.passed_exercises:
        for exam_level, exercise_id in enumerate(state.passed_exercises, start=1):
            exercise = get_exercise(exercise_id)
            attempts = state.attempt_counts.get(exercise_id, 1)
            history_table.add_row(
                str(exam_level),
                exercise_id,
                DIFFICULTY_LABELS.get(exercise.level, "Unknown"),
                str(points_for_level(state.exam_format, exercise.level)),
                str(attempts),
                str(max(0, attempts - 1)),
            )
    else:
        history_table.add_row("-", "No exercises passed yet", "-", "0", "0", "0")
    console.print(history_table)
    event(workspace, "status_called")
    return 0


def finish_command(
    argv: Sequence[str] | None = None, *, prog: str = "finished"
) -> int:
    parser = argparse.ArgumentParser(prog=prog)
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
    console.print(
        f"Exam finished. Final score: {state.score}/{state.score_target}"
    )
    return 0


def reset_command(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="exam-reset")
    parser.add_argument("--workspace", type=Path, default=default_workspace())
    parser.add_argument("--mode", choices=("exam", "practice"), default="exam")
    parser.add_argument("--yes", action="store_true")
    _add_hard_option(parser)
    _add_timeoff_option(parser)
    _add_final_option(parser)
    _add_onlycatalog_option(parser)
    args = parser.parse_args(argv)
    workspace = args.workspace.expanduser().resolve()
    minimum_level = args.minimum_level
    timer_off = args.timeoff
    exam_format = "final" if args.final else "standard"
    catalog_only = args.onlycatalog
    if minimum_level is not None:
        allowed_levels = (
            {3, 4, 5, 6}
            if args.final and not catalog_only
            else {3, 4}
            if args.final
            else {1, 2, 3, 4}
        )
        if minimum_level not in allowed_levels:
            parser.error(
                f"-hard must be between {min(allowed_levels)} and "
                f"{max(allowed_levels)} for the {exam_format} exam"
            )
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
            if minimum_level is None and not args.final:
                minimum_level = state.minimum_level
            if not args.final:
                exam_format = state.exam_format
                if not args.onlycatalog:
                    catalog_only = state.catalog_only
            if (
                not timer_off
                and state.mode == "exam"
                and not state.duration_seconds
            ):
                timer_off = True
        except SessionError:
            suffix = "unknown"
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        archive = workspace.with_name(f"{workspace.name}-archive-{stamp}-{suffix}")
        if archive.exists():
            console.print(f"[red]Archive target already exists: {archive}[/red]")
            return 2
        shutil.move(str(workspace), str(archive))
    create_workspace(
        workspace,
        mode=args.mode,
        minimum_level=minimum_level or (3 if exam_format == "final" else 1),
        time_limit_enabled=not timer_off,
        exam_format=exam_format,
        catalog_only=catalog_only,
    )
    if archive:
        console.print(f"Previous session archived at: {archive}")
    console.print(
        f"Fresh {exam_format} {args.mode} session using "
        f"{'the original catalog' if catalog_only else 'the expanded pool'} "
        f"at Level "
        f"{minimum_level or (3 if exam_format == 'final' else 1)}+ with timer "
        f"{'disabled' if timer_off else 'enabled'} in: {workspace}"
    )
    return 0
