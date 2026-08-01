"""Grade the latest pushed snapshot, never the student working tree."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .allowed_functions import validate_submission
from .catalog import get_exercise, get_subject
from .compiler import compile_program, run_program
from .config import exam_format_config, points_for_level, runtime_temp_root
from .cooldown import apply_failure_cooldown, clear_cooldown, ensure_no_cooldown
from .diagnostics import (
    compiler_diagnostic,
    format_test_failures,
    runtime_diagnostic,
    stdout_mismatch_diagnostic,
)
from .function_tests import harnesses
from .final_catalog import final_program_tests, final_test_labels, is_final_exercise
from .git_server import GitError, clone_latest_pushed
from .models import Exercise
from .session import (
    ExamExpired,
    SessionError,
    SessionFinished,
    SubmissionUnavailable,
    load_state,
    save_state,
    session_lock,
)
from .traces import event, git, grading
from .workspace import expose_subject

ALLOWED_REASONS = {
    "compilation error",
    "forbidden function",
    "wrong output",
    "timeout",
    "runtime error",
    "accepted",
}

def _out(text: str) -> bytes:
    return text.encode()


def _repeat_alpha(text: str) -> str:
    return "".join(
        character
        * (
            ord(character.lower()) - ord("a") + 1
            if character.isascii() and character.isalpha()
            else 1
        )
        for character in text
    )


def _toggle_case(text: str) -> str:
    return "".join(
        character.lower()
        if "A" <= character <= "Z"
        else character.upper()
        if "a" <= character <= "z"
        else character
        for character in text
    )


def _rotate(text: str, amount: int) -> str:
    result = []
    for character in text:
        if "a" <= character <= "z":
            result.append(chr((ord(character) - 97 + amount) % 26 + 97))
        elif "A" <= character <= "Z":
            result.append(chr((ord(character) - 65 + amount) % 26 + 65))
        else:
            result.append(character)
    return "".join(result)


def _mirror(text: str) -> str:
    return "".join(
        chr(ord("z") - (ord(character) - ord("a")))
        if "a" <= character <= "z"
        else chr(ord("Z") - (ord(character) - ord("A")))
        if "A" <= character <= "Z"
        else character
        for character in text
    )


def _first_word(text: str) -> str:
    words = text.replace("\t", " ").split()
    return words[0] if words else ""


def _last_word(text: str) -> str:
    words = text.replace("\t", " ").split()
    return words[-1] if words else ""


def _inter(first: str, second: str) -> str:
    return "".join(
        character
        for index, character in enumerate(first)
        if character in second and character not in first[:index]
    )


def _union(first: str, second: str) -> str:
    combined = first + second
    return "".join(
        character
        for index, character in enumerate(combined)
        if character not in combined[:index]
    )


def _is_subsequence(needle: str, haystack: str) -> bool:
    index = 0
    for character in haystack:
        if index < len(needle) and needle[index] == character:
            index += 1
    return index == len(needle)


def _prime_sum(limit: int) -> int:
    total = 0
    for number in range(2, limit + 1):
        if all(number % divisor for divisor in range(2, int(number**0.5) + 1)):
            total += number
    return total


def _words(text: str) -> list[str]:
    return text.replace("\t", " ").split()


def _capitalize_words(text: str, *, last: bool) -> str:
    lowered = "".join(
        character.lower() if character.isascii() and character.isalpha() else character
        for character in text
    )
    result = list(lowered)
    for index, character in enumerate(result):
        if not character.isascii() or not character.isalpha():
            continue
        boundary = (
            index + 1 == len(result) or result[index + 1] in " \t"
            if last
            else index == 0 or result[index - 1] in " \t"
        )
        if boundary:
            result[index] = character.upper()
    return "".join(result)


def _prime_factors(value: int) -> str:
    if value == 1:
        return "1"
    factors: list[str] = []
    divisor = 2
    while divisor * divisor <= value:
        while value % divisor == 0:
            factors.append(str(divisor))
            value //= divisor
        divisor += 1
    if value > 1:
        factors.append(str(value))
    return "*".join(factors)


def _multiplication_table(value: int) -> str:
    return "".join(
        f"{factor} x {value} = {factor * value}\n" for factor in range(1, 10)
    )


PROGRAM_TESTS: dict[str, list[tuple[list[str], bytes]]] = {
    "hello_exam": [([], b"Hello Exam!\n")],
    "echo_arg": [([], b"\n"), (["Piscine"], b"Piscine\n")],
    "sign_label": [
        (["-42"], b"negative\n"),
        (["0"], b"zero\n"),
        (["2147483647"], b"positive\n"),
    ],
    "countdown_exam": [([], b"9876543210\n")],
    "aff_a": [
        ([], b"a\n"),
        (["zz sent le poney"], b"\n"),
        (["Piscine a"], b"a\n"),
        (["a", "b"], b"a\n"),
    ],
    "ft_countdown": [([], b"9876543210\n")],
    "hello": [([], b"Hello World!\n")],
    "maff_alpha": [([], b"aBcDeFgHiJkLmNoPqRsTuVwXyZ\n")],
    "aff_first_param": [
        ([], b"\n"),
        (["first", "second"], b"first\n"),
        ([""], b"\n"),
    ],
    "aff_last_param": [
        ([], b"\n"),
        (["first", "last"], b"last\n"),
        ([""], b"\n"),
    ],
    "maff_revalpha": [([], b"zYxWvUtSrQpOnMlKjIhGfEdCbA\n")],
    "only_a": [([], b"a")],
    "only_z": [([], b"z")],
    "aff_z": [
        ([], b"z\n"),
        (["abc"], b"z\n"),
        (["zebra"], b"z\n"),
        (["a", "z"], b"z\n"),
    ],
    "repeat_alpha": [
        ([], b"\n"),
        (["abc"], b"abbccc\n"),
        (["Alex."], _out(_repeat_alpha("Alex.") + "\n")),
        ([""], b"\n"),
    ],
    "search_and_replace": [
        ([], b"\n"),
        (["zaz", "a", "o"], b"zoz\n"),
        (["zaz", "r", "u"], b"zaz\n"),
        (["zaz", "art", "zul"], b"\n"),
    ],
    "ulstr": [
        ([], b"\n"),
        (["AbC 42!"], _out(_toggle_case("AbC 42!") + "\n")),
        ([""], b"\n"),
    ],
    "rot_13": [
        ([], b"\n"),
        (["abc"], b"nop\n"),
        (["My horse is Amazing."], _out(_rotate("My horse is Amazing.", 13) + "\n")),
    ],
    "first_word": [
        ([], b"\n"),
        (["FOR PONY"], b"FOR\n"),
        (["\t  lorem,ipsum  "], b"lorem,ipsum\n"),
        (["   "], b"\n"),
    ],
    "rev_print": [
        ([], b"\n"),
        (["dub0 a POIL"], b"LIOP a 0bud\n"),
        ([""], b"\n"),
    ],
    "rotone": [
        ([], b"\n"),
        (["abc xyz Z"], b"bcd yza A\n"),
        ([""], b"\n"),
    ],
    "inter": [
        ([], b"\n"),
        (["padinton", "paqefwtdjetyiytjneytjoeyjnejeyj"], b"padinto\n"),
        (["aabbcc", "cad"], b"ac\n"),
    ],
    "last_word": [
        ([], b"\n"),
        (["FOR PONY"], b"PONY\n"),
        (["  lorem,ipsum  "], b"lorem,ipsum\n"),
        (["\t \t"], b"\n"),
    ],
    "union": [
        ([], b"\n"),
        (["zpadinton", "paqefwtdjetyiytjneytjoeyjnejeyj"], b"zpadintoqefwjy\n"),
        (["aabb", "bccd"], b"abcd\n"),
    ],
    "alpha_mirror": [
        ([], b"\n"),
        (["abc XYZ!"], _out(_mirror("abc XYZ!") + "\n")),
        ([""], b"\n"),
    ],
    "wdmatch": [
        ([], b"\n"),
        (["faya", "fgvvfdxcacpolhyghbreda"], b"faya\n"),
        (["faya", "fgvvfdxcacpolhyghbred"], b"\n"),
        (["", "anything"], b"\n"),
    ],
    "add_prime_sum": [
        ([], b"0\n"),
        (["-5"], b"0\n"),
        (["1"], b"0\n"),
        (["5"], _out(f"{_prime_sum(5)}\n")),
        (["100"], _out(f"{_prime_sum(100)}\n")),
    ],
    "epur_str": [
        ([], b"\n"),
        ([" seulement \t la c'est      plus dur "], b"seulement la c'est plus dur\n"),
        ([""], b"\n"),
    ],
    "hidenp": [
        ([], b"\n"),
        (["abc", "2altrb53c.sse"], b"1\n"),
        (["abc", "btarc"], b"0\n"),
        (["", "anything"], b"1\n"),
    ],
    "pgcd": [
        ([], b"\n"),
        (["42", "12"], b"6\n"),
        (["17", "3"], b"1\n"),
        (["144", "60"], b"12\n"),
    ],
    "print_hex": [
        ([], b"\n"),
        (["0"], b"0\n"),
        (["255"], b"ff\n"),
        (["5156454"], b"4eae66\n"),
    ],
    "rstr_capitalizer": [
        ([], b"\n"),
        (
            ["Premier PETIT TesT"],
            _out(_capitalize_words("Premier PETIT TesT", last=True) + "\n"),
        ),
        (
            ["un TEST", "DEUX mots"],
            _out(
                _capitalize_words("un TEST", last=True)
                + "\n"
                + _capitalize_words("DEUX mots", last=True)
                + "\n"
            ),
        ),
    ],
    "expand_str": [
        ([], b"\n"),
        ([" seulement \t la c'est      plus dur "], b"seulement   la   c'est   plus   dur\n"),
        ([""], b"\n"),
    ],
    "tab_mult": [
        ([], b"\n"),
        (["9"], _out(_multiplication_table(9))),
        (["19"], _out(_multiplication_table(19))),
    ],
    "paramsum": [
        ([], b"0\n"),
        (["1", "2", "3", "5", "7", "24"], b"6\n"),
    ],
    "str_capitalizer": [
        ([], b"\n"),
        (
            ["Premier PETIT TesT"],
            _out(_capitalize_words("Premier PETIT TesT", last=False) + "\n"),
        ),
        (
            ["un TEST", "DEUX mots"],
            _out(
                _capitalize_words("un TEST", last=False)
                + "\n"
                + _capitalize_words("DEUX mots", last=False)
                + "\n"
            ),
        ),
    ],
    "fprime": [
        ([], b"\n"),
        (["1"], b"1\n"),
        (["42"], b"2*3*7\n"),
        (["225225"], _out(_prime_factors(225225) + "\n")),
    ],
    "rev_wstr": [
        ([], b"\n"),
        (["first", "second"], b"\n"),
        ([""], b"\n"),
        (["single"], b"single\n"),
        (["one two"], b"two one\n"),
        (["il contempla le mont"], b"mont le contempla il\n"),
        (["abcdefghijklm"], b"abcdefghijklm\n"),
        (
            ["x" * 512 + " tail"],
            _out("tail " + "x" * 512 + "\n"),
        ),
    ],
    "rostring": [
        ([], b"\n"),
        (["abc   "], b"abc\n"),
        (
            ["Que la      lumiere soit et la lumiere fut"],
            b"la lumiere soit et la lumiere fut Que\n",
        ),
        (["     AkjhZ zLKIJz , 23y"], b"zLKIJz , 23y AkjhZ\n"),
    ],
}

PROGRAM_TEST_LABELS: dict[str, list[str]] = {
    "rev_wstr": [
        "missing argument",
        "too many arguments",
        "empty string",
        "single word",
        "two words",
        "standard sentence",
        "single long word",
        "long-input stress case",
    ],
}


@dataclass(frozen=True)
class GradeResult:
    accepted: bool
    reason: str
    commit: str | None = None
    detail: str | None = None

    def __post_init__(self) -> None:
        if self.reason not in ALLOWED_REASONS:
            raise ValueError(f"Unsupported public grading reason: {self.reason}")


def grade_snapshot(snapshot: Path, exercise: Exercise) -> GradeResult:
    assignment = snapshot / exercise.assignment_name
    if not assignment.is_dir() or assignment.is_symlink():
        return GradeResult(
            False,
            "compilation error",
            detail=(
                f"required submission folder is missing or invalid: "
                f"{exercise.assignment_name}/"
            ),
        )
    missing_files = [
        name
        for name in exercise.expected_files
        if not (assignment / name).is_file() or (assignment / name).is_symlink()
    ]
    if missing_files:
        return GradeResult(
            False,
            "compilation error",
            detail="missing or invalid required file(s): " + ", ".join(missing_files),
        )
    validation = validate_submission(assignment, exercise)
    if not validation.valid:
        detail = validation.detail
        if not detail and validation.symbol:
            detail = f"forbidden symbol or source construct: {validation.symbol}"
        return GradeResult(False, validation.reason, detail=detail)

    if exercise.type == "function":
        return _grade_function(assignment, exercise)
    return _grade_program(assignment, exercise)


def _grade_program(assignment: Path, exercise: Exercise) -> GradeResult:
    test_cases = PROGRAM_TESTS.get(exercise.id)
    if is_final_exercise(exercise.id):
        test_cases = list(final_program_tests(exercise.id))
    if not test_cases:
        raise SessionError(
            f"Internal grader configuration error: no tests for {exercise.id}"
        )
    with tempfile.TemporaryDirectory(
        prefix="exam-build-", dir=runtime_temp_root()
    ) as temporary_name:
        build = Path(temporary_name)
        executable = build / "submission"
        compiled = compile_program(
            assignment,
            exercise.expected_files,
            executable,
            memory_limit_mb=max(256, exercise.memory_limit_mb * 4),
        )
        if compiled.timed_out or compiled.returncode:
            return GradeResult(
                False,
                "compilation error",
                detail=compiler_diagnostic(
                    compiled,
                    exercise.expected_files,
                    source_paths=[
                        assignment / filename for filename in exercise.expected_files
                    ],
                ),
            )

        failures: list[tuple[str, str, str]] = []
        total = len(test_cases)
        for index, (arguments, expected_stdout) in enumerate(test_cases, start=1):
            label = _program_test_label(exercise.id, index)
            group = f"test {index}/{total}" + (f" ({label})" if label else "")
            executed = run_program(
                executable,
                arguments,
                timeout_seconds=exercise.timeout_seconds,
                memory_limit_mb=exercise.memory_limit_mb,
            )
            if executed.timed_out:
                failures.append(
                    (
                        group,
                        "timeout",
                        f"exceeded {exercise.timeout_seconds:g}s limit",
                    )
                )
                continue
            if executed.returncode:
                failures.append(
                    (
                        group,
                        "runtime error",
                        runtime_diagnostic(executed.returncode, executed.stderr),
                    )
                )
                continue
            if executed.stdout != expected_stdout:
                failures.append(
                    (
                        group,
                        "wrong output",
                        stdout_mismatch_diagnostic(
                            executed.stdout,
                            expected_stdout,
                        ),
                    )
                )
        if failures:
            return GradeResult(
                False,
                _overall_failure_reason(failures),
                detail=format_test_failures(failures, total),
            )
    return GradeResult(True, "accepted")


def _program_test_label(exercise_id: str, one_based_index: int) -> str | None:
    labels = (
        final_test_labels(exercise_id)
        if is_final_exercise(exercise_id)
        else PROGRAM_TEST_LABELS.get(exercise_id, [])
    )
    if one_based_index > len(labels):
        return None
    return labels[one_based_index - 1]


def _grade_function(assignment: Path, exercise: Exercise) -> GradeResult:
    cases = harnesses(exercise.id)
    if not cases:
        raise SessionError(
            f"Internal grader configuration error: no tests for {exercise.id}"
        )
    failures: list[tuple[str, str, str]] = []
    total = len(cases)
    for index, case in enumerate(cases, start=1):
        group = f"group {index}/{total} ({case.group})"
        with tempfile.TemporaryDirectory(
            prefix="exam-build-", dir=runtime_temp_root()
        ) as temporary_name:
            build = Path(temporary_name)
            executable = build / "submission"
            compiled = compile_program(
                assignment,
                exercise.expected_files,
                executable,
                harness_source=case.source,
                linker_flags=case.linker_flags,
            )
            if compiled.timed_out or compiled.returncode:
                failures.append(
                    (
                        group,
                        "compilation error",
                        compiler_diagnostic(
                            compiled,
                            exercise.expected_files,
                            source_paths=[
                                assignment / filename
                                for filename in exercise.expected_files
                            ],
                        ),
                    )
                )
                continue
            executed = run_program(
                executable,
                [],
                timeout_seconds=exercise.timeout_seconds,
                memory_limit_mb=exercise.memory_limit_mb,
            )
            if executed.timed_out:
                failures.append(
                    (
                        group,
                        "timeout",
                        f"exceeded {exercise.timeout_seconds:g}s limit",
                    )
                )
                continue
            if executed.returncode < 0 or executed.returncode >= 128:
                failures.append(
                    (
                        group,
                        "runtime error",
                        runtime_diagnostic(executed.returncode, executed.stderr),
                    )
                )
                continue
            if executed.returncode:
                failures.append(
                    (
                        group,
                        "wrong output",
                        f"hidden assertions failed (exit status "
                        f"{executed.returncode})",
                    )
                )
                continue
            if executed.stdout != case.expected_stdout:
                failures.append(
                    (
                        group,
                        "wrong output",
                        stdout_mismatch_diagnostic(
                            executed.stdout,
                            case.expected_stdout,
                        ),
                    )
                )
    if failures:
        return GradeResult(
            False,
            _overall_failure_reason(failures),
            detail=format_test_failures(failures, total),
        )
    return GradeResult(True, "accepted")


def _overall_failure_reason(failures: list[tuple[str, str, str]]) -> str:
    reasons = {reason for _, reason, _ in failures}
    for reason in (
        "compilation error",
        "timeout",
        "runtime error",
        "wrong output",
    ):
        if reason in reasons:
            return reason
    raise ValueError("No supported failure reason was recorded")


def grade_pushed(workspace: Path) -> GradeResult:
    with session_lock(workspace):
        state = load_state(workspace)
        session_config = exam_format_config(state.exam_format)
        expected_count = int(session_config.get("exercises_per_exam", 10))
        if state.mode == "exam" and len(state.selected_exercises) != expected_count:
            raise SessionError(
                "Legacy exam workspace detected; run exam-reset --yes "
                f"to start the {expected_count}-exercise {state.exam_format} format"
            )
        if not state.current_exercise:
            raise SessionFinished("This exam is already complete; nothing was graded")
        if state.finished:
            if state.mode == "exam" and _finished_at_deadline(state):
                grading(
                    workspace,
                    "grading_attempt_blocked",
                    exercise=state.current_exercise,
                    reason="exam time expired",
                )
                raise ExamExpired(
                    "Exam time expired. The pushed submission was not graded, "
                    "and no failed attempt or cooldown was recorded."
                )
            raise SessionFinished(
                "This exam session is already finished; nothing was graded"
            )
        if state.mode == "exam" and _exam_time_expired(state):
            state.finished = True
            state.finished_at = datetime.now(UTC).isoformat()
            save_state(workspace, state)
            event(workspace, "session_finish", reason="time_expired", final_score=state.score)
            grading(
                workspace,
                "grading_attempt_blocked",
                exercise=state.current_exercise,
                reason="exam time expired",
            )
            raise ExamExpired(
                "Exam time expired. The pushed submission was not graded, "
                "and no failed attempt or cooldown was recorded."
            )
        if state.mode == "exam":
            ensure_no_cooldown(state)
        exercise = get_exercise(state.current_exercise)
        commit: str | None = None
        try:
            with clone_latest_pushed(workspace) as snapshot:
                commit = snapshot.commit
                git(workspace, "commit_graded", commit=commit, exercise=exercise.id)
                result = grade_snapshot(snapshot.path, exercise)
                result = GradeResult(
                    result.accepted, result.reason, snapshot.commit, result.detail
                )
        except GitError as exc:
            grading(
                workspace,
                "grading_attempt_blocked",
                exercise=exercise.id,
                reason="pushed submission unavailable",
            )
            raise SubmissionUnavailable(
                "No pushed submission is available to grade. Commit your work, "
                "push it to origin/main, then run grademe again."
            ) from exc

        now = datetime.now(UTC)
        state.last_graded_commit = commit
        state.last_grading_time = now.isoformat()
        state.attempt_counts[exercise.id] = (
            state.attempt_counts.get(exercise.id, 0) + 1
        )
        grading(
            workspace,
            "grading_result",
            exercise=exercise.id,
            commit=commit,
            reason=result.reason,
            accepted=result.accepted,
            detail=result.detail,
        )
        grading(
            workspace,
            "compilation_result",
            exercise=exercise.id,
            commit=commit,
            result="failed" if result.reason == "compilation error" else "passed",
        )
        if result.accepted:
            _accept_exercise(workspace, state, exercise.id)
        else:
            state.consecutive_failures += 1
            delay = apply_failure_cooldown(state, now=now) if state.mode == "exam" else 0
            event(
                workspace,
                "cooldown_applied",
                seconds=delay,
                consecutive_failures=state.consecutive_failures,
            )
        save_state(workspace, state)
        return result


def _accept_exercise(workspace: Path, state, exercise_id: str) -> None:
    clear_cooldown(state)
    if exercise_id not in state.passed_exercises:
        state.passed_exercises.append(exercise_id)
    old_score = state.score
    state.score = min(
        state.score_target,
        state.score + points_for_level(state.exam_format, state.current_level),
    )
    event(
        workspace,
        "exercise_pass",
        exercise=exercise_id,
        level=state.current_level,
    )
    event(workspace, "score_change", old=old_score, new=state.score)
    if (
        state.score >= state.score_target
        or state.current_index >= len(state.selected_exercises) - 1
    ):
        state.current_exercise = ""
        state.finished = True
        state.finished_at = datetime.now(UTC).isoformat()
        event(workspace, "session_finish", reason="score_reached", final_score=state.score)
        return
    state.current_index += 1
    state.current_exercise = state.selected_exercises[state.current_index]
    next_exercise = get_exercise(state.current_exercise)
    state.current_level = next_exercise.level
    expose_subject(workspace, next_exercise, get_subject(next_exercise.id))
    event(
        workspace,
        "exercise_unlocked",
        exercise=next_exercise.id,
        level=state.current_level,
    )


def _exam_deadline(state) -> datetime | None:
    if not state.duration_seconds:
        return None
    started = datetime.fromisoformat(state.started_at)
    return started + timedelta(seconds=state.duration_seconds)


def _exam_time_expired(state) -> bool:
    deadline = _exam_deadline(state)
    return deadline is not None and datetime.now(UTC) >= deadline


def _finished_at_deadline(state) -> bool:
    deadline = _exam_deadline(state)
    if deadline is None or not state.finished_at:
        return False
    return datetime.fromisoformat(state.finished_at) >= deadline
