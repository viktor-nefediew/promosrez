import datetime
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

# Версия схемы данных: при смене старые урезанные записи не переносятся
SCHEMA_VERSION = 2

# Список публичных Telegram-каналов для чтения через веб-превью t.me/s/
CHANNELS = [
    {"username": "blackfive_50", "default_store": None},
    {"username": "pikabu_deals", "default_store": None},
    {"username": "SKIDKOMET", "default_store": None},
    {"username": "Promokodi_zolotoe_yabloko", "default_store": "Золотое Яблоко"},
]

OUTPUT_FILE = "promos.json"
MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # Лимит 5 МБ на ответ от одного канала
REQUEST_TIMEOUT = 15
MAX_ITEMS = 120
MAX_AGE_DAYS = 21
MAX_CODES_PER_POST = 6
MAX_CONDITIONS_LEN = 1000
MSK_TZ = datetime.timezone(datetime.timedelta(hours=3))

# Каталог известных магазинов и категорий (более частные правила ставим выше общих)
STORE_CATALOG = [
    ("Магнит Косметик", "Косметика и аптеки", ["м.косметик", "магнит косметик"]),
    ("Яндекс Еда", "Еда и доставка", ["яндекс ед", "я.ед", "edayandex"]),
    ("Яндекс Маркет", "Маркетплейсы", ["яндекс маркет", "я.маркет"]),
    ("Яндекс Афиша", "Подписки и сервисы", ["яндекс афиш", "yaafisha"]),
    ("Яндекс Путешествия", "Путешествия и авто", ["яндекс путешеств"]),
    ("Яндекс Плюс", "Подписки и сервисы", ["яндекс плюс", "букмейт"]),
    ("Яндекс 360", "Подписки и сервисы", ["яндекс 360", "яндекс360"]),
    ("Яндекс Прокат", "Путешествия и авто", ["яндекс прокат", "яндекс go"]),
    ("Самокат", "Еда и доставка", ["самокат"]),
    ("ВкусВилл", "Еда и доставка", ["вкусвилл"]),
    ("Перекрёсток", "Еда и доставка", ["перекрёст", "перекрест", "perekrestok"]),
    ("Пятёрочка", "Еда и доставка", ["пятёрочк", "пятерочк"]),
    ("Глобус", "Еда и доставка", ["глобус", "globus"]),
    ("Магнит", "Еда и доставка", ["магнит"]),
    ("FoodBand", "Еда и доставка", ["foodband", "фудбэнд"]),
    ("Тануки", "Еда и доставка", ["тануки"]),
    ("Ёбидоёби", "Еда и доставка", ["ёбидоёби", "ёёёёё"]),
    ("Додо Пицца", "Еда и доставка", ["додо"]),
    ("Купер", "Еда и доставка", ["купер", "сбермаркет"]),
    ("Ozon", "Маркетплейсы", ["ozon", "озон"]),
    ("Wildberries", "Маркетплейсы", ["wildberries", "вайлдберриз", "на wb", "в wb"]),
    ("Мегамаркет", "Маркетплейсы", ["мегамаркет"]),
    ("AliExpress", "Маркетплейсы", ["aliexpress", "алиэкспресс"]),
    ("USmall", "Маркетплейсы", ["usmall"]),
    ("Золотое Яблоко", "Косметика и аптеки", ["золотое яблоко", "золотом яблоке", "в зя"]),
    ("ЛЭТУАЛЬ", "Косметика и аптеки", ["лэтуаль", "летуаль"]),
    ("Подружка", "Косметика и аптеки", ["подружк"]),
    ("Еаптека", "Косметика и аптеки", ["еаптек", "сбер еаптек"]),
    ("СберЗдоровье", "Косметика и аптеки", ["сберздоров", "sberanalizy"]),
    ("Erborian", "Косметика и аптеки", ["erborian"]),
    ("GELTEK", "Косметика и аптеки", ["geltek"]),
    ("DNS", "Техника", ["dns", "днс"]),
    ("М.Видео", "Техника", ["м.видео", "мвидео"]),
    ("Ситилинк", "Техника", ["ситилинк"]),
    ("Билайн", "Подписки и сервисы", ["билайн"]),
    ("PREMIER", "Подписки и сервисы", ["premier", "rutube"]),
    ("Кинопоиск", "Подписки и сервисы", ["кинопоиск"]),
    ("Иви", "Подписки и сервисы", ["иви", "ivi"]),
    ("Okko", "Подписки и сервисы", ["okko"]),
    ("Кассир.ру", "Подписки и сервисы", ["кассир.ру", "kassir"]),
    ("Twinby", "Подписки и сервисы", ["twinby"]),
    ("DDX Fitness", "Подписки и сервисы", ["ddx fitness"]),
    ("eSIM.World", "Путешествия и авто", ["esim.world", "esim"]),
    ("Ситидрайв", "Путешествия и авто", ["ситидрайв"]),
    ("Отелло", "Путешествия и авто", ["отелло"]),
    ("Lamoda", "Одежда и обувь", ["lamoda", "ламода"]),
    ("Спортмастер", "Одежда и обувь", ["спортмастер", "sportmaster"]),
    ("ACOOLA", "Одежда и обувь", ["acoola"]),
    ("SUNLIGHT", "Одежда и обувь", ["sunlight", "санлайт"]),
    ("SOKOLOV", "Одежда и обувь", ["sokolov"]),
    ("Четыре Лапы", "Другое", ["четыре лапы"]),
    ("Flowwow", "Другое", ["flowwow", "fmart"]),
]

