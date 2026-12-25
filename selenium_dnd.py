

import argparse
import os
import sys
import time
from contextlib import contextmanager

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    StaleElementReferenceException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = "https://dnd.su/class/"
LOGIN = "Waffled"
PASSWORD = "Vindetta-03"
COMMENT = "Обожаю этот класс! "

WAIT_TIMEOUT = 20
# Пауза перед закрытием браузера, чтобы успеть посмотреть результат сценария.
CLOSE_DELAY = 10
# Окно такой ширины, как при записи в Selenium IDE: на узком экране видна
# кнопка-гамбургер, через которую раскрывается меню с формой входа.
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 900
HEADLESS = os.environ.get("SELENIUM_HEADLESS", "") == "1"


@contextmanager
def open_browser():
    """Запускает Chrome и гарантированно закрывает его после сценария."""
    options = Options()
    if HEADLESS:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=%d,%d" % (WINDOW_WIDTH, WINDOW_HEIGHT))
    options.add_argument("--disable-gpu")

    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(40)
    try:
        yield driver
    finally:
        # Оставляем окно браузера открытым на 10 секунд перед закрытием.
        time.sleep(CLOSE_DELAY)
        driver.quit()


# Ошибки, которые возникают, пока элемент ещё движется или перекрыт другим.
TRANSIENT_ERRORS = (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    StaleElementReferenceException,
)


def open_page(driver, url=BASE_URL):
    """Команда Selenium IDE: open."""
    driver.get(url)


def click(driver, by, value):
    """Команда Selenium IDE: click — ждёт появления элемента и кликает по нему."""
    deadline = time.time() + WAIT_TIMEOUT
    while True:
        try:
            element = WebDriverWait(driver, max(0.1, deadline - time.time())).until(
                EC.element_to_be_clickable((by, value))
            )
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
            element.click()
            return element
        except TRANSIENT_ERRORS:
            if time.time() >= deadline:
                raise
            time.sleep(0.2)


def type_text(driver, by, value, text):
    """Команда Selenium IDE: type — очищает поле и вводит текст."""
    deadline = time.time() + WAIT_TIMEOUT
    while True:
        try:
            element = WebDriverWait(driver, max(0.1, deadline - time.time())).until(
                EC.visibility_of_element_located((by, value))
            )
            element.clear()
            element.send_keys(text)
            return element
        except TRANSIENT_ERRORS:
            if time.time() >= deadline:
                raise
            time.sleep(0.2)


def open_side_menu(driver):
    """Клик по гамбургеру и ожидание, пока боковое меню доедет до экрана."""
    # В записи: click css=div > span:nth-of-type(2)
    click(driver, By.CSS_SELECTOR, "div > span:nth-of-type(2)")
    WebDriverWait(driver, WAIT_TIMEOUT).until(
        lambda d: d.execute_script(
            "var a = document.getElementById('aside');"
            "if (!a) { return true; }"
            "var r = a.getBoundingClientRect();"
            "return a.className.indexOf('active') !== -1"
            " && r.left >= -1 && r.left <= 1;"
        )
    )


def test_new_test():
    """Selenium IDE: New Test."""
    with open_browser() as driver:
        open_page(driver)
        # css=div:nth-child(1) > div:nth-of-type(3) > .tile-wrapper — плитка «Воин (Fighter)»
        click(driver, By.CSS_SELECTOR,
              "div:nth-child(1) > div:nth-of-type(3) > .tile-wrapper")
        # css=h2:nth-of-type(3) — третий заголовок h2 на странице класса
        click(driver, By.CSS_SELECTOR, "h2:nth-of-type(3)")


def test_search():
    """Selenium IDE: Поиск."""
    with open_browser() as driver:
        open_page(driver)
        click(driver, By.NAME, "search")
        # В записи было 5 команд type: «В» -> «Во» -> «Вои» -> «Воин» -> «Воин».
        # Итоговое значение поля — «Воин», поэтому набираем его целиком.
        type_text(driver, By.NAME, "search", "Воин")
        # css=.btn-green — кнопка «Найти»
        click(driver, By.CSS_SELECTOR, ".btn-green")


