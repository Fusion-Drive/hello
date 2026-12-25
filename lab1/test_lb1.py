"""Модульные тесты для lb1.py (фреймворк pytest)."""

import pytest

from lb1 import Tasks


# --- 1.1. Сортировка массива ------------------------------------------------

def test_sort_unsorted():
    assert Tasks.sort_array([3, 1, 2]) == [1, 2, 3]


def test_sort_already_sorted():
    assert Tasks.sort_array([1, 2, 3, 4, 5]) == [1, 2, 3, 4, 5]


def test_sort_reverse_order():
    assert Tasks.sort_array([5, 4, 3, 2, 1]) == [1, 2, 3, 4, 5]


def test_sort_single_element():
    assert Tasks.sort_array([42]) == [42]


def test_sort_duplicates():
    assert Tasks.sort_array([2, 2, 1, 1]) == [1, 1, 2, 2]


def test_sort_empty_list():
    assert Tasks.sort_array([]) == []


def test_sort_negative_numbers():
    assert Tasks.sort_array([0, -5, 3, -1]) == [-5, -1, 0, 3]


def test_sort_not_a_list():
    with pytest.raises(TypeError):
        Tasks.sort_array((3, 1, 2))


def test_sort_non_integer_element():
    with pytest.raises(TypeError):
        Tasks.sort_array([1, "2", 3])


def test_sort_bool_element():
    with pytest.raises(TypeError):
        Tasks.sort_array([1, True, 3])


# --- 1.2. Палиндром ---------------------------------------------------------

def test_palindrome_digits():
    assert Tasks.is_palindrome("12321") is True


def test_palindrome_letters():
    assert Tasks.is_palindrome("abba") is True


def test_palindrome_single_character():
    assert Tasks.is_palindrome("a") is True


def test_palindrome_spaces_and_case():
    assert Tasks.is_palindrome("A man a plan a canal Panama") is True


def test_palindrome_cyrillic():
    assert Tasks.is_palindrome("А роза упала на лапу Азора") is True


def test_not_palindrome_digits():
    assert Tasks.is_palindrome("12345") is False


def test_not_palindrome_letters():
    assert Tasks.is_palindrome("hello") is False


def test_palindrome_empty_string():
    assert Tasks.is_palindrome("") is False


def test_palindrome_only_spaces():
    assert Tasks.is_palindrome("   ") is False


def test_palindrome_not_a_string():
    with pytest.raises(TypeError):
        Tasks.is_palindrome(12321)


# --- 1.3. Факториал ---------------------------------------------------------

def test_factorial_zero():
    assert Tasks.factorial(0) == 1


def test_factorial_one():
    assert Tasks.factorial(1) == 1


def test_factorial_five():
    assert Tasks.factorial(5) == 120


def test_factorial_ten():
    assert Tasks.factorial(10) == 3628800


def test_factorial_negative():
    with pytest.raises(ValueError):
        Tasks.factorial(-10)


def test_factorial_string():
    with pytest.raises(TypeError):
        Tasks.factorial("5")


def test_factorial_float():
    with pytest.raises(TypeError):
        Tasks.factorial(5.0)


def test_factorial_bool():
    with pytest.raises(TypeError):
        Tasks.factorial(True)


# --- 1.4. Числа Фибоначчи ---------------------------------------------------

def test_fibonacci_first():
    assert Tasks.fibonacci(1) == 0


def test_fibonacci_second():
    assert Tasks.fibonacci(2) == 1


def test_fibonacci_third():
    assert Tasks.fibonacci(3) == 1


def test_fibonacci_tenth():
    assert Tasks.fibonacci(10) == 34


def test_fibonacci_twentieth():
    assert Tasks.fibonacci(20) == 4181


def test_fibonacci_thirtieth():
    assert Tasks.fibonacci(30) == 514229


def test_fibonacci_zero_position():
    with pytest.raises(ValueError):
        Tasks.fibonacci(0)


def test_fibonacci_negative_position():
    with pytest.raises(ValueError):
        Tasks.fibonacci(-5)


def test_fibonacci_string():
    with pytest.raises(TypeError):
        Tasks.fibonacci("5")


def test_fibonacci_float():
    with pytest.raises(TypeError):
        Tasks.fibonacci(5.0)


# --- 1.5. Поиск подстроки ---------------------------------------------------

def test_find_substring_repeated():
    assert Tasks.find_substring("abcabc", "abc") == [0, 3]


def test_find_substring_overlapping():
    assert Tasks.find_substring("aaaa", "aa") == [0, 1, 2]


def test_find_substring_not_found():
    assert Tasks.find_substring("hello", "world") == []


def test_find_substring_part_matches():
    assert Tasks.find_substring("test", "t") == [0, 3]


