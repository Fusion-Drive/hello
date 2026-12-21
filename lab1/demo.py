"""Демонстрация работы восьми методов класса Tasks."""

from lb1 import Tasks

print("Результаты работы функций (класс Tasks)")
print("=" * 58)
print("1. sort_array([5, 3, 8, 1, 9, 2])      ->", Tasks.sort_array([5, 3, 8, 1, 9, 2]))
print("2. is_palindrome('А роза упала на лапу Азора') ->", Tasks.is_palindrome("А роза упала на лапу Азора"))
print("   is_palindrome('hello')              ->", Tasks.is_palindrome("hello"))
print("3. factorial(5)                        ->", Tasks.factorial(5))
print("4. fibonacci(10)                       ->", Tasks.fibonacci(10))
print("5. find_substring('abcabc', 'abc')     ->", Tasks.find_substring("abcabc", "abc"))
print("6. is_prime(9973)                      ->", Tasks.is_prime(9973))
print("   is_prime(100)                       ->", Tasks.is_prime(100))
print("7. reverse_int(-120)                   ->", Tasks.reverse_int(-120))
print("   reverse_int(1534236469)             ->", Tasks.reverse_int(1534236469), "(переполнение 32 бит)")
print("8. to_roman(1459)                      ->", Tasks.to_roman(1459))
