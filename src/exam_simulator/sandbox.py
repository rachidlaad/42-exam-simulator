"""Docker-first sandbox with an explicit, warned host fallback."""

from __future__ import annotations

import os
import math
import pwd
import resource
import shutil
import subprocess
import tempfile
import uuid
import warnings
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Sequence

from .config import exam_config, runtime_temp_root


class SandboxUnavailable(RuntimeError):
    """Raised when Docker is unavailable and fallback was not enabled."""


@dataclass(frozen=True)
class ProcessResult:
    returncode: int
    stdout: bytes
    stderr: bytes
    timed_out: bool = False


def _limited_child(memory_limit_mb: int, cpu_limit_seconds: int) -> None:
    memory = memory_limit_mb * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(
        resource.RLIMIT_CPU, (cpu_limit_seconds, cpu_limit_seconds)
    )
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NPROC, (16, 16))
    os.setsid()
    if os.geteuid() == 0:
        nobody = pwd.getpwnam("nobody")
        os.setgroups([])
        os.setgid(nobody.pw_gid)
        os.setuid(nobody.pw_uid)


def _run_limited_host(
    command: Sequence[str],
    *,
    cwd: Path,
    timeout_seconds: float,
    memory_limit_mb: int,
) -> ProcessResult:
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        try:
            result = subprocess.run(
                list(command),
                cwd=cwd,
                stdout=stdout,
                stderr=stderr,
                timeout=timeout_seconds,
                check=False,
                preexec_fn=lambda: _limited_child(
                    memory_limit_mb, math.ceil(timeout_seconds) + 1
                ),
            )
            returncode = result.returncode
            timed_out = False
        except subprocess.TimeoutExpired:
            returncode = -1
            timed_out = True
        stdout.seek(0)
        stderr.seek(0)
        return ProcessResult(
            returncode=returncode,
            stdout=stdout.read(1_048_577),
            stderr=stderr.read(1_048_577),
            timed_out=timed_out,
        )


class HostSandbox:
    """Resource-limited fallback; it is intentionally opt-in and less secure."""

    def compile(
        self,
        source_directory: Path,
        expected_files: Sequence[str],
        output: Path,
        *,
        harness_source: str | None = None,
        linker_flags: Sequence[str] = (),
    ) -> ProcessResult:
        with tempfile.TemporaryDirectory(
            prefix="exam-host-input-", dir=runtime_temp_root()
        ) as temporary_name:
            staging = Path(temporary_name)
            staging.chmod(0o755)
            for filename in expected_files:
                target = staging / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_directory / filename, target)
                target.chmod(0o644)
            sources = [
                str(staging / name)
                for name in expected_files
                if name.endswith(".c")
            ]
            output.parent.chmod(0o777)
            if harness_source is not None:
                harness = staging / "main.c"
                harness.write_text(harness_source, encoding="utf-8")
                harness.chmod(0o644)
                sources.append(str(harness))
            return _run_limited_host(
                [
                    "cc",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    *sources,
                    *linker_flags,
                    "-o",
                    str(output),
                ],
                cwd=output.parent,
                timeout_seconds=10,
                memory_limit_mb=512,
            )

    def compile_object(self, source: Path, output: Path) -> ProcessResult:
        with tempfile.TemporaryDirectory(
            prefix="exam-host-input-", dir=runtime_temp_root()
        ) as temporary_name:
            staging = Path(temporary_name)
            staging.chmod(0o755)
            staged_source = staging / source.name
            shutil.copy2(source, staged_source)
            staged_source.chmod(0o644)
            for header in source.parent.glob("*.h"):
                if header.is_file() and not header.is_symlink():
                    target = staging / header.name
                    shutil.copy2(header, target)
                    target.chmod(0o644)
            output.parent.chmod(0o777)
            return _run_limited_host(
                [
                    "cc",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-c",
                    str(staged_source),
                    "-o",
                    str(output),
                ],
                cwd=output.parent,
                timeout_seconds=10,
                memory_limit_mb=512,
            )

    def execute(
        self,
        executable: Path,
        arguments: Sequence[str],
        *,
        timeout_seconds: float,
        memory_limit_mb: int,
    ) -> ProcessResult:
        return _run_limited_host(
            [str(executable), *arguments],
            cwd=executable.parent,
            timeout_seconds=timeout_seconds,
            memory_limit_mb=memory_limit_mb,
        )


