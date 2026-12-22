import datetime
import hashlib
import html
import json
import os
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser

# Список публичных каналов для парсинга через веб-превью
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

# Известные магазины и их категории
STORE_CATALOG = [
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
    ("Магнит", "Еда и доставка", ["магнит", "м.косметик"]),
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

# Стоп-слова, которые точно не являются промокодами
STOP_WORDS = {
    "скидка", "скидку", "скидки", "акция", "акции", "ссылке", "ссылка", "заказ",
    "только", "новый", "новых", "подарок", "рублей", "бесплатно", "максимум",
    "примени", "применяй", "применяйте", "вводи", "вводите", "действует",
    "товары", "товаров", "сайте", "приложении", "города", "всех", "набор",
    "подробнее", "реклама", "промокод", "промокоду", "промокоды", "купон",
    "яндекс", "ozon", "wildberries", "telegram", "max", "мах", "вк", "рф",
    "мо", "сша", "инн", "огрн", "erid", "ооо", "пао", "ао", "ип", "byn",
    "kzt", "руб", "доставка", "доставку", "корзину", "тариф", "подписки",
    "получи", "получите", "покупай", "забирай", "переходи", "оформляй",
}

# Регулярка для вырезания управляющих символов
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class TelegramWebParser(HTMLParser):
    """Безопасный потоковый парсер веб-ленты t.me/s/<channel>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.messages = []
        self.in_msg = False
        self.msg_depth = 0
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
                if self.in_text:
                    self.text_depth += 1
                elif "tgme_widget_message_text" in classes:
                    self.in_text = True
                    self.text_depth = 1
            elif tag == "br" and self.in_text:
                self.text_parts.append("\n")
            elif tag == "code" and self.in_text:
                self.in_code = True
                self.code_buf = []
            elif tag == "time" and "datetime" in attr_dict:
                self.current["date"] = attr_dict["datetime"]
        else:
            if tag == "div" and "tgme_widget_message" in classes and "data-post" in attr_dict:
                self.in_msg = True
                self.msg_depth = 1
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
            if self.in_text:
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


def clean_text(text: str, max_len: int = 300) -> str:
    """Удаляет управляющие символы, лишние пробелы и обрезает длину."""
    text = html.unescape(text or "")
    text = CONTROL_CHARS_RE.sub("", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:max_len]


def strip_ad_noise(text: str) -> str:
    """Убирает рекламную маркировку (erid, ИНН, ОГРН) и ссылки из текста."""
    # Отрезаем юридический хвост рекламы
    text = re.split(r"(?i)\bРеклама\.\s*", text)[0]
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"(?i)\berid\s*[:=]?\s*[A-Za-z0-9_-]+", " ", text)
    text = re.sub(r"(?i)\b(?:ИНН|ОГРН)\s*[:№]?\s*\d+", " ", text)
    text = re.sub(r"(?i)Все лучшие скидки здесь.*", "", text)
    text = re.sub(r"(?i)Промокоды в МАХ.*", "", text)
    return text.strip()


def is_valid_code(raw: str, from_explicit_source: bool = False) -> bool:
    """Проверяет, похожа ли строка на реальный промокод, а не на мусор или erid."""
    code = raw.strip(".,;:!?()[]\"'«»—–- ")
    if not (3 <= len(code) <= 24):
        return False
    if any(ch.isspace() for ch in code):
        return False
    if not re.fullmatch(r"[A-Za-zА-Яа-яЁё0-9_-]+", code):
        return False

    low = code.lower()
    if low in STOP_WORDS:
        return False

    # Отсекаем токены рекламной маркировки РФ (erid)
    if code.startswith(("2SDnj", "2Rany", "LjN8", "Kra2", "Latg")):
        return False

    # Отсекаем года и короткие числа (цены, даты)
    if code.isdigit():
        if len(code) < 6 or len(code) > 15:
            return False
        if code in {"2024", "2025", "2026", "2027", "2028"}:
            return False

    # Отсекаем обычные слова в нижнем регистре на русском
    if re.fullmatch(r"[а-яё]+", code):
        return False

    # Если код чисто из строчных латинских букв без цифр — пропускаем только из явных тегов/меток
    if re.fullmatch(r"[a-z]+", code) and not from_explicit_source:
        return False

    # Если код из кириллицы, но не заглавный и без цифр — отсекаем (кроме явных случаев)
    if re.search(r"[а-яё]", code) and not re.search(r"\d", code) and not code.isupper():
        if not from_explicit_source:
            return False

    return True


def extract_codes(text: str, code_tags: list) -> list:
    """Вытаскивает уникальные промокоды из <code>-тегов и текста поста."""
    found = []
    seen = set()

    def add_candidate(val: str, explicit: bool):
        cleaned = val.strip(".,;:!?()[]\"'«»—–- ")
        if is_valid_code(cleaned, from_explicit_source=explicit):
            key = cleaned.upper()
            if key not in seen:
                seen.add(key)
                found.append(cleaned)

    # 1. Приоритет: теги <code> (моноширинный текст в Telegram)
    for tag_val in code_tags:
        for token in tag_val.split():
            add_candidate(token, explicit=True)

    # 2. Явное упоминание рядом со словом «промокод»
    explicit_pattern = re.compile(
        r"(?i)(?:промокод[а-яё]*|коду?)\s*(?:на\s+скидку[^:\n—–-]{0,25})?[:\s—–-]+\s*([A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9_-]{2,23})"
    )
    for m in explicit_pattern.finditer(text):
        add_candidate(m.group(1), explicit=True)

    # 3. Код в начале строки перед описанием скидки (например: "GB1311 - скидка 20%")
    line_pattern = re.compile(
        r"(?im)(?:^|\n)\s*[•🔸🔹🔥✅⚡*\-–—\s]*([A-Za-z0-9][A-Za-z0-9_-]{3,20})\s*[—–-]+\s*(?:скидк|минус|-\d|\d+%|получ|покупай|ролл)"
    )
    for m in line_pattern.finditer(text):
        add_candidate(m.group(1), explicit=False)

    return found[:4]  # Не больше 4 кодов с одного поста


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


def detect_type(text: str) -> str:
    """Определяет тип промокода: первый заказ, подарок, доставка или для всех."""
    low = text.lower()
    if any(w in low for w in ["первый заказ", "первую покупку", "новых пользовател", "новых клиент", "ранее не покупал"]):
        return "first"
    if any(w in low for w in ["в подарок", "подарок при заказе"]):
        return "gift"
    if "бесплатная доставка" in low:
        return "delivery"
    return "all"


def extract_title(text: str, code: str) -> str:
    """Извлекает короткий заголовок выгоды (скидка %, сумма ₽ или первая строка)."""
    # Ищем строку, где упоминается конкретный код и размер скидки
    for line in text.splitlines():
        if code.lower() in line.lower():
            m = re.search(r"(?i)((?:скидк[аиу]\s+|минус\s+|-)[\d\s]+(?:%|₽|р\.?)(?:\s+от\s+[\d\s]+(?:₽|р\.?))?)", line)
            if m:
                return clean_text(m.group(1).replace("Р", "₽").replace("р.", "₽"), 70)

    # Общий поиск скидки по тексту
    m = re.search(r"(?i)((?:скидк[аиу]\s+(?:до\s+)?|минус\s+|-)[\d\s]+(?:%|₽|р\b)(?:\s+(?:на\s+\S+\s+)?от\s+[\d\s]+(?:₽|р\b))?)", text)
    if m:
        res = re.sub(r"\s+", " ", m.group(1)).strip()
        return clean_text(res, 70)

    # Запасной вариант: первая осмысленная строка поста
    for line in text.splitlines():
        line = line.strip("•🔸🔹🔥✅⚡!*—–- ")
        if len(line) >= 8:
            return clean_text(line, 75)
    return "Скидка по промокоду"


def extract_expires(text: str) -> str:
    """Ищет дату окончания акции, если указана в тексте."""
    m = re.search(r"(?i)(?:до|по)\s+(\d{1,2}(?:\.\d{1,2}(?:\.\d{2,4})?|\s+(?:январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр)[а-яё]*))", text)
    if m:
        return "До " + clean_text(m.group(1), 25)
    return ""


def fetch_channel_html(username: str) -> str:
    """Загружает HTML веб-превью канала по HTTPS с жёсткими лимитами."""
    if not re.fullmatch(r"[A-Za-z0-9_]{3,64}", username):
        raise ValueError(f"Некорректное имя канала: {username}")

    url = f"https://t.me/s/{username}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; PromoSrezBot/1.0)",
            "Accept-Language": "ru-RU,ru;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        # Ограничиваем объём чтения, чтобы защититься от аномально больших ответов
        raw = resp.read(MAX_RESPONSE_BYTES)
        return raw.decode("utf-8", errors="replace")


def parse_date_iso(date_str: str) -> str:
    """Приводит дату к ISO UTC или возвращает текущее время."""
    if date_str:
        try:
            dt = datetime.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            return dt.astimezone(datetime.timezone.utc).isoformat()
        except ValueError:
            pass
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_existing() -> list:
    """Загружает ранее собранные промокоды, чтобы не терять свежие при сбоях."""
    if not os.path.exists(OUTPUT_FILE):
        return []
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            items = data.get("items", [])
            return items if isinstance(items, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff = now - datetime.timedelta(days=MAX_AGE_DAYS)

    # Индекс по нормализованному промокоду для исключения дублей
    by_key = {}

    # Подгружаем актуальные старые записи
    for item in load_existing():
        if not isinstance(item, dict) or not item.get("code"):
            continue
        try:
            dt = datetime.datetime.fromisoformat(item.get("createdAt", "").replace("Z", "+00:00"))
            if dt < cutoff:
                continue
        except ValueError:
            continue
        key = str(item["code"]).strip().upper()
        by_key[key] = item

    # Парсим все каналы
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

            cleaned_body = strip_ad_noise(raw_text)
            codes = extract_codes(cleaned_body, msg.get("code_tags", []))
            if not codes:
                continue

            created_at = parse_date_iso(msg.get("date", ""))
            try:
                dt = datetime.datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                if dt < cutoff:
                    continue
            except ValueError:
                pass

            store, category = detect_store_and_category(cleaned_body, ch["default_store"])
            promo_type = detect_type(cleaned_body)
            expires_at = extract_expires(cleaned_body)
            conditions = clean_text(cleaned_body.replace("\n", " "), 220)

            post_path = msg.get("post", "")
            source_url = (
                f"https://t.me/{post_path}"
                if re.fullmatch(r"[A-Za-z0-9_]+/\d+", post_path)
                else f"https://t.me/{username}"
            )

            for code in codes:
                key = code.upper()
                item_id = hashlib.sha256(f"{key}:{store}".encode("utf-8")).hexdigest()[:12]
                by_key[key] = {
                    "id": item_id,
                    "store": clean_text(store, 50),
                    "category": category,
                    "title": extract_title(cleaned_body, code),
                    "code": code,
                    "type": promo_type,
                    "expiresAt": expires_at,
                    "conditions": conditions,
                    "source": f"@{username}",
                    "sourceUrl": source_url,
                    "createdAt": created_at,
                }

    # Сортируем от новых к старым и ограничиваем количество
    items = sorted(
        by_key.values(),
        key=lambda x: x.get("createdAt", ""),
        reverse=True,
    )[:MAX_ITEMS]

    payload = {
        "updatedAt": now.isoformat(),
        "count": len(items),
        "items": items,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"[OK] Сохранено промокодов: {len(items)}")


if __name__ == "__main__":
    main()
