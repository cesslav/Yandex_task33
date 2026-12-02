"""
Нормализация названий услуг: работа с текстом, без чтения файлов корпуса

Конвейер, порядок шагов фиксированный:
    1) clean_basic      - регистр, ё, пробелы, пунктуация, скобки;
    2) apply_typos      - ручная карта опечаток сайтов;
    3) apply_abbrev     - раскрытие сокращений по словарю;
    4) apply_context    - достройка коротких названий по заголовку раздела;
    5) apply_word_order - «Моторное масло — замена» -> «замена моторное масло»;
    6) apply_synonyms   - словарные синонимы, длинные фразы раньше коротких;
    7) extract_features - действие, состав («с»/«без»), количество, марка;
    8) finalize         - уборка служебных символов после всех шагов.

Исходная строка не изменяется: результат возвращается отдельными полями.
«с», «без», количество и марка НЕ удаляются из названия (требование ТЗ),
а дополнительно выносятся в поля norm_features для следующей роли 3.
Каждое сработавшее правило попадает в norm_rules — журнал для отчёта и разбора ошибок.

name_norm - форма для сопоставления, а не для показа: грамматические падежи
не лемматизируются, частые словоформы сводятся словарём синонимов вручную.

"""
import json
import re
import unicodedata
from pathlib import Path

DICT_FILE = Path(__file__).resolve().parent / "dictionaries.json"

# Слова-действия: 1-ое слово нормализованного названия обычно это одно из них
ACTIONS = {
    "замена", "снятие", "установка", "регулировка", "диагностика", "ремонт",
    "проверка", "обслуживание", "промывка", "чистка", "адаптация", "балансировка",
    "монтаж", "демонтаж", "смазка", "прокачка", "перепрограммирование",
    "шиноремонт", "капитальный",
}
# Названия, которые без объекта ничего не значат
GENERIC_ALONE = {"диагностика", "ремонт", "замена", "регулировка", "обслуживание", "проверка"}

B = r"(?<![а-яa-z0-9])"   # Граница слова слева (кириллица, латиница, цифры)
E = r"(?![а-яa-z0-9])"    # граница слова справа


def load_dictionaries(path=None):
    """Словари из файлика JSON. Синонимы сортируются: длинные варианты применяются раньше"""
    with open(path or DICT_FILE, encoding="utf-8") as f:
        d = json.load(f)
    d["synonyms"].sort(key=lambda e: max(len(v) for v in e["variants"]), reverse=True)
    return d


def _sub_word(s, mapping, rules, tag):
    """Замена по словарю с границцами слов, ключи от длинных к коротким"""
    for key in sorted(mapping, key=len, reverse=True):
        new = re.sub(B + re.escape(key) + E, mapping[key], s)
        if new != s:
            rules.append(f"{tag}:{key}")
            s = new
    return s


def clean_basic(s, rules):
    s = unicodedata.normalize("NFC", s).lower().replace("ё", "е")
    s = re.sub(r"[–—−‐]", "-", s)              # Все тире к одному виду
    s = re.sub(r"[«»„“”\"]", " ", s)           # Кавычки смысла не несут
    s = s.replace("\u00ad", "")                # мягкий перенос
    s = re.sub(r"[()\[\]]", " ", s)            # скобки убираем, содержимое сохраняем
    s = re.sub(r"(?<=\d)(?=[а-яa-z])", " ", s) # «4шт» -> «4 шт», но «r10» не трогаем
    s = re.sub(r"[,;:!№?]", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" -")
    rules.append("clean")
    return s


def apply_typos(s, dicts, rules):
    return _sub_word(s, dicts["typos"], rules, "typo")


def apply_abbrev(s, dicts, rules):
    s = _sub_word(s, dicts["abbreviations"], rules, "abbrev")
    if "/" in s:                               # Оставшиеся дроби: «заднего/переднего»
        s = s.replace("/", " ")
        rules.append("slash")
    return re.sub(r"\s+", " ", s).strip()


def _has_action(tokens):
    return any(t in ACTIONS for t in tokens)