class DockerSandbox:
    def __init__(self, image: str) -> None:
        self.image = image

    def _base(
        self,
        *,
        name: str,
        memory_limit_mb: int,
        mounts: Sequence[tuple[Path, str, str]],
    ) -> list[str]:
        command = [
            "docker",
            "run",
            "--rm",
            "--name",
            name,
            "--network",
            "none",
            "--read-only",
            "--user",
            "10001:10001",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--cpus",
            "0.5",
            "--memory",
            f"{memory_limit_mb}m",
            "--memory-swap",
            f"{memory_limit_mb}m",
            "--pids-limit",
            "32",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=16m",
        ]
        for host, container, mode in mounts:
            mount = f"type=bind,src={host},dst={container}"
            if mode == "readonly":
                mount += ",readonly"
            command.extend(["--mount", mount])
        command.append(self.image)
        return command

    @staticmethod
    def _run_container(
        command: Sequence[str], *, name: str, timeout_seconds: float
    ) -> ProcessResult:
        try:
            result = subprocess.run(
                list(command),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            subprocess.run(
                ["docker", "rm", "-f", name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            return ProcessResult(
                -1, exc.stdout or b"", exc.stderr or b"", timed_out=True
            )
        return ProcessResult(result.returncode, result.stdout, result.stderr)

    def compile(
        self,
        source_directory: Path,
        expected_files: Sequence[str],
        output: Path,
        *,
        harness_source: str | None = None,
        linker_flags: Sequence[str] = (),
    ) -> ProcessResult:
        with tempfile.TemporaryDirectory(
            prefix="exam-input-", dir=runtime_temp_root()
        ) as temporary_name:
            staging = Path(temporary_name)
            staging.chmod(0o755)
            for filename in expected_files:
                shutil.copy2(source_directory / filename, staging / filename)
            sources = [
                f"/input/{name}" for name in expected_files if name.endswith(".c")
            ]
            if harness_source is not None:
                (staging / "main.c").write_text(harness_source, encoding="utf-8")
                sources.append("/input/main.c")
            output.parent.chmod(0o777)
            name = f"exam-compile-{uuid.uuid4().hex}"
            command = self._base(
                name=name,
                memory_limit_mb=512,
                mounts=[
                    (staging.resolve(), "/input", "readonly"),
                    (output.parent.resolve(), "/output", "rw"),
                ],
            )
            command.extend(
                [
                    "cc",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    *sources,
                    *linker_flags,
                    "-o",
                    f"/output/{output.name}",
                ]
            )
            return self._run_container(command, name=name, timeout_seconds=15)

    def compile_object(self, source: Path, output: Path) -> ProcessResult:
        with tempfile.TemporaryDirectory(
            prefix="exam-input-", dir=runtime_temp_root()
        ) as temporary_name:
            staging = Path(temporary_name)
            staging.chmod(0o755)
            shutil.copy2(source, staging / "source.c")
            for header in source.parent.glob("*.h"):
                if header.is_file() and not header.is_symlink():
                    shutil.copy2(header, staging / header.name)
            output.parent.chmod(0o777)
            name = f"exam-object-{uuid.uuid4().hex}"
            command = self._base(
                name=name,
                memory_limit_mb=512,
                mounts=[
                    (staging.resolve(), "/input", "readonly"),
                    (output.parent.resolve(), "/output", "rw"),
                ],
            )
            command.extend(
                [
                    "cc",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-c",
                    "/input/source.c",
                    "-o",
                    f"/output/{output.name}",
                ]
            )
            return self._run_container(command, name=name, timeout_seconds=15)

    def execute(
        self,
        executable: Path,
        arguments: Sequence[str],
        *,
        timeout_seconds: float,
        memory_limit_mb: int,
    ) -> ProcessResult:
        name = f"exam-run-{uuid.uuid4().hex}"
        command = self._base(
            name=name,
            memory_limit_mb=memory_limit_mb,
            mounts=[(executable.parent.resolve(), "/app", "readonly")],
        )
        command.extend(
            [
                "/usr/bin/timeout",
                "--signal=TERM",
                f"{timeout_seconds:g}s",
                "/usr/local/bin/run-capped",
                f"/app/{executable.name}",
                *arguments,
            ]
        )
        result = self._run_container(
            command,
            name=name,
            # The code deadline is enforced inside the container. This outer
            # limit is only a fail-safe for Docker startup and cleanup.
            timeout_seconds=timeout_seconds + 10,
        )
        if result.timed_out:
            raise SandboxUnavailable(
                "Docker runner exceeded its startup/cleanup grace period; "
                "the submission was not graded"
            )
        if result.returncode == 124:
            return ProcessResult(
                result.returncode,
                result.stdout,
                result.stderr,
                timed_out=True,
            )
        return result


def docker_available(image: str) -> bool:
    if not shutil.which("docker"):
        return False
    result = subprocess.run(
        ["docker", "image", "inspect", image],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=5,
        check=False,
    )
    return result.returncode == 0


@lru_cache(maxsize=1)
def get_sandbox() -> HostSandbox | DockerSandbox:
    config = exam_config()
    image = str(config["docker_image"])
    if docker_available(image):
        return DockerSandbox(image)
    fallback_env = os.environ.get("EXAM_SIMULATOR_ALLOW_HOST_FALLBACK", "").lower()
    fallback = bool(config.get("allow_host_fallback")) or fallback_env in {
        "1",
        "true",
        "yes",
    }
    if fallback:
        warnings.warn(
            "Docker is unavailable; using the less secure resource-limited host "
            "runner. Do not use host fallback for a real exam.",
            RuntimeWarning,
            stacklevel=2,
        )
        return HostSandbox()
    raise SandboxUnavailable(
        "Docker runner image is unavailable. Build it with "
        "`docker build -t exam-simulator-runner:latest docker/`, or explicitly "
        "enable the less secure host fallback."
    )
