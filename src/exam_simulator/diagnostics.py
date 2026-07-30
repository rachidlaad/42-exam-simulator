"""Safe, useful diagnostics for public grading results."""

from __future__ import annotations

import re
import signal
from pathlib import Path
from typing import Sequence

from .sandbox import ProcessResult

_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _safe_text(value: bytes | str) -> str:
    if isinstance(value, bytes):
        text = value.decode("utf-8", errors="replace")
    else:
        text = value
    return _CONTROL_CHARACTERS.sub("�", text)


def compiler_diagnostic(
    result: ProcessResult,
    filenames: Sequence[str],
    *,
    source_paths: Sequence[Path] = (),
) -> str:
    """Return bounded compiler output without temporary host paths."""
    if result.timed_out:
        return "compiler timed out"
    text = _safe_text(result.stderr or result.stdout).strip()
    if not text:
        return f"compiler exited with status {result.returncode}"

    first_filename = filenames[0] if filenames else "submission.c"
    replacements = {
        "/input/source.c": first_filename,
        "/input/main.c": "hidden test harness",
        "/output/submission": "submission",
    }
    for filename in filenames:
        replacements[f"/input/{filename}"] = filename
    for source_path, filename in zip(source_paths, filenames):
        replacements[str(source_path)] = filename
    for old, new in replacements.items():
        text = text.replace(old, new)

    # Host fallback diagnostics can contain a native temporary snapshot path.
    for filename in filenames:
        text = re.sub(
            rf"(?m)(?:/[^\s:\n]+)+/{re.escape(filename)}(?=:)",
            filename,
            text,
        )

    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    bounded = "\n".join(lines[:16])
    if len(lines) > 16 or len(bounded) > 3000:
        bounded = bounded[:3000].rstrip() + "\n… compiler output truncated"
    return bounded


def runtime_diagnostic(returncode: int, stderr: bytes = b"") -> str:
    """Describe an abnormal exit consistently across host and Docker runners."""
    signal_number: int | None = None
    if returncode < 0:
        signal_number = -returncode
    elif 129 <= returncode <= 192:
        signal_number = returncode - 128

    if signal_number is not None:
        try:
            signal_name = signal.Signals(signal_number).name
            signal_description = signal.strsignal(signal_number)
            description = f"terminated by {signal_name} ({signal_description})"
        except (ValueError, OSError):
            description = f"terminated by signal {signal_number}"
    else:
        description = f"exited with status {returncode}"

    stderr_text = " ".join(_safe_text(stderr).split())
    if stderr_text:
        if len(stderr_text) > 400:
            stderr_text = stderr_text[:400].rstrip() + "…"
        description += f"; stderr: {stderr_text}"
    return description


def stdout_mismatch_diagnostic(actual: bytes, expected: bytes) -> str:
    """Classify an exact-output mismatch without disclosing hidden values."""
    if b"\x00" in actual:
        return "stdout contains an unexpected NUL byte"
    if expected.endswith(b"\n") and actual == expected[:-1]:
        return "missing final newline"
    if actual.endswith(b"\n") and actual[:-1] == expected:
        return "extra final newline"
    if actual.rstrip(b" \t\r\n") == expected.rstrip(b" \t\r\n"):
        return "leading, trailing, or repeated whitespace mismatch"
    if len(actual) > 1_048_576:
        return "stdout exceeded the one-megabyte output limit"
    return "exact stdout bytes do not match"


def format_test_failures(
    failures: Sequence[tuple[str, str, str]], total: int
) -> str:
    """Render failed group names and errors while keeping test values hidden."""
    lines = [f"Hidden stress tests: {len(failures)}/{total} failed"]
    lines.extend(
        f"- {group}: {reason} — {diagnostic}"
        for group, reason, diagnostic in failures
    )
    return "\n".join(lines)
