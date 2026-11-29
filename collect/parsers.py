"""Разбор сохранённых страниц прайсов.

У каждого сайта своя вёрстка. Три пилотных сайта разобраны отдельными функциями
(parse_avtolekarsto, parse_nizhnekamsk_auto, parse_avto_bars). Остальные сайты описаны
короткими настройками в SITE_RULES и разбираются тремя общими функциями:

    parse_tables — прайс лежит в таблицах;
    parse_lines  — прайс записан строками текста или пунктами списка;
    parse_cards  — у каждой услуги свой блок с названием и ценой.

Любая функция разбора получает страницу (soup) и возвращает список словарей с полями,
которые видны только на самой странице: section_path, raw_name, raw_note, raw_price, raw_unit.
Названия и цены не исправляются: текст берётся как на сайте.
"""
import re

HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]

# Тексты первой ячейки, по которым узнаём строку-шапку таблицы.
HEADER_NAMES = {
    "наименование", "наименование работ", "наименование работы", "наименования работ",
    "наименование услуги", "наименование услуг", "название", "название услуги",
    "название работ", "вид работ", "виды работ", "вид услуг", "виды услуг",
    "работа", "услуга",
}

# Цена внутри строки текста: «от 800 руб», «600 р», «1 500 ₽».
PRICE_RE = re.compile(r"(?:от\s+|до\s+)?\d[\d\s]*(?:[.,]\d+)?\s*(?:руб(?:лей|\.)?|р\.?|₽)(?![а-яё])", re.IGNORECASE)

# Символы, которыми название отделено от цены: подчёркивания, тире, двоеточия.
SEPARATORS = " \t_-—–‐:.…"


def text_of(tag):
    """Текст тега одной строкой: без тегов, лишних пробелов и переводов строк."""
    if tag is None:
        return ""
    return " ".join(tag.get_text(" ", strip=True).split())


def make_item(section_path, name, price, note="", unit=""):
    """Одна строка прайса. Пустые и повторяющиеся подряд заголовки из пути убираются."""
    path = []
    for part in section_path:
        if part and (not path or path[-1] != part):
            path.append(part)
    return {
        "section_path": path,
        "raw_name": name,
        "raw_note": note,
        "raw_price": price,
        "raw_unit": unit,
    }


# ---------------------------------------------------------------------------
# Три пилотных сайта: каждый разобран своей функцией.
# ---------------------------------------------------------------------------

def parse_avtolekarsto(soup):
    table = soup.find("div", class_="table-wrap").find("table")
    page_title = soup.find("h1").get_text(strip=True)
    table_title = table.find_previous("h2").get_text(strip=True)

    items = []
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        item = {
            "section_path": [page_title, table_title],
            "raw_name": cells[0].get_text(strip=True),
            "raw_note": "",
            "raw_price": cells[1].get_text(strip=True),
            "raw_unit": "",
        }
        items.append(item)
    return items


def parse_nizhnekamsk_auto(soup):
    table = soup.find("table", class_="zebra")

    items = []
    section = ""
    labels = []
    for row in table.find_all("tr"):
        texts = []
        for cell in row.find_all("td"):
            texts.append(cell.get_text(strip=True))

        if len(texts) == 1:  # заголовок раздела
            section = texts[0]
        elif texts[0] == "Наименование работ":  # шапка таблицы
            labels = texts[1:]
        else:  # строка прайса
            prices = []
            for label, value in zip(labels, texts[1:]):
                prices.append(label + ": " + value)
            item = {
                "section_path": [section],
                "raw_name": texts[0],
                "raw_note": "",
                "raw_price": "; ".join(prices),
                "raw_unit": "",
            }
            items.append(item)
    return items


def parse_avto_bars(soup):
    page_title = soup.find("h1").get_text(strip=True)
    table = soup.find("div", class_="entry-content").find("table")

    items = []
    section = ""
    for row in table.find_all("tr"):
        texts = []
        for cell in row.find_all("td"):
            texts.append(cell.get_text(strip=True))

        if texts[0] == "Наименование работ":  # шапка таблицы
            continue
        elif len(texts) == 1:  # вторая цена предыдущей услуги
            items[-1]["raw_price"] += "; " + texts[0]
        elif texts[1] == "":  # заголовок раздела: цена пустая
            section = texts[0]
        else:  # строка прайса
            item = {
                "section_path": [page_title, section],
                "raw_name": texts[0],
                "raw_note": "",
                "raw_price": texts[1],
                "raw_unit": "",
            }
            items.append(item)
    return items


# ---------------------------------------------------------------------------
# Общий разбор таблиц.
# ---------------------------------------------------------------------------

