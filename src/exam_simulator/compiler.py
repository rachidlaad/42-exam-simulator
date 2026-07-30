"""Compiler facade routed through the configured sandbox."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from .sandbox import ProcessResult, get_sandbox


def compile_program(
    source_directory: Path,
    expected_files: Sequence[str],
    output: Path,
    *,
    timeout_seconds: float = 10,
    memory_limit_mb: int = 512,
    harness_source: str | None = None,
    linker_flags: Sequence[str] = (),
) -> ProcessResult:
    del timeout_seconds, memory_limit_mb
    return get_sandbox().compile(
        source_directory,
        expected_files,
        output,
        harness_source=harness_source,
        linker_flags=linker_flags,
    )


def compile_object(source: Path, output: Path) -> ProcessResult:
    return get_sandbox().compile_object(source, output)


def run_program(
    executable: Path,
    arguments: Sequence[str],
    *,
    timeout_seconds: float,
    memory_limit_mb: int,
) -> ProcessResult:
    return get_sandbox().execute(
        executable,
        arguments,
        timeout_seconds=timeout_seconds,
        memory_limit_mb=memory_limit_mb,
    )
