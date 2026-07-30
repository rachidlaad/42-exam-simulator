"""Object-symbol and source-level allowed-function enforcement."""

from __future__ import annotations

import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .compiler import compile_object
from .config import runtime_temp_root
from .diagnostics import compiler_diagnostic
from .models import Exercise

COMPILER_SYMBOL_ALLOWLIST = {
    "_GLOBAL_OFFSET_TABLE_",
    "__stack_chk_fail",
}
DANGEROUS_FUNCTIONS = {
    "system",
    "fork",
    "vfork",
    "socket",
    "connect",
    "accept",
    "bind",
    "listen",
    "open",
    "openat",
    "fopen",
    "freopen",
    "remove",
    "rename",
    "unlink",
}
DANGEROUS_PREFIXES = ("exec",)


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    reason: str = "accepted"
    symbol: str | None = None
    detail: str | None = None


def _forbidden_source(source: str, allowed: set[str]) -> str | None:
    if re.search(r"(?m)^\s*#\s*include\s*[<\"][^>\"]+\.c[>\"]", source):
        return "included .c file"
    macro = re.search(
        r"(?m)^\s*#\s*define\s+\w+\s+([A-Za-z_]\w*)\s*$", source
    )
    if macro:
        target = macro.group(1)
        if target not in allowed:
            return target
    for name in DANGEROUS_FUNCTIONS:
        if name not in allowed and re.search(rf"\b{re.escape(name)}\s*\(", source):
            return name
    for prefix in DANGEROUS_PREFIXES:
        match = re.search(rf"\b({prefix}[A-Za-z0-9_]*)\s*\(", source)
        if match and match.group(1) not in allowed:
            return match.group(1)
    return None


def _undefined_symbols(object_file: Path) -> list[str]:
    result = subprocess.run(
        ["nm", "-u", str(object_file)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=5,
        check=False,
    )
    if result.returncode:
        return ["<nm-error>"]
    symbols: list[str] = []
    for line in result.stdout.splitlines():
        symbol = line.split()[-1].split("@", 1)[0]
        if symbol.startswith("_") and not symbol.startswith("__"):
            symbol = symbol[1:]
        symbols.append(symbol)
    return symbols


def validate_submission(assignment: Path, exercise: Exercise) -> ValidationResult:
    expected = set(exercise.expected_files)
    actual_c = {
        str(path.relative_to(assignment))
        for path in assignment.rglob("*.c")
        if path.is_file() or path.is_symlink()
    }
    if (
        actual_c != {name for name in expected if name.endswith(".c")}
        or any(path.is_symlink() for path in assignment.rglob("*"))
    ):
        return ValidationResult(False, "forbidden function", "additional source file")
    allowed = set(exercise.allowed_functions)
    with tempfile.TemporaryDirectory(
        prefix="exam-symbols-", dir=runtime_temp_root()
    ) as temporary_name:
        temporary = Path(temporary_name)
        for index, filename in enumerate(exercise.expected_files):
            source_path = assignment / filename
            try:
                source = source_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                return ValidationResult(
                    False,
                    "compilation error",
                    detail=f"could not read required source file: {filename}",
                )
            forbidden = _forbidden_source(source, allowed)
            if forbidden:
                return ValidationResult(False, "forbidden function", forbidden)
            if not filename.endswith(".c"):
                continue
            object_file = temporary / f"source-{index}.o"
            compiled = compile_object(source_path, object_file)
            if compiled.timed_out or compiled.returncode:
                return ValidationResult(
                    False,
                    "compilation error",
                    detail=compiler_diagnostic(
                        compiled,
                        [filename],
                        source_paths=[source_path],
                    ),
                )
            for symbol in _undefined_symbols(object_file):
                if (
                    symbol not in allowed
                    and symbol not in COMPILER_SYMBOL_ALLOWLIST
                    and not symbol.startswith("__x86.get_pc_thunk.")
                ):
                    return ValidationResult(False, "forbidden function", symbol)
    return ValidationResult(True)