def is_header_row(cells, texts, name_col, rule):
    """Шапка таблицы: строка с подписями колонок, а не с услугой."""
    if len(cells) > 1 and all(cell.name == "th" for cell in cells):
        return True
    name = texts[name_col] if name_col < len(texts) else ""
    if name.lower().rstrip(" :") in HEADER_NAMES:
        return True
    match = rule.get("header_match")
    if match and match["col"] < len(texts) and texts[match["col"]].lower() == match["text"]:
        return True
    others = [text for index, text in enumerate(texts) if index != name_col and text]
    if name == "" and len(others) > 1:  # пустая первая ячейка и подписи цен
        return True
    return False


def parse_tables(soup, rule):
    """Прайс в таблицах. В таблице бывают строки трёх видов: шапка, заголовок раздела, услуга.

    Настройки сайта (rule):
        tables              — CSS-селектор таблиц с прайсом;
        skip_tables         — номера таблиц, которые не нужны;
        title_from          — откуда брать заголовок таблицы: "prev_sibling" или "prev_heading";
        name_col            — номер колонки с названием (по умолчанию 0);
        note_col, unit_col  — колонки с пояснением и единицей, если они есть;
        skip_cols           — колонки, которые не нужны (номер по порядку, кнопка «Записаться»);
        labels              — подписи ценовых колонок, если на сайте шапка есть не у каждой таблицы;
        header_match        — особый признак шапки: {"col": номер колонки, "text": её текст};
        section_from_header — название раздела стоит в шапке, в колонке названия;
        row_sections        — False, если строки с одной заполненной ячейкой не считать разделами.
    """
    page_title = text_of(soup.find("h1")) if rule.get("page_title", True) else ""
    name_col = rule.get("name_col", 0)
    note_col = rule.get("note_col")
    unit_col = rule.get("unit_col")
    service_cols = [name_col, note_col, unit_col] + rule.get("skip_cols", [])

    items = []
    for index, table in enumerate(soup.select(rule["tables"])):
        if index in rule.get("skip_tables", []):
            continue

        table_title = ""
        if rule.get("title_from") == "prev_sibling":
            table_title = text_of(table.find_previous_sibling())
        elif rule.get("title_from") == "prev_heading":
            table_title = text_of(table.find_previous(HEADINGS))

        section = ""
        labels = list(rule.get("labels", []))
        note_label = ""
        for row in table.find_all("tr"):
            cells = row.find_all(["td", "th"])
            texts = [text_of(cell) for cell in cells]
            filled = [text for i, text in enumerate(texts) if text and i not in rule.get("skip_cols", [])]
            if not filled:
                continue

            if is_header_row(cells, texts, name_col, rule):
                value_labels = [text for i, text in enumerate(texts) if i not in service_cols]
                if "labels" not in rule:
                    labels = value_labels if len(value_labels) > 1 else []
                if note_col is not None and note_col < len(texts):
                    note_label = texts[note_col]
                if rule.get("section_from_header") and name_col < len(texts) and texts[name_col]:
                    section = texts[name_col]
                continue

            name = texts[name_col] if name_col < len(texts) else ""
            if len(filled) == 1:
                # заполнена только колонка названия: это заголовок раздела
                if name and rule.get("row_sections", True):
                    section = name
                continue
            if not name:
                continue

            values = [text for i, text in enumerate(texts) if i not in service_cols]
            if len(values) > 1 and len(values) == len(labels):
                price = "; ".join(label + ": " + value for label, value in zip(labels, values) if value)
            else:
                price = " / ".join(value for value in values if value)
            if not price:
                continue

            note = ""
            if note_col is not None and note_col < len(texts) and texts[note_col]:
                note = (note_label + ": " if note_label else "") + texts[note_col]
            unit = texts[unit_col] if unit_col is not None and unit_col < len(texts) else ""

            items.append(make_item([page_title, table_title, section], name, price, note, unit))
    return items


# ---------------------------------------------------------------------------
# Общий разбор строк текста и списков.
# ---------------------------------------------------------------------------

def split_line(text):
    """Делит строку «Название ____ от 800 руб» на название и цену. Возвращает список пар."""
    pairs = []
    position = 0
    for match in PRICE_RE.finditer(text):
        name = text[position:match.start()].strip(SEPARATORS)
        if len(name) >= 3:
            pairs.append((name, match.group().strip()))
            position = match.end()
    return pairs


