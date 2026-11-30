"""Загрузка страниц прайсов по реестру data/sources.csv.

Запуск из корня проекта:

    python collect/fetch.py                  скачать всё, чего ещё нет на диске
    python collect/fetch.py --batch 5        обратиться не больше чем к пяти источникам за запуск
    python collect/fetch.py --only brnsto    скачать только названные источники

Что делает программа для каждого источника:
1. Пропускает его, если страница уже лежит в data/raw_html/<source_id>/page.html.
2. Скачивает robots.txt сайта и проверяет, что адрес прайса не закрыт.
3. Скачивает страницу (до трёх попыток) и сохраняет её без изменений.
4. Дописывает строку в журнал загрузок data/fetch_manifest.jsonl.
Отказы сайтов и сбои связи пишутся в logs/errors.jsonl, программа при этом не останавливается.
"""
import argparse
import csv
import hashlib
import json
import random
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import requests

AGENT = "case03-study-collector"
HEADERS = {"User-Agent": AGENT + "/0.1"}
TIMEOUT = 20
ATTEMPTS = 3

RAW_DIR = Path("data/raw_html")
SOURCES_FILE = Path("data/sources.csv")
MANIFEST_FILE = Path("data/fetch_manifest.jsonl")
ERRORS_FILE = Path("logs/errors.jsonl")


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def append_line(path, record):
    """Дописывает одну запись в файл формата JSON Lines."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def log_error(source_id, url, message):
    record = {
        "source_id": source_id,
        "url": url,
        "error": message,
        "failed_at": now(),
    }
    append_line(ERRORS_FILE, record)
    print("ошибка:", source_id, message)


def polite_pause():
    pause = random.uniform(2, 5)
    print("  пауза", round(pause, 1), "с")
    time.sleep(pause)


def request_with_retries(url):
    """Запрос с повторами. Возвращает (ответ, "") или (None, текст ошибки).

    Повторяем, если сайт не ответил или ответил кодом 429 или 5xx: такие сбои бывают временными.
    Коды вроде 403 и 404 повторять бессмысленно, поэтому ответ с ними возвращается сразу.
    """
    error = ""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException as problem:
            error = type(problem).__name__
        else:
            if response.status_code != 429 and response.status_code < 500:
                return response, ""
            error = "HTTP " + str(response.status_code)

        if attempt < ATTEMPTS:
            wait = 5 * attempt
            print("  попытка", attempt, "не удалась:", error, "- жду", wait, "с")
            time.sleep(wait)
    return None, error + " после " + str(ATTEMPTS) + " попыток"


def robots_rules(text):
    """Достаёт из robots.txt правила для нашей программы: список пар (разрешено, шаблон пути).

    Файл состоит из блоков. Блок начинается со строк User-agent, ниже идут Allow и Disallow.
    Берём блок, где названа наша программа, а если такого нет — блок для всех («*»).
    """
    groups = {}
    agents = []
    reading_rules = False
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            if reading_rules:  # начался новый блок
                agents = []
                reading_rules = False
            agents.append(value.lower())
            groups.setdefault(value.lower(), [])
        elif key in ("allow", "disallow"):
            reading_rules = True
            if value:
                for agent in agents:
                    groups[agent].append((key == "allow", value))

    for agent, rules in groups.items():
        if agent != "*" and agent in AGENT:
            return rules
    return groups.get("*", [])


def robots_allows(rules, path):
    """Проверяет адрес по правилам. Побеждает самое длинное подходящее правило.

    В шаблоне «*» значит «любые символы», «$» в конце — «конец адреса».
    """
    allowed = True
    best_length = -1
    for is_allow, pattern in rules:
        regex = re.escape(pattern).replace(r"\*", ".*")
        if regex.endswith(r"\$"):
            regex = regex[:-2] + "$"
        if re.match(regex, path):
            if len(pattern) > best_length or (len(pattern) == best_length and is_allow):
                allowed = is_allow
                best_length = len(pattern)
    return allowed


def check_robots(source_id, url):
    """Скачивает robots.txt сайта и проверяет адрес прайса. Возвращает (можно ли качать, пометка)."""
    parts = urlsplit(url)
    robots_url = parts.scheme + "://" + parts.netloc + "/robots.txt"
    response, error = request_with_retries(robots_url)
    if response is None:
        return False, "robots.txt недоступен: " + error
    if response.status_code != 200:
        return True, "robots.txt нет (HTTP " + str(response.status_code) + ")"

    robots_file = RAW_DIR / source_id / "robots.txt"
    robots_file.parent.mkdir(parents=True, exist_ok=True)
    robots_file.write_bytes(response.content)

    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    rules = robots_rules(response.content.decode("utf-8", errors="replace"))
    if robots_allows(rules, path):
        return True, "разрешено"
    return False, "адрес закрыт в robots.txt"


def download(source_id, url):
    """Скачивает страницу одного источника. Возвращает True, если обращались к сайту."""
    out_file = RAW_DIR / source_id / "page.html"

    if out_file.exists():
        print("уже скачано, пропускаю:", out_file)
        return False

    print("источник:", source_id)
    allowed, robots_note = check_robots(source_id, url)
    if not allowed:
        log_error(source_id, url, robots_note)
        return True
    polite_pause()

    started = time.perf_counter()
    response, error = request_with_retries(url)
    seconds = round(time.perf_counter() - started, 2)
    if response is None:
        log_error(source_id, url, error)
        return True
    if response.status_code != 200:
        log_error(source_id, url, "HTTP " + str(response.status_code))
        return True

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_bytes(response.content)
    print("  сохранено:", out_file, len(response.content), "байт")

    record = {
        "source_id": source_id,
        "url": url,
        "status": response.status_code,
        "fetched_at": now(),
        "bytes": len(response.content),
        "sha1": hashlib.sha1(response.content).hexdigest(),
        "seconds": seconds,
        "robots": robots_note,
        "file": str(out_file),
    }
    append_line(MANIFEST_FILE, record)
    return True


def main():
    parser = argparse.ArgumentParser(description="Загрузка страниц прайсов по реестру источников.")
    parser.add_argument("--batch", type=int, default=0,
                        help="к скольким источникам обратиться за один запуск (0 — ко всем)")
    parser.add_argument("--only", nargs="+", default=[], metavar="SOURCE_ID",
                        help="скачать только названные источники, даже отклонённые")
    args = parser.parse_args()

    with open(SOURCES_FILE, encoding="utf-8", newline="") as f:
        sources = list(csv.DictReader(f))

    touched = 0
    for row in sources:
        if args.only:
            if row["source_id"] not in args.only:
                continue
        elif row["status"] == "rejected":
            continue
        if args.batch and touched >= args.batch:
            print("часть закончена: обращений к источникам", touched)
            break
        if download(row["source_id"], row["url"]):
            touched += 1
            polite_pause()

    print("готово: обращений к источникам за запуск", touched)


if __name__ == "__main__":
    main()
