"""Compilation and resource-limited execution primitives."""

from __future__ import annotations

import os
import pwd
import resource
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class ProcessResult:
    returncode: int
    stdout: bytes
    stderr: bytes
    timed_out: bool = False


def _limited_child(memory_limit_mb: int) -> None:
    memory = memory_limit_mb * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NPROC, (16, 16))
    os.setsid()
    if os.geteuid() == 0:
        nobody = pwd.getpwnam("nobody")
        os.setgroups([])
        os.setgid(nobody.pw_gid)
        os.setuid(nobody.pw_uid)


def run_limited(
    command: Sequence[str],
    *,
    cwd: Path,
    timeout_seconds: float,
    memory_limit_mb: int,
) -> ProcessResult:
    try:
        result = subprocess.run(
            list(command),
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout_seconds,
            check=False,
            preexec_fn=lambda: _limited_child(memory_limit_mb),
        )
    except subprocess.TimeoutExpired as exc:
        return ProcessResult(
            returncode=-1,
            stdout=exc.stdout or b"",
            stderr=exc.stderr or b"",
            timed_out=True,
        )
    return ProcessResult(result.returncode, result.stdout, result.stderr)


def compile_program(
    source_directory: Path,
    expected_files: Sequence[str],
    output: Path,
    *,
    timeout_seconds: float = 10,
    memory_limit_mb: int = 512,
) -> ProcessResult:
    sources = [str(source_directory / name) for name in expected_files]
    return run_limited(
        ["cc", "-Wall", "-Wextra", "-Werror", *sources, "-o", str(output)],
        cwd=output.parent,
        timeout_seconds=timeout_seconds,
        memory_limit_mb=memory_limit_mb,
    )

