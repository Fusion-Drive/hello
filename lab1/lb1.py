"""Лабораторная работа №1. Модульное тестирование.

Все функции реализованы как статические методы одного класса Tasks.
Каждый метод принимает входные данные, возвращает результат и
обрабатывает некорректные значения и граничные случаи.
"""


class Tasks:
    """Статический класс с реализацией восьми функций варианта."""

    @staticmethod
    def sort_array(arr):
        """Сортирует список целых чисел по возрастанию (пузырьковая сортировка)."""
        if not isinstance(arr, list):
            raise TypeError("Ожидается список целых чисел")
        for value in arr:
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError("Все элементы списка должны быть целыми числами")
        n = len(arr)
        for i in range(n - 1):
            for j in range(n - 1 - i):
                if arr[j] > arr[j + 1]:
                    arr[j], arr[j + 1] = arr[j + 1], arr[j]
        return arr

    @staticmethod
    def is_palindrome(string):
        """Проверяет строку на палиндром (регистр и пробелы не важны)."""
        if not isinstance(string, str):
            raise TypeError("Ожидается строка")
        normalized = "".join(string.lower().split())
        if not normalized:
            return False
        return normalized == normalized[::-1]

    @staticmethod
    def factorial(n):
        """Возвращает факториал неотрицательного целого числа n."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("Аргумент должен быть целым числом")
        if n < 0:
            raise ValueError("Факториал отрицательного числа не определён")
        result = 1
        for i in range(2, n + 1):
            result *= i
        return result

    @staticmethod
    def fibonacci(n):
        """Возвращает число Фибоначчи на позиции n (нумерация с единицы: F(1)=0)."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("Номер позиции должен быть целым числом")
        if n <= 0:
            raise ValueError("Позиция нумеруется с единицы")
        if n == 1:
            return 0
        if n == 2:
            return 1
        prev, curr = 0, 1
        for _ in range(3, n + 1):
            prev, curr = curr, prev + curr
        return curr

    @staticmethod
    def find_substring(string, substring):
        """Возвращает позиции всех вхождений подстроки (включая пересечения)."""
        if not isinstance(string, str) or not isinstance(substring, str):
            raise TypeError("Оба аргумента должны быть строками")
        if substring == "":
            raise ValueError("Подстрока не может быть пустой")
        positions = []
        start = 0
        while True:
            index = string.find(substring, start)
            if index == -1:
                break
            positions.append(index)
            start = index + 1
        return positions

    @staticmethod
    def is_prime(n):
        """Проверяет, является ли целое число n простым."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("Аргумент должен быть целым числом")
        if n < 2:
            return False
        if n == 2:
            return True
        if n % 2 == 0:
            return False
        divisor = 3
        while divisor * divisor <= n:
            if n % divisor == 0:
                return False
            divisor += 2
        return True

    @staticmethod
    def reverse_int(x):
        """Разворачивает цифры 32-битного числа; при переполнении вернёт 0."""
        if isinstance(x, bool) or not isinstance(x, int):
            raise TypeError("Аргумент должен быть целым числом")
        if x < -2 ** 31 or x > 2 ** 31 - 1:
            raise ValueError("Число выходит за пределы 32-битного целого")
        sign = -1 if x < 0 else 1
        number = abs(x)
        reversed_number = 0
        while number > 0:
            reversed_number = reversed_number * 10 + number % 10
            number //= 10
        reversed_number *= sign
        if reversed_number < -2 ** 31 or reversed_number > 2 ** 31 - 1:
            return 0
        return reversed_number

    @staticmethod
    def to_roman(n):
        """Переводит целое число от 1 до 3999 в римскую запись."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("Аргумент должен быть целым числом")
        if n < 1 or n > 3999:
            raise ValueError("Римские цифры поддерживаются для чисел от 1 до 3999")
        values = [
            (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
            (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
            (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
        ]
        result = ""
        for value, symbol in values:
            while n >= value:
                result += symbol
                n -= value
        return result
