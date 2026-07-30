"""Hidden function harness generation.

Harnesses are created only in sandbox staging directories and never copied into
the student's workspace or pushed snapshot.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HarnessCase:
    group: str
    source: str
    linker_flags: tuple[str, ...] = ()


def harnesses(exercise_id: str) -> list[HarnessCase]:
    if exercise_id == "ft_strdup":
        return [
            HarnessCase(
                "standard, empty, allocation, repeated calls",
                r"""
#include <stdlib.h>
#include <string.h>
char *ft_strdup(char *src);
int main(void)
{
    char source[] = "Piscine";
    char *first = ft_strdup(source);
    char *empty = ft_strdup("");
    char *again = ft_strdup(source);
    int bad = (!first || first == source || strcmp(first, source) != 0 ||
        !empty || strcmp(empty, "") != 0 || !again || again == first ||
        strcmp(again, source) != 0);
    free(first);
    free(empty);
    free(again);
    return bad;
}
""",
            ),
            HarnessCase(
                "malloc failure",
                r"""
#include <stddef.h>
char *ft_strdup(char *src);
void *__wrap_malloc(size_t size)
{
    (void)size;
    return NULL;
}
int main(void)
{
    return ft_strdup("allocation failure") == NULL ? 0 : 1;
}
""",
                ("-Wl,--wrap=malloc",),
            ),
        ]
    if exercise_id == "ft_itoa":
        return [
            HarnessCase(
                "zero, negative, boundaries, repeated calls",
                r"""
#include <limits.h>
#include <stdlib.h>
#include <string.h>
char *ft_itoa(int value);
static int check(int value, const char *expected)
{
    char *actual = ft_itoa(value);
    int bad = (!actual || strcmp(actual, expected) != 0);
    free(actual);
    return bad;
}
int main(void)
{
    return (check(0, "0") || check(-42, "-42") ||
        check(INT_MAX, "2147483647") || check(INT_MIN, "-2147483648") ||
        check(7, "7") || check(7, "7"));
}
""",
            ),
            HarnessCase(
                "malloc failure",
                r"""
#include <stddef.h>
char *ft_itoa(int value);
void *__wrap_malloc(size_t size)
{
    (void)size;
    return NULL;
}
int main(void)
{
    return ft_itoa(1234) == NULL ? 0 : 1;
}
""",
                ("-Wl,--wrap=malloc",),
            ),
        ]
    raise KeyError(f"No hidden function harness exists for {exercise_id}")