def parse_lines(soup, rule):
    """Прайс записан строками: абзацами или пунктами списка.

    Настройки сайта (rule):
        lines        — CSS-селектор элементов со строками прайса;
        price        — селектор цены внутри строки, если цена лежит в отдельном теге;
        heading_tags — теги заголовков разделов, которые стоят перед строками;
        block, block_title — блок с группой строк и селектор его названия внутри блока;
        page_title   — False, если заголовок h1 на странице не является названием прайса.
    """
    page_title = text_of(soup.find("h1")) if rule.get("page_title", True) else ""
    blocks = soup.select(rule["block"]) if "block" in rule else [soup]

    items = []
    for block in blocks:
        block_title = text_of(block.select_one(rule["block_title"])) if "block_title" in rule else ""
        for element in block.select(rule["lines"]):
            heading = ""
            if "heading_tags" in rule:
                heading = text_of(element.find_previous(rule["heading_tags"]))

            if "price" in rule:
                price_tag = element.select_one(rule["price"])
                if price_tag is None:
                    continue
                price = text_of(price_tag)
                name = text_of(element)
                if name.endswith(price):
                    name = name[: len(name) - len(price)]
                pairs = [(name.strip(SEPARATORS), price)]
            else:
                # перенос строки внутри абзаца (тег br) разделяет разные услуги
                for line_break in element.find_all("br"):
                    line_break.replace_with("\n")
                pairs = []
                for line in element.get_text().split("\n"):
                    pairs.extend(split_line(" ".join(line.split())))

            for name, price in pairs:
                if name and price:
                    items.append(make_item([page_title, heading, block_title], name, price))
    return items


# ---------------------------------------------------------------------------
# Общий разбор карточек.
# ---------------------------------------------------------------------------

def parse_cards(soup, rule):
    """У каждой услуги свой блок. Настройки: item — блок, name и price — селекторы внутри него."""
    page_title = text_of(soup.find("h1")) if rule.get("page_title", True) else ""

    items = []
    for card in soup.select(rule["item"]):
        name = text_of(card.select_one(rule["name"]))
        price = text_of(card.select_one(rule["price"]))
        heading = ""
        if "heading_tags" in rule:
            heading = text_of(card.find_previous(rule["heading_tags"]))
        if name and price:
            items.append(make_item([page_title, heading], name, price))
    return items


# ---------------------------------------------------------------------------
# Настройки сайтов. Ключ — source_id из data/sources.csv.
# ---------------------------------------------------------------------------

SITE_RULES = {
    "avtodvizh": {"kind": "tables", "tables": "table.tab_price"},
    "bochka-service": {"kind": "tables", "tables": "table.table_css", "title_from": "prev_sibling"},
    "brnsto": {"kind": "tables", "tables": "div.item-page table"},
    "cras-spb": {"kind": "tables", "tables": "table.tableshr", "title_from": "prev_sibling"},
    "japservice": {
        "kind": "tables", "tables": "div.experience table",
        "name_col": 1, "note_col": 2, "skip_cols": [0],
        "header_match": {"col": 2, "text": "кол-во нормо-часов"},
        "section_from_header": True,
    },
    "nskavto54": {"kind": "tables", "tables": "table.table-price", "section_from_header": True},
    "stogood": {"kind": "tables", "tables": "div.price table"},
    "veber-service": {"kind": "tables", "tables": "div.content table"},
    "ozon-servis": {"kind": "tables", "tables": "table.demotable"},
    "autoservis-master": {
        "kind": "tables", "tables": "div.content table",
        "title_from": "prev_sibling", "labels": ["ВАЗ", "Нива", "Иномарки"],
    },
    "auto-servis-nn": {"kind": "tables", "tables": "div.item-page table"},
    "bmw52": {"kind": "tables", "tables": "div.content table", "title_from": "prev_sibling"},
    "avtoservispiter-to": {
        "kind": "tables", "tables": "table.table_desktop", "skip_tables": [1], "row_sections": False,
    },
    "avtoservispiter-remont": {"kind": "tables", "tables": "table.table_desktop", "row_sections": False},
    "autopodkova": {"kind": "tables", "tables": "table.ap-price-table", "title_from": "prev_heading"},
    "fix4car": {
        "kind": "lines", "lines": "ul.price-block > li:not(.price-block__title)",
        "price": "span", "heading_tags": ["h2"],
    },
    "autosurgery": {"kind": "lines", "lines": "section#content div > p"},
    "promotors": {"kind": "lines", "lines": "div.et_pb_toggle_content p", "heading_tags": ["h5"]},
    "motor-service-rostov": {
        "kind": "lines", "block": "div.t585__wrapper", "block_title": ".t585__title", "lines": "li",
        "page_title": False,
    },
    "kanistra-shop": {
        "kind": "cards", "item": "div.pricelist-item",
        "name": ".pricelist-item__name", "price": ".pricelist-item__value",
    },
    "autochevy": {"kind": "cards", "item": "div.list_block", "name": "div.wrap_name", "price": "div.price"},
}

PILOT_PARSERS = {
    "avtolekarsto": parse_avtolekarsto,
    "nizhnekamsk-auto": parse_nizhnekamsk_auto,
    "avto-bars": parse_avto_bars,
}

GENERIC_PARSERS = {"tables": parse_tables, "lines": parse_lines, "cards": parse_cards}


def parse_page(source_id, soup):
    """Выбирает способ разбора для источника. Возвращает None, если способа нет."""
    if source_id in PILOT_PARSERS:
        return PILOT_PARSERS[source_id](soup)
    rule = SITE_RULES.get(source_id)
    if rule is None:
        return None
    return GENERIC_PARSERS[rule["kind"]](soup, rule)