# Словарь номеров месяцев для разбора сроков окончания акций
MONTH_MAP = {
    "январ": 1,
    "феврал": 2,
    "март": 3,
    "апрел": 4,
    "май": 5,
    "мая": 5,
    "июн": 6,
    "июл": 7,
    "август": 8,
    "сентябр": 9,
    "октябр": 10,
    "ноябр": 11,
    "декабр": 12,
}

# Слова, которые точно не являются промокодами
STOP_WORDS = {
    "скидка", "скидку", "скидки", "скидкой", "акция", "акции", "ссылке", "ссылка",
    "заказ", "заказа", "заказов", "только", "новый", "новых", "новым", "подарок",
    "подарки", "рублей", "рубля", "бесплатно", "максимум", "примени", "применяй",
    "применяйте", "вводи", "вводите", "действует", "товары", "товаров", "сайте",
    "приложении", "приложения", "города", "всех", "всем", "набор", "подробнее",
    "реклама", "промокод", "промокоду", "промокоды", "промокодом", "промокода",
    "промо", "купон", "яндекс", "яндекса", "ozon", "озон", "wildberries", "telegram",
    "max", "мах", "http", "https", "www", "инн", "огрн", "erid", "ооо", "пао", "ао",
    "ип", "byn", "kzt", "руб", "доставка", "доставку", "корзину", "тариф", "подписки",
    "получи", "получите", "покупай", "забирай", "переходи", "оформляй", "билеты",
    "билетов", "бронирование", "проживание", "месяц", "месяца", "дней", "года",
    "повторный", "первый", "онлайн", "любой", "каждый", "бонусы", "бонусов",
    "кешбэк", "кэшбэк", "баллы", "баллов", "россия", "москва", "тверь", "условия",
    "sunlight", "sokolov", "geltek", "erborian", "foodband", "twinby", "premier",
    "rutube", "usmall", "acoola", "sberprime", "сберпрайм", "глобус", "тануки",
    "магнит", "самокат", "перекресток", "перекрёсток", "афиша", "афише", "подружка",
    "лэтуаль", "летуаль", "финальная", "новогодний", "новогодние", "включая",
}

ERID_PREFIXES = ("2sdnj", "2rany", "ljn8", "kra2", "latg")