def test_find_substring_single_char():
    assert Tasks.find_substring("hello", "l") == [2, 3]


def test_find_substring_whole_string():
    assert Tasks.find_substring("abc", "abc") == [0]


def test_find_substring_longer_than_string():
    assert Tasks.find_substring("abc", "abcd") == []


def test_find_substring_empty_pattern():
    with pytest.raises(ValueError):
        Tasks.find_substring("abc", "")


def test_find_substring_not_a_string():
    with pytest.raises(TypeError):
        Tasks.find_substring(123, "1")


def test_find_substring_not_a_pattern_string():
    with pytest.raises(TypeError):
        Tasks.find_substring("123", 1)


# --- 1.6. Простое число -----------------------------------------------------

def test_prime_two():
    assert Tasks.is_prime(2) is True


def test_prime_three():
    assert Tasks.is_prime(3) is True


def test_prime_large():
    assert Tasks.is_prime(9973) is True


def test_not_prime_four():
    assert Tasks.is_prime(4) is False


def test_not_prime_nine():
    assert Tasks.is_prime(9) is False


def test_not_prime_fifteen():
    assert Tasks.is_prime(15) is False


def test_not_prime_twenty_five():
    assert Tasks.is_prime(25) is False


def test_not_prime_one():
    assert Tasks.is_prime(1) is False


def test_not_prime_zero():
    assert Tasks.is_prime(0) is False


def test_not_prime_negative():
    assert Tasks.is_prime(-7) is False


def test_prime_string():
    with pytest.raises(TypeError):
        Tasks.is_prime("7")


def test_prime_float():
    with pytest.raises(TypeError):
        Tasks.is_prime(7.0)


def test_prime_bool():
    with pytest.raises(TypeError):
        Tasks.is_prime(True)


# --- 1.7. Разворот 32-битного числа -----------------------------------------

def test_reverse_positive():
    assert Tasks.reverse_int(123) == 321


def test_reverse_negative():
    assert Tasks.reverse_int(-123) == -321


def test_reverse_trailing_zero():
    assert Tasks.reverse_int(1200) == 21


def test_reverse_negative_trailing_zero():
    assert Tasks.reverse_int(-120) == -21


def test_reverse_zero():
    assert Tasks.reverse_int(0) == 0


def test_reverse_overflow_positive():
    assert Tasks.reverse_int(1534236469) == 0


def test_reverse_overflow_min_int32():
    assert Tasks.reverse_int(-2147483648) == 0


def test_reverse_max_valid():
    assert Tasks.reverse_int(1463847412) == 2147483641


def test_reverse_out_of_int32_range():
    with pytest.raises(ValueError):
        Tasks.reverse_int(2 ** 31)


def test_reverse_below_int32_range():
    with pytest.raises(ValueError):
        Tasks.reverse_int(-(2 ** 31) - 1)


def test_reverse_string():
    with pytest.raises(TypeError):
        Tasks.reverse_int("123")


def test_reverse_float():
    with pytest.raises(TypeError):
        Tasks.reverse_int(12.3)


def test_reverse_bool():
    with pytest.raises(TypeError):
        Tasks.reverse_int(True)


# --- 1.8. Римские цифры -----------------------------------------------------

def test_roman_one():
    assert Tasks.to_roman(1) == "I"


def test_roman_four():
    assert Tasks.to_roman(4) == "IV"


def test_roman_nine():
    assert Tasks.to_roman(9) == "IX"


def test_roman_fourteen():
    assert Tasks.to_roman(14) == "XIV"


def test_roman_forty():
    assert Tasks.to_roman(40) == "XL"


def test_roman_ninety():
    assert Tasks.to_roman(90) == "XC"


def test_roman_four_hundred():
    assert Tasks.to_roman(400) == "CD"


def test_roman_1459():
    assert Tasks.to_roman(1459) == "MCDLIX"


def test_roman_1994():
    assert Tasks.to_roman(1994) == "MCMXCIV"


def test_roman_max():
    assert Tasks.to_roman(3999) == "MMMCMXCIX"


def test_roman_zero():
    with pytest.raises(ValueError):
        Tasks.to_roman(0)


def test_roman_negative():
    with pytest.raises(ValueError):
        Tasks.to_roman(-5)


def test_roman_too_large():
    with pytest.raises(ValueError):
        Tasks.to_roman(4000)


def test_roman_string():
    with pytest.raises(TypeError):
        Tasks.to_roman("10")


def test_roman_float():
    with pytest.raises(TypeError):
        Tasks.to_roman(10.0)


def test_roman_bool():
    with pytest.raises(TypeError):
        Tasks.to_roman(True)