def apply_context(s, section_path, dicts, rules):
    """Короткие названия достраиваем по разделу. Будет возвращать (строка, подозрение)"""
    tokens = s.split()
    sections = [p.lower() for p in section_path if p]
    for entry in dicts["context_completions"]:
        if s == entry["name"] and any(entry["section_contains"] in sec for sec in sections):
            rules.append("context:" + entry["name"])
            return entry["result"], False
    if _has_action(tokens):
        return s, len(tokens) < 2
    # Табличного правила нет, поэтому подставляем раздел как есть и помечаем для ручной проверки
    for sec in reversed(sections):
        sec_clean = re.sub(r"\s+", " ", re.sub(r"[,;:!]", " ", sec)).strip(" -")
        if _has_action(sec_clean.split()):
            rules.append("context_generic")
            return (sec_clean + " " + s).strip(), True
    rules.append("fragment")
    return s, True


def apply_word_order(s, rules):
    """«X — замена» -> «замена X». Действие вперёд, хвост «1 шт» в конец"""
    if " - " not in s:
        return s
    left, right = s.rsplit(" - ", 1)
    rt = right.split()
    if not left or not rt or rt[0] not in ACTIONS:
        return s
    i = 0
    while i < len(rt) and rt[i] in ACTIONS:
        i += 1
    action, rest = " ".join(rt[:i]), " ".join(rt[i:])
    rules.append("word_order")
    return (action + " " + left + (" " + rest if rest else "")).strip()


def apply_synonyms(s, dicts, rules):
    """Фразовые замены до стабилизации, не больше 4-ёх проходов"""
    for _ in range(4):
        before = s
        for entry in dicts["synonyms"]:
            for v in entry["variants"]:
                new = re.sub(B + re.escape(v) + E, entry["canonical"], s)
                if new != s:
                    rules.append("syn:" + entry["canonical"])
                    s = new
        if s == before:
            break
    return s


def extract_features(s, dicts, rules):
    """Признаки различения услуг по ТЗ: действие, состав, количество, марка
    Ничего не удаляет из строки => только копирует в отдельные поля"""
    tokens = s.split()
    feat = {"action": tokens[0] if tokens and tokens[0] in ACTIONS else None,
            "composition": [], "quantity": [], "car_model": []}
    feat["composition"] = re.findall(r"\b(?:с|со|без)\s+[а-яa-z]+(?:\s+[а-яa-z]+){0,3}", s)
    feat["quantity"] = re.findall(
        r"\b\d+\s*шт\b|\b\d+\s*ос[ьи]\b|\bза ось\b|\bна одной оси\b|\bпара\b|\bкомплект\b", s)
    for m in re.finditer(r"\b(" + "|".join(dicts["car_brands"]) + r")\s*-?\s*(\d{3,5})?\b", s):
        feat["car_model"].append((m.group(1) + (" " + m.group(2) if m.group(2) else "")).strip())
    distinct = {t for t in tokens if t in ACTIONS}
    if "снятие" in distinct:
        distinct.discard("установка")          # «снятие установка» это одно составное действие
    if "ремонт" in distinct:
        distinct.discard("капитальный")        # «капитальный ремонт» это тоже одно действие
    if len(distinct) > 1:
        rules.append("multi_action")           # Это если несколько разных действий в одной строке
    return feat


def finalize(s, rules):
    s = s.replace(" - ", " ")
    return re.sub(r"\s+", " ", s).strip(" .-")


def normalize_name(raw_name, section_path, dicts):
    """Главная функция: поля нормализации для одной записи. Исходник не трогает"""
    rules = []
    s = clean_basic(raw_name, rules)
    s = apply_typos(s, dicts, rules)
    s = apply_abbrev(s, dicts, rules)
    s, suspicious = apply_context(s, section_path, dicts, rules)
    s = apply_word_order(s, rules)
    s = apply_synonyms(s, dicts, rules)
    feat = extract_features(s, dicts, rules)
    if "multi_action" in rules:
        suspicious = True
    s = finalize(s, rules)
    if len(s.split()) < 2 or s in GENERIC_ALONE:
        rules.append("too_short")
        suspicious = True
    if re.search(r"\b[а-я]{1,6}\.(?=\s|$)", s):
        rules.append("unknown_abbrev")         # нераскрытое сокращение - вручную
        suspicious = True
    return {"name_norm": s,
            "norm_status": "needs_review" if suspicious else "ok",
            "norm_features": feat,
            "norm_rules": rules}