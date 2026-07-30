"""Built-in deliberately simple fixture exercises and their subjects."""

from __future__ import annotations

from .models import Exercise


CATALOG = [
    Exercise(
        id="hello_exam",
        level=1,
        assignment_name="hello_exam",
        expected_files=["hello_exam.c"],
        allowed_functions=["write"],
        type="program",
        subject_file="hello_exam.txt",
        test_module="hello_exam",
    ),
    Exercise(
        id="echo_arg",
        level=2,
        assignment_name="echo_arg",
        expected_files=["echo_arg.c"],
        allowed_functions=["write"],
        type="program",
        subject_file="echo_arg.txt",
        test_module="echo_arg",
    ),
    Exercise(
        id="sign_label",
        level=3,
        assignment_name="sign_label",
        expected_files=["sign_label.c"],
        allowed_functions=["write"],
        type="program",
        subject_file="sign_label.txt",
        test_module="sign_label",
    ),
    Exercise(
        id="countdown_exam",
        level=4,
        assignment_name="countdown_exam",
        expected_files=["countdown_exam.c"],
        allowed_functions=["write"],
        type="program",
        subject_file="countdown_exam.txt",
        test_module="countdown_exam",
    ),
]

SUBJECTS = {
    "hello_exam": """Assignment name  : hello_exam
Expected files   : hello_exam.c
Allowed functions: write
--------------------------------------------------------------------------------

Write a program that displays `Hello Exam!` followed by a newline.
""",
    "echo_arg": """Assignment name  : echo_arg
Expected files   : echo_arg.c
Allowed functions: write
--------------------------------------------------------------------------------

Write a program that displays its first argument followed by a newline.
When no argument is supplied, display only a newline.
""",
    "sign_label": """Assignment name  : sign_label
Expected files   : sign_label.c
Allowed functions: write
--------------------------------------------------------------------------------

Write a program that reads its first argument as a signed decimal integer and
prints `negative`, `zero`, or `positive`, followed by a newline.
""",
    "countdown_exam": """Assignment name  : countdown_exam
Expected files   : countdown_exam.c
Allowed functions: write
--------------------------------------------------------------------------------

Write a program that displays the digits from 9 down to 0 followed by a newline.
""",
}


def get_exercise(exercise_id: str) -> Exercise:
    for exercise in CATALOG:
        if exercise.id == exercise_id:
            return exercise
    raise KeyError(f"Unknown exercise: {exercise_id}")


def get_subject(exercise_id: str) -> str:
    return SUBJECTS[exercise_id]