# Регулярки очистки и поиска
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
EMOJI_RE = re.compile(
    r"[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0000FE00-\U0000FE0F\u200d\u20e3]"
)
CURRENCY_RE = re.compile(r"(\d)\s*(?:[Рр]\.?|руб\.?)(?![A-Za-zА-Яа-яЁё])")
DISCOUNT_HINT_RE = re.compile(
    r"(?i)(?:скидк[аиуео]\w*|минус\s+\d|-\s*\d+\s*%|в\s+подарок|\d+\s*(?:%|₽)|бесплатн\w+\s+доставк)"
)
BARE_URL_RE = re.compile(r"(?i)\b(?:https?://|t\.me/|gtblg\.ru/|clck\.ru/|prfl\.me/)\S+")
CTA_LINE_RE = re.compile(
    r"(?i)^(?:\d+[.)]\s*)?(?:переход(?:и|ите)|ссылк\w+|для\s+заказа\s+переход\w+|"
    r"раздел\s+по\s+ссылке|по\s+ссылке|забирай(?:те)?\s+(?:скидку\s+)?по\s+ссылке|"
    r"заскриньте|мы\s+в\s+м[аa][хx]|в\s+магазин|не\s+грузятся\s+фото|подписаться|"
    r"промокоды\s+в\s+м[аa][хx]|все\s+лучшие\s+скидки\s+здесь|подробнее\s+по\s+ссылке)"
)


class HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Запрещает редиректы на небезопасные схемы (кроме HTTPS)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlparse(newurl).scheme.lower() != "https":
            raise urllib.error.URLError(f"Отклонён не-HTTPS редирект: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class TelegramWebParser(HTMLParser):
    """Потоковый парсер веб-ленты t.me/s/<channel> с пропуском цитируемых ответов."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.messages = []
        self.in_msg = False
        self.msg_depth = 0
        self.reply_depth = 0
        self.in_text = False
        self.text_depth = 0
        self.in_code = False
        self.code_buf = []
        self.text_parts = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        classes = attr_dict.get("class", "").split()

        if self.in_msg:
            if tag == "div":
                self.msg_depth += 1
                if self.reply_depth > 0:
                    self.reply_depth += 1
                elif "tgme_widget_message_reply" in classes:
                    self.reply_depth = 1
                elif self.in_text:
                    self.text_depth += 1
                elif "js-message_text" in classes:
                    self.in_text = True
                    self.text_depth = 1
                    self.text_parts = []
            elif tag == "br" and self.in_text:
                self.text_parts.append("\n")
            elif tag == "code" and self.in_text:
                self.in_code = True
                self.code_buf = []
            elif tag == "time" and "datetime" in attr_dict and self.reply_depth == 0:
                self.current["date"] = attr_dict["datetime"]
        elif tag == "div" and "tgme_widget_message" in classes and "data-post" in attr_dict:
            self.in_msg = True
            self.msg_depth = 1
            self.reply_depth = 0
            self.current = {
                "post": attr_dict["data-post"],
                "date": "",
                "text": "",
                "code_tags": [],
            }
            self.text_parts = []

    def handle_endtag(self, tag):
        if not self.in_msg:
            return

        if tag == "code" and self.in_code:
            self.in_code = False
            val = "".join(self.code_buf).strip()
            if val:
                self.current["code_tags"].append(val)
            self.code_buf = []
        elif tag == "div":
            if self.reply_depth > 0:
                self.reply_depth -= 1
            elif self.in_text:
                self.text_depth -= 1
                if self.text_depth == 0:
                    self.in_text = False
                    self.current["text"] = "".join(self.text_parts)
            self.msg_depth -= 1
            if self.msg_depth == 0:
                self.in_msg = False
                self.messages.append(self.current)
                self.current = None

    def handle_data(self, data):
        if self.in_text:
            self.text_parts.append(data)
            if self.in_code:
                self.code_buf.append(data)


def normalize_currency(text: str) -> str:
    """Приводит обозначения рублей к единому виду «₽»."""
    return CURRENCY_RE.sub(r"\1 ₽", text)


def strip_emojis(text: str) -> str:
    """Убирает эмодзи и лишние пробелы."""
    return re.sub(r"\s+", " ", EMOJI_RE.sub("", text)).strip()


def clean_single_line(text: str, max_len: int = 80) -> str:
    """Очищает однострочное поле от управляющих символов и обрезает длину."""
    text = CONTROL_CHARS_RE.sub("", text or "")
    text = normalize_currency(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len]


def strip_ad_noise(text: str) -> str:
    """Убирает рекламные подписи, ссылки, erid, ИНН/ОГРН и призывы перейти по ссылке."""
    # Отрезаем юридический хвост рекламы
    text = re.split(r"(?i)\bРеклама\.\s*", text)[0]
    text = CONTROL_CHARS_RE.sub("", text)
    text = BARE_URL_RE.sub(" ", text)
    text = re.sub(r"(?i)\berid\s*[:=]?\s*[A-Za-z0-9_-]+", " ", text)
    text = re.sub(r"(?i)\b(?:ИНН|ОГРН)\s*[:№]?\s*\d+", " ", text)

    cleaned_lines = []
    for raw_line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            if cleaned_lines and cleaned_lines[-1] != "":
                cleaned_lines.append("")
            continue

        # Пропускаем пустые строки-призывы с ссылками или соцсетями
        probe = strip_emojis(line).strip("•🔸🔹🔥✅⚡!*—–-:, ")
        if not probe:
            continue
        if CTA_LINE_RE.match(probe) and not re.search(r"\d+\s*(?:%|₽|р\.?\b)", probe, re.I):
            continue
        if probe.lower() in {"вк", "max", "мах", "вконтакте", "подписаться", "подробнее"}:
            continue

        # Убираем висячие обороты «по ссылке:» после удаления URL
        line = re.sub(r"(?i)\bпо\s+(?:этой\s+)?ссылке\s*[:—–-]*\s*", " ", line)
        line = re.sub(r"(?i)\s*[:—–-]\s*$", "", line)
        line = re.sub(r"[ \t]{2,}", " ", line).strip()
        if not line or re.fullmatch(r"\d+[.)]", line):
            continue

        cleaned_lines.append(normalize_currency(line))

    while cleaned_lines and cleaned_lines[0] == "":
        cleaned_lines.pop(0)
    while cleaned_lines and cleaned_lines[-1] == "":
        cleaned_lines.pop()

    return "\n".join(cleaned_lines)


def is_valid_code(raw: str, from_explicit_source: bool = False) -> bool:
    """Проверяет, похожа ли строка на реальный промокод."""
    code = raw.strip(".,;:!?()[]\"'«»—–-•* ")
    if not (3 <= len(code) <= 24):
        return False
    if any(ch.isspace() for ch in code):
        return False
    if not re.fullmatch(r"[A-Za-zА-Яа-яЁё0-9_-]+", code):
        return False

    low = code.lower()
    if low in STOP_WORDS or low.startswith(ERID_PREFIXES):
        return False

    # Отсекаем года, цены и слишком короткие числа
    if code.isdigit():
        if not (6 <= len(code) <= 15):
            return False
        if code in {"2024", "2025", "2026", "2027", "2028"}:
            return False

    # Обычные строчные русские слова не являются кодами
    if re.fullmatch(r"[а-яё]+", code):
        return False

    # Чисто строчную латиницу пропускаем только из явных тегов/меток
    if re.fullmatch(r"[a-z]+", code) and not from_explicit_source:
        return False

    # Кириллицу без цифр и не в верхнем регистре пропускаем только из явных источников
    if re.search(r"[а-яё]", code) and not re.search(r"\d", code) and not code.isupper():
        if not from_explicit_source:
            return False

    return True


def extract_codes(text: str, code_tags: list) -> list:
    """Вытаскивает уникальные промокоды из <code>-тегов и текста поста."""
    found = []
    seen = set()

    def add_candidate(val: str, explicit: bool):
        cleaned = val.strip(".,;:!?()[]\"'«»—–-•* ")
        if is_valid_code(cleaned, from_explicit_source=explicit):
            key = cleaned.upper()
            if key not in seen:
                seen.add(key)
                found.append(cleaned)

    # 1. Теги <code> (моноширинный текст в Telegram)
    for tag_val in code_tags:
        for token in tag_val.split():
            add_candidate(token, explicit=True)

    # 2. Явные формулировки «промокод ... CODE» или «коду ... CODE»
    explicit_pattern = re.compile(
        r"(?i)(?:промокод[а-яё]*|коду?)\s*(?:на\s+скидку[^:\n—–-]{0,25})?[:\s—–-]+\s*([A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9_-]{2,23})"
    )
    for match in explicit_pattern.finditer(text):
        add_candidate(match.group(1), explicit=True)

    # 3. Код в начале строки перед описанием скидки (с тире или без)
    line_pattern = re.compile(
        r"(?im)^[•🔸🔹🔥✅⚡*\s—–-]*([A-Za-z0-9][A-Za-z0-9_-]{3,23})\s+(?:[—–-]+\s*)?(?:скидк|минус|-\s*\d|\d+\s*%|получ|покупай|ролл|доп\.)"
    )
    for match in line_pattern.finditer(text):
        add_candidate(match.group(1), explicit=False)

    # 4. Отдельная строка только с кодом, а скидка идёт следующей строкой
    lines = [ln.strip() for ln in text.splitlines()]
    for idx in range(len(lines) - 1):
        curr = lines[idx].strip("•🔸🔹🔥✅⚡*—–- ")
        nxt = lines[idx + 1]
        if not curr or " " in curr or not DISCOUNT_HINT_RE.search(nxt):
            continue
        if re.search(r"\d", curr) or (curr.isupper() and len(curr) >= 4):
            add_candidate(curr, explicit=False)

    return found[:MAX_CODES_PER_POST]


def get_code_context(text: str, code: str) -> str:
    """Возвращает строку с кодом и следующую строку (если выгода вынесена туда)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    low_code = code.lower()
    for idx, line in enumerate(lines):
        if low_code in line.lower():
            if idx + 1 < len(lines) and not DISCOUNT_HINT_RE.search(line):
                return f"{line}\n{lines[idx + 1]}"
            return line
    return ""


def detect_store_and_category(text: str, default_store: str | None) -> tuple[str, str]:
    """Определяет магазин и категорию по ключевым словам."""
    low = text.lower()
    for store, category, keywords in STORE_CATALOG:
        if any(kw in low for kw in keywords):
            return store, category
    if default_store:
        for store, category, _ in STORE_CATALOG:
            if store == default_store:
                return store, category
        return default_store, "Другое"
    return "Магазин / Сервис", "Другое"


def detect_type(text: str, code_context: str) -> str:
    """Определяет тип промокода с приоритетом строки конкретного кода."""
    for chunk in (code_context, text):
        low = chunk.lower()
        if not low:
            continue
        if "повторн" in low or "для всех" in low or "на любой заказ" in low or "на каждый заказ" in low:
            return "all"
        if any(w in low for w in ["первый заказ", "первую покупку", "новых пользовател", "новых клиент", "ранее не покупал"]):
            return "first"
        if any(w in low for w in ["в подарок", "подарок при заказе"]):
            return "gift"
        if "бесплатная доставка" in low:
            return "delivery"
    return "all"


def extract_title(text: str, code: str, code_context: str) -> str:
    """Подбирает точный и читаемый заголовок выгоды для конкретного кода."""
    # 1. Ищем описание выгоды рядом с самим кодом (важно для постов с несколькими кодами)
    if code_context:
        for line in code_context.splitlines():
            clean_ln = strip_emojis(line).strip("•🔸🔹🔥✅⚡!*—–- ")
            # Убираем сам код из начала строки, чтобы не дублировать его в заголовке
            stripped_ln = re.sub(rf"(?i)^`?{re.escape(code)}`?\s*[—–:-]*\s*", "", clean_ln).strip()
            if stripped_ln and DISCOUNT_HINT_RE.search(stripped_ln):
                return clean_single_line(stripped_ln[0].upper() + stripped_ln[1:], 80)

    # 2. Первая строка поста, если в ней уже указана скидка
    for line in text.splitlines():
        clean_ln = strip_emojis(line).strip("•🔸🔹🔥✅⚡!*—–- ")
        if len(clean_ln) >= 8 and DISCOUNT_HINT_RE.search(clean_ln):
            return clean_single_line(clean_ln, 80)

    # 3. Запасной вариант — первая осмысленная строка без эмодзи
    for line in text.splitlines():
        clean_ln = strip_emojis(line).strip("•🔸🔹🔥✅⚡!*—–- ")
        if len(clean_ln) >= 8:
            return clean_single_line(clean_ln, 80)

    return "Скидка по промокоду"


def extract_expires_info(text: str, post_dt: datetime.datetime) -> tuple[str, str]:
    """Ищет дату окончания акции и возвращает (подпись, YYYY-MM-DD)."""
    post_date = post_dt.astimezone(MSK_TZ).date()

    def build_date(day: int, month: int, year_raw: str | None) -> datetime.date | None:
        if year_raw:
            year = int(year_raw)
            if year < 100:
                year += 2000
        else:
            year = post_date.year
            if month < post_date.month and (post_date.month - month) >= 6:
                year += 1
        try:
            return datetime.date(year, month, day)
        except ValueError:
            return None

    # Формат «до/по 31.12» или «до 31.12.2026»
    m_num = re.search(r"(?i)\b(?:до|по)\s+(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?\b", text)
    if m_num:
        dt = build_date(int(m_num.group(1)), int(m_num.group(2)), m_num.group(3))
        if dt:
            return f"До {dt.strftime('%d.%m')}", dt.isoformat()

    # Формат «до/по 11 января» или «только 19 декабря»
    month_pat = "|".join(MONTH_MAP.keys())
    m_txt = re.search(rf"(?i)\b(?:до|по|только)\s+(\d{{1,2}})\s+({month_pat})[а-яё]*", text)
    if m_txt:
        day = int(m_txt.group(1))
        month_stem = m_txt.group(2).lower()
        month = MONTH_MAP.get(month_stem)
        if month:
            dt = build_date(day, month, None)
            if dt:
                label_tail = clean_single_line(m_txt.group(0).split(None, 1)[1], 24)
                return f"До {label_tail}", dt.isoformat()

    return "", ""


def format_conditions(cleaned_body: str, title: str) -> str:
    """Формирует описание с сохранением переносов строк и без повтора заголовка."""
    lines = [ln.strip() for ln in cleaned_body.splitlines()]
    norm_title = re.sub(r"[^a-zа-яё0-9]+", "", strip_emojis(title).lower())

    result = []
    for idx, line in enumerate(lines):
        if idx == 0 and norm_title:
            norm_line = re.sub(r"[^a-zа-яё0-9]+", "", strip_emojis(line).lower())
            if norm_line and (norm_line == norm_title or norm_line.startswith(norm_title)):
                continue
        if not line and (not result or result[-1] == ""):
            continue
        result.append(line)

    while result and result[0] == "":
        result.pop(0)
    while result and result[-1] == "":
        result.pop()

    text = "\n".join(result)
    if len(text) > MAX_CONDITIONS_LEN:
        text = text[:MAX_CONDITIONS_LEN].rsplit(" ", 1)[0] + "…"
    return text


def fetch_channel_html(username: str) -> str:
    """Загружает HTML веб-превью канала по HTTPS с лимитом размера и таймаутом."""
    if not re.fullmatch(r"[A-Za-z0-9_]{3,64}", username):
        raise ValueError(f"Некорректное имя канала: {username}")

    url = f"https://t.me/s/{username}"
    opener = urllib.request.build_opener(HttpsOnlyRedirectHandler())
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; PromoSrezBot/1.0)",
            "Accept-Language": "ru-RU,ru;q=0.9",
        },
    )
    with opener.open(req, timeout=REQUEST_TIMEOUT) as resp:
        raw = resp.read(MAX_RESPONSE_BYTES)
        return raw.decode("utf-8", errors="replace")


