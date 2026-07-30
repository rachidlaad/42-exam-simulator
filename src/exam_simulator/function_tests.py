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
    expected_stdout: bytes = b""


def harnesses(exercise_id: str) -> list[HarnessCase]:
    if exercise_id == "ft_print_numbers":
        return [
            HarnessCase(
                "exact output",
                "void ft_print_numbers(void);\n"
                "int main(void) { ft_print_numbers(); return 0; }\n",
                expected_stdout=b"0123456789",
            )
        ]
    if exercise_id == "ft_strcpy":
        return [
            HarnessCase(
                "standard, empty, return pointer, repeated calls",
                r"""
#include <string.h>
char *ft_strcpy(char *destination, char *source);
int main(void)
{
    char first[32] = "xxxxxxxx";
    char second[32] = "yyyyyyyy";
    char *returned = ft_strcpy(first, "Piscine 42");
    if (returned != first || strcmp(first, "Piscine 42") != 0)
        return 1;
    returned = ft_strcpy(second, "");
    if (returned != second || strcmp(second, "") != 0)
        return 1;
    return 0;
}
""",
            )
        ]
    if exercise_id == "ft_strlen":
        return [
            HarnessCase(
                "empty, standard, whitespace, repeated calls",
                r"""
int ft_strlen(char *text);
int main(void)
{
    return (ft_strlen("") != 0 || ft_strlen("a") != 1 ||
        ft_strlen("Piscine 42") != 10 || ft_strlen(" \t\n") != 3 ||
        ft_strlen("repeat") != 6 || ft_strlen("repeat") != 6);
}
""",
            )
        ]
    if exercise_id == "ft_putstr":
        return [
            HarnessCase(
                "empty, standard, repeated calls, exact bytes",
                r"""
void ft_putstr(char *text);
int main(void)
{
    ft_putstr("");
    ft_putstr("Piscine");
    ft_putstr(" 42");
    return 0;
}
""",
                expected_stdout=b"Piscine 42",
            )
        ]
    if exercise_id == "ft_swap":
        return [
            HarnessCase(
                "positive, negative, same value",
                r"""
void ft_swap(int *a, int *b);
int main(void)
{
    int a = -42;
    int b = 2147483647;
    int c = 7;
    int d = 7;
    ft_swap(&a, &b);
    ft_swap(&c, &d);
    return (a != 2147483647 || b != -42 || c != 7 || d != 7);
}
""",
            )
        ]
    if exercise_id == "ft_atoi":
        return [
            HarnessCase(
                "whitespace, signs, zero, boundaries, trailing text",
                r"""
#include <limits.h>
int ft_atoi(const char *text);
int main(void)
{
    return (ft_atoi("0") != 0 || ft_atoi("42") != 42 ||
        ft_atoi(" \t\n\r\v\f---+--+1234ab567") != -1234 ||
        ft_atoi("-2147483648") != INT_MIN ||
        ft_atoi("2147483647") != INT_MAX ||
        ft_atoi("words") != 0 || ft_atoi("+7") != 7);
}
""",
            )
        ]
    if exercise_id == "reverse_bits":
        return [
            HarnessCase(
                "zero, single bits, mixed bits, all bits",
                r"""
unsigned char reverse_bits(unsigned char value);
int main(void)
{
    return (reverse_bits(0x00) != 0x00 || reverse_bits(0x01) != 0x80 ||
        reverse_bits(0x02) != 0x40 || reverse_bits(0x26) != 0x64 ||
        reverse_bits(0xff) != 0xff);
}
""",
            )
        ]
    if exercise_id == "swap_bits":
        return [
            HarnessCase(
                "zero, nibbles, mixed bits, all bits",
                r"""
unsigned char swap_bits(unsigned char value);
int main(void)
{
    return (swap_bits(0x00) != 0x00 || swap_bits(0x41) != 0x14 ||
        swap_bits(0xab) != 0xba || swap_bits(0xff) != 0xff);
}
""",
            )
        ]
    if exercise_id == "max":
        return [
            HarnessCase(
                "empty, negative, duplicate, boundary values",
                r"""
#include <limits.h>
int max(int *tab, unsigned int len);
int main(void)
{
    int negative[] = {-42, -7, -100, -7};
    int values[] = {INT_MIN, 0, INT_MAX, INT_MAX, 12};
    return (max(negative, 0) != 0 || max(negative, 4) != -7 ||
        max(values, 5) != INT_MAX);
}
""",
            )
        ]
    if exercise_id == "print_bits":
        return [
            HarnessCase(
                "zero, mixed bits, all bits, exact output",
                r"""
void print_bits(unsigned char value);
int main(void)
{
    print_bits(0);
    print_bits(2);
    print_bits(255);
    return 0;
}
""",
                expected_stdout=b"000000000000001011111111",
            )
        ]
    if exercise_id == "ft_strcmp":
        return [
            HarnessCase(
                "equal, empty, prefixes, unsigned bytes",
                r"""
int ft_strcmp(char *first, char *second);
static int sign(int value) { return (value > 0) - (value < 0); }
int main(void)
{
    char high[] = {(char)255, 0};
    char low[] = {(char)1, 0};
    return (ft_strcmp("", "") != 0 || ft_strcmp("same", "same") != 0 ||
        sign(ft_strcmp("abc", "abd")) != -1 ||
        sign(ft_strcmp("abcd", "abc")) != 1 ||
        sign(ft_strcmp(high, low)) != 1);
}
""",
            )
        ]
    if exercise_id == "ft_strrev":
        return [
            HarnessCase(
                "empty, odd, even, return pointer, repeated calls",
                r"""
#include <string.h>
char *ft_strrev(char *text);
int main(void)
{
    char empty[] = "";
    char odd[] = "abcde";
    char even[] = "42exam";
    if (ft_strrev(empty) != empty || strcmp(empty, "") != 0)
        return 1;
    if (ft_strrev(odd) != odd || strcmp(odd, "edcba") != 0)
        return 1;
    if (ft_strrev(even) != even || strcmp(even, "maxe24") != 0)
        return 1;
    return (ft_strrev(odd) != odd || strcmp(odd, "abcde") != 0);
}
""",
            )
        ]
    if exercise_id == "is_power_of_2":
        return [
            HarnessCase(
                "zero, powers, neighbors, high bit",
                r"""
int is_power_of_2(unsigned int value);
int main(void)
{
    return (is_power_of_2(0) != 0 || is_power_of_2(1) != 1 ||
        is_power_of_2(2) != 1 || is_power_of_2(3) != 0 ||
        is_power_of_2(1024) != 1 || is_power_of_2(1023) != 0 ||
        is_power_of_2(0x80000000u) != 1);
}
""",
            )
        ]
    if exercise_id == "ft_list_size":
        return [
            HarnessCase(
                "empty, one node, multiple nodes",
                r"""
#include "ft_list.h"
int ft_list_size(t_list *begin_list);
int main(void)
{
    t_list third = {0, (void *)3};
    t_list second = {&third, (void *)2};
    t_list first = {&second, (void *)1};
    return (ft_list_size(0) != 0 || ft_list_size(&third) != 1 ||
        ft_list_size(&first) != 3);
}
""",
            )
        ]
    if exercise_id == "ft_rrange":
        return [
            HarnessCase(
                "ascending, descending, equal, negative, allocation",
                r"""
#include <stdlib.h>
int *ft_rrange(int start, int end);
static int check(int start, int end)
{
    int *values = ft_rrange(start, end);
    int length = start > end ? start - end + 1 : end - start + 1;
    int step = start > end ? 1 : -1;
    int index = 0;
    if (!values)
        return 1;
    while (index < length)
    {
        if (values[index] != end + index * step)
            return 1;
        index++;
    }
    free(values);
    return 0;
}
int main(void)
{
    return (check(1, 3) || check(3, 1) || check(-1, 2) ||
        check(0, 0) || check(0, -3));
}
""",
            ),
            HarnessCase(
                "malloc failure",
                r"""
#include <stddef.h>
int *ft_rrange(int start, int end);
void *__wrap_malloc(size_t size) { (void)size; return NULL; }
int main(void) { return ft_rrange(1, 3) == NULL ? 0 : 1; }
""",
                ("-Wl,--wrap=malloc",),
            ),
        ]
    if exercise_id == "ft_atoi_base":
        return [
            HarnessCase(
                "bases, uppercase, negative, zero, boundaries",
                r"""
int ft_atoi_base(const char *text, int base);
int main(void)
{
    return (ft_atoi_base("0", 2) != 0 ||
        ft_atoi_base("101010", 2) != 42 ||
        ft_atoi_base("-101010", 2) != -42 ||
        ft_atoi_base("7fffffff", 16) != 2147483647 ||
        ft_atoi_base("12FDB3", 16) != 1244595 ||
        ft_atoi_base("123", 4) != 27);
}
""",
            )
        ]
    if exercise_id == "ft_range":
        return [
            HarnessCase(
                "ascending, descending, equal, negative, allocation",
                r"""
#include <stdlib.h>
int *ft_range(int start, int end);
static int check(int start, int end)
{
    int *values = ft_range(start, end);
    int length = start > end ? start - end + 1 : end - start + 1;
    int step = start > end ? -1 : 1;
    int index = 0;
    if (!values)
        return 1;
    while (index < length)
    {
        if (values[index] != start + index * step)
            return 1;
        index++;
    }
    free(values);
    return 0;
}
int main(void)
{
    return (check(1, 3) || check(3, 1) || check(-1, 2) ||
        check(0, 0) || check(0, -3));
}
""",
            ),
            HarnessCase(
                "malloc failure",
                r"""
#include <stddef.h>
int *ft_range(int start, int end);
void *__wrap_malloc(size_t size) { (void)size; return NULL; }
int main(void) { return ft_range(1, 3) == NULL ? 0 : 1; }
""",
                ("-Wl,--wrap=malloc",),
            ),
        ]
    if exercise_id == "lcm":
        return [
            HarnessCase(
                "zero, coprime, common factors, equal values",
                r"""
unsigned int lcm(unsigned int a, unsigned int b);
int main(void)
{
    return (lcm(0, 42) != 0 || lcm(42, 0) != 0 ||
        lcm(6, 8) != 24 || lcm(17, 13) != 221 ||
        lcm(21, 6) != 42 || lcm(12, 12) != 12);
}
""",
            )
        ]
    if exercise_id == "ft_list_foreach":
        return [
            HarnessCase(
                "empty, order, multiple nodes",
                r"""
#include "ft_list.h"
void ft_list_foreach(t_list *begin_list, void (*function)(void *));
static int calls;
static int sequence;
static void visit(void *data)
{
    calls++;
    sequence = sequence * 10 + *(int *)data;
}
int main(void)
{
    int one = 1;
    int two = 2;
    int three = 3;
    t_list third = {0, &three};
    t_list second = {&third, &two};
    t_list first = {&second, &one};
    ft_list_foreach(0, visit);
    ft_list_foreach(&first, visit);
    return (calls != 3 || sequence != 123);
}
""",
            )
        ]
    if exercise_id == "sort_int_tab":
        return [
            HarnessCase(
                "empty, duplicate, negative, boundary values, repeated calls",
                r"""
#include <limits.h>
void sort_int_tab(int *tab, unsigned int size);
static int sorted(int *tab, unsigned int size)
{
    unsigned int index = 1;
    while (index < size)
    {
        if (tab[index - 1] > tab[index])
            return 0;
        index++;
    }
    return 1;
}
int main(void)
{
    int first[] = {5, -1, 5, 0, INT_MIN, INT_MAX, -1};
    int second[] = {2, 1};
    sort_int_tab(first, 0);
    sort_int_tab(first, 7);
    sort_int_tab(second, 2);
    return (!sorted(first, 7) || !sorted(second, 2));
}
""",
            )
        ]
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