def test_registration_and_comment():
    """Selenium IDE: Регистрация+коммент."""
    with open_browser() as driver:
        open_page(driver)
        # css=div > span:nth-of-type(2) — кнопка-гамбургер, открывает боковое меню
        open_side_menu(driver)
        # В записи клики и ввод в поля логина и пароля повторялись несколько раз
        # подряд; итоговые значения — Waffled и Vindetta-03.
        click(driver, By.NAME, "login")
        type_text(driver, By.NAME, "login", LOGIN)
        click(driver, By.NAME, "password")
        type_text(driver, By.NAME, "password", PASSWORD)
        # css=div:nth-of-type(4) > .btn — кнопка «Войти»
        click(driver, By.CSS_SELECTOR, "div:nth-of-type(4) > .btn")
        # css=div:nth-child(1) > div:nth-of-type(13) span:nth-of-type(3) — «Sorcerer»
        click(driver, By.CSS_SELECTOR,
              "div:nth-child(1) > div:nth-of-type(13) span:nth-of-type(3)")
        click(driver, By.CSS_SELECTOR, "textarea")
        type_text(driver, By.CSS_SELECTOR, "textarea", COMMENT)
        # css=div > .btn-green — кнопка «Отправить»
        click(driver, By.CSS_SELECTOR, "div > .btn-green")


def test_failed_login():
    """Selenium IDE: Не вход."""
    with open_browser() as driver:
        open_page(driver)
        open_side_menu(driver)
        click(driver, By.NAME, "login")
        # В записи было 6 команд type: «У» -> «Ув» -> «Увв» -> «Уввы» -> «Уввыф» -> «Уввыф».
        type_text(driver, By.NAME, "login", "Уввыф")
        click(driver, By.NAME, "password")
        # В записи было 9 команд type, итоговое значение — «рпвааава».
        type_text(driver, By.NAME, "password", "рпвааава")
        # css=div:nth-of-type(4) > .btn — кнопка «Войти»
        click(driver, By.CSS_SELECTOR, "div:nth-of-type(4) > .btn")


# (ключ для командной строки, исходное имя из Selenium IDE, функция)
SCENARIOS = [
    ("new", "New Test", test_new_test),
    ("search", "Поиск", test_search),
    ("comment", "Регистрация+коммент", test_registration_and_comment),
    ("fail", "Не вход", test_failed_login),
]


def print_scenarios():
    print("Доступные сценарии:")
    for number, (key, name, _) in enumerate(SCENARIOS, 1):
        print("  %d) %-8s %s" % (number, key, name))


def main():
    global HEADLESS

    parser = argparse.ArgumentParser(
        description="Сценарии Selenium IDE для dnd.su на Python + Selenium"
    )
    parser.add_argument(
        "scenarios", nargs="*", metavar="SCENARIO",
        help='ключ (new, search, comment, fail), номер 1-4 или имя сценария; '
             'без аргументов или "all" — все сценарии; "list" — показать список',
    )
    parser.add_argument("--headless", action="store_true",
                        help="запустить Chrome без видимого окна")
    args = parser.parse_args()
    HEADLESS = args.headless

    tokens = [token.strip().lower() for token in args.scenarios]

    if "list" in tokens:
        print_scenarios()
        return 0

    if not tokens or "all" in tokens or "все" in tokens:
        selected = SCENARIOS
    else:
        selected = []
        unknown = []
        for token in tokens:
            matches = []
            for number, item in enumerate(SCENARIOS, 1):
                key, name, _ = item
                if token in (key, name.lower(), str(number)):
                    matches.append(item)
            if not matches:
                unknown.append(token)
            for item in matches:
                if item not in selected:
                    selected.append(item)

        if unknown:
            print("Сценарий не найден: " + ", ".join(unknown))
            print_scenarios()
            return 2

    failed = 0
    for key, name, func in selected:
        print("[RUN ] %s (%s)" % (name, key), flush=True)
        started = time.time()
        try:
            func()
        except Exception as exc:
            failed += 1
            print("[FAIL] %s: %s: %s" % (name, type(exc).__name__, exc), flush=True)
        else:
            print("[ OK ] %s (%.1f c)" % (name, time.time() - started), flush=True)

    print("\nИтого: успешно %d из %d" % (len(selected) - failed, len(selected)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