def parse_date_dt(date_str: str) -> datetime.datetime:
    """Разбирает ISO-дату поста или возвращает текущее время UTC."""
    if date_str:
        try:
            dt = datetime.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            return dt.astimezone(datetime.timezone.utc)
        except ValueError:
            pass
    return datetime.datetime.now(datetime.timezone.utc)


def load_existing() -> list:
    """Загружает прошлую базу только при совпадении версии схемы."""
    if not os.path.exists(OUTPUT_FILE):
        return []
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("schemaVersion") != SCHEMA_VERSION:
            return []
        items = data.get("items", [])
        return items if isinstance(items, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def atomic_write_json(path: str, payload: dict) -> None:
    """Атомарная запись JSON через временный файл."""
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    today_msk = now.astimezone(MSK_TZ).date()
    cutoff = now - datetime.timedelta(days=MAX_AGE_DAYS)

    by_key = {}

    # Сохраняем свежие прошлые записи на случай временной недоступности канала
    for item in load_existing():
        if not isinstance(item, dict) or not item.get("code"):
            continue
        dt = parse_date_dt(str(item.get("createdAt", "")))
        if dt < cutoff:
            continue
        exp_iso = str(item.get("expiresDate", ""))
        if exp_iso:
            try:
                exp_date = datetime.date.fromisoformat(exp_iso)
                if dt.astimezone(MSK_TZ).date() <= exp_date < today_msk:
                    continue
            except ValueError:
                pass
        by_key[str(item["code"]).strip().upper()] = item

    # Собираем свежие посты из всех каналов
    for ch in CHANNELS:
        username = ch["username"]
        try:
            page_html = fetch_channel_html(username)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            print(f"[WARN] Ошибка загрузки @{username}: {exc}")
            continue

        tg_parser = TelegramWebParser()
        tg_parser.feed(page_html)

        for msg in tg_parser.messages:
            raw_text = msg.get("text", "")
            if not raw_text or "Please open Telegram to view this post" in raw_text:
                continue

            post_dt = parse_date_dt(msg.get("date", ""))
            if post_dt < cutoff:
                continue

            cleaned_body = strip_ad_noise(raw_text)
            if not cleaned_body:
                continue

            codes = extract_codes(cleaned_body, msg.get("code_tags", []))
            if not codes:
                continue

            expires_label, expires_iso = extract_expires_info(cleaned_body, post_dt)
            # Отсекаем точно истёкшие акции (если срок не был раньше даты самого поста)
            if expires_iso:
                exp_date = datetime.date.fromisoformat(expires_iso)
                if post_dt.astimezone(MSK_TZ).date() <= exp_date < today_msk:
                    continue

            store, category = detect_store_and_category(cleaned_body, ch["default_store"])
            created_at = post_dt.isoformat()
            post_path = msg.get("post", "")
            source_url = (
                f"https://t.me/{post_path}"
                if re.fullmatch(r"[A-Za-z0-9_]+/\d+", post_path)
                else f"https://t.me/{username}"
            )

            for code in codes:
                code_ctx = get_code_context(cleaned_body, code)
                title = extract_title(cleaned_body, code, code_ctx)
                promo_type = detect_type(cleaned_body, code_ctx)
                conditions = format_conditions(cleaned_body, title)
                key = code.upper()

                # Обновляем запись, если она новая или свежее уже найденной
                existing = by_key.get(key)
                if existing and existing.get("createdAt", "") > created_at:
                    continue

                item_id = hashlib.sha256(f"{key}:{store}".encode("utf-8")).hexdigest()[:12]
                by_key[key] = {
                    "id": item_id,
                    "store": clean_single_line(store, 50),
                    "category": category,
                    "title": title,
                    "code": code,
                    "type": promo_type,
                    "expiresAt": expires_label,
                    "expiresDate": expires_iso,
                    "conditions": conditions,
                    "source": f"@{username}",
                    "sourceUrl": source_url,
                    "createdAt": created_at,
                }

    items = sorted(
        by_key.values(),
        key=lambda x: x.get("createdAt", ""),
        reverse=True,
    )[:MAX_ITEMS]

    payload = {
        "schemaVersion": SCHEMA_VERSION,
        "updatedAt": now.isoformat(),
        "count": len(items),
        "items": items,
    }

    atomic_write_json(OUTPUT_FILE, payload)
    print(f"[OK] Сохранено промокодов: {len(items)}")


if __name__ == "__main__":
    main()
