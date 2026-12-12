import os       # Библиотека для чтения переменной GROQ_API_KEY из окружения
import re       # Библиотека регулярных выражений для поиска номеров телефонов и ключевых слов
import aiohttp  # Асинхронные HTTP-запросы к ИИ API

# Адрес сверхбыстрого API Groq (совместим с форматом OpenAI)
GROQ_API_URL = "https://groq.com"


def extract_belarus_phone(text: str) -> str | None:
    """
    Ищет в сообщении клиента белорусский номер телефона (+375..., 375..., 8029..., 8033..., 8044..., 8025...).
    Возвращает очищенный номер телефона или None, если номера в тексте нет.
    """
    # Убираем пробелы, скобки и дефисы, чтобы поймать любой формат записи номера
    cleaned = re.sub(r"[\s\-\(\)]", "", text)
    # Ищем шаблон белорусского номера
    match = re.search(r"(\+?375\d{9}|80\d{9})", cleaned)
    if match:
        return match.group(1)
    return None


def smart_local_rag_reply(user_message: str, kb_text: str) -> str:
    """
    Умный встроенный RAG-движок (работает мгновенно и бесплатно даже без внешних API-ключей).
    Разбивает базу знаний компании на смысловые строки, находит самые релевантные под вопрос клиента
    и формирует ответ менеджера по продажам с закрытием на контакт.
    """
    msg_lower = user_message.lower()

    # Разбиваем текст базы знаний на отдельные строки и убираем пустые
    lines = [line.strip() for line in kb_text.split("\n") if line.strip()]

    # Выделяем ключевые слова из вопроса клиента (длиной от 3 букв)
    query_words = [w for w in re.findall(r"[а-яёa-z0-9]+", msg_lower) if len(w) >= 3]

    # Если клиент просто поздоровался — кратко представляемся и предлагаем помощь по услугам
    greetings = ("привет", "здравствуйте", "добрый", "хай", "здарова")
    if any(msg_lower.startswith(g) for g in greetings) and len(query_words) <= 2:
        company_line = lines[0] if lines else "Наша компания"
        return (
            f"Здравствуйте! 👋 Рад помочь вам с выбором.\n"
            f"<b>{company_line}</b>\n\n"
            f"Подскажите, какая именно услуга или стоимость вас интересует? Подберу лучший вариант и расскажу про бонусы!"
        )

    # Оцениваем каждую строку базы знаний по совпадению корней слов с вопросом клиента
    scored_lines = []
    for line in lines:
        line_lower = line.lower()
        score = 0
        for word in query_words:
            # Сравниваем по первым 4 буквам слова, чтобы учитывать падежи ("цена/цены", "мойка/мойку")
            stem = word[:4]
            if stem in line_lower:
                score += 1
        # Если клиент спрашивает про цену/стоимость — повышаем приоритет строк с "BYN"
        if any(w in msg_lower for w in ("цен", "скольк", "стои", "прайс")) and "byn" in line_lower:
            score += 2
        # Если спрашивает про адрес/график — повышаем приоритет первой строки
        if any(w in msg_lower for w in ("адрес", "где", "находит", "работает", "график", "время")) and line == lines[0]:
            score += 3

        if score > 0:
            scored_lines.append((score, line))

    # Сортируем найденные факты по релевантности (самые точные сверху)
    scored_lines.sort(key=lambda item: item[0], reverse=True)

    # Если нашли подходящие строки в базе знаний — собираем красивый ответ менеджера
    if scored_lines:
        top_facts = "\n".join(f"• {item[1].lstrip('- ')}" for item in scored_lines[:3])
        return (
            f"Вот точная информация по вашему вопросу:\n\n"
            f"{top_facts}\n\n"
            f"💡 <i>Хотите, подберу удобное время или закреплю за вами бонус? "
            f"Просто напишите ваш номер телефона (например, +375 29 ...), и администратор свяжется с вами!</i>"
        )

    # Если вопрос нестандартный (не найден в прайсе) — не выдумываем, а переводим на специалиста
    all_services = "\n".join(f"• {line.lstrip('- ')}" for line in lines[:4])
    return (
        f"Чтобы дать вам максимально точный расчёт по этому вопросу, лучше уточнить детали у нашего старшего мастера.\n\n"
        f"Основные направления, с которыми мы работаем:\n{all_services}\n\n"
        f"📞 <b>Оставьте ваш номер телефона прямо здесь</b> — передам его специалисту, и он перезвонит вам в течение 5 минут!"
    )


async def generate_ai_response(user_message: str, kb_name: str, kb_text: str, history: list[dict]) -> str:
    """
    Главная функция генерации ответа ИИ-менеджера:
    1. Если в .env задан GROQ_API_KEY — отправляет запрос в Llama 3.3 70B с ролью старшего продажника.
    2. Если ключ не задан или API недоступен — мгновенно отвечает через умный встроенный RAG-движок.
    """
    groq_key = os.getenv("GROQ_API_KEY", "").strip()

    # Если ключа нет — сразу используем встроенный умный RAG-движок
    if not groq_key:
        return smart_local_rag_reply(user_message, kb_text)

    # Системная инструкция: превращаем нейросеть в топ-менеджера по продажам, который знает только базу компании
    system_prompt = (
        f"Ты — вежливый, живой и опытный старший менеджер по продажам компании «{kb_name}» (Беларусь).\n"
        f"Твоя задача: консультировать клиента СТРОГО по приведённой ниже базе знаний и мягко закрывать диалог на запись или оставление номера телефона.\n"
        f"Правила:\n"
        f"1. Отвечай кратко, по делу (3–5 предложений), дружелюбно, используй валюту BYN.\n"
        f"2. НИКОГДА не выдумывай услуги, цены или адреса, которых нет в базе знаний.\n"
        f"3. В конце ответа задавай лёгкий уточняющий вопрос или предлагай оставить номер телефона для консультации/записи.\n\n"
        f"БАЗА ЗНАНИЙ КОМПАНИИ:\n{kb_text}"
    )

    # Формируем историю сообщений для сохранения контекста беседы
    messages = [{"role": "system", "content": system_prompt}]
    for item in history[-6:]:
        messages.append(item)
    messages.append({"role": "user", "content": user_message})

    headers = {
        "Authorization": f"Bearer {groq_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": messages,
        "temperature": 0.4,  # Низкая температура, чтобы бот не фантазировал мимо прайса
        "max_tokens": 450
    }

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(GROQ_API_URL, headers=headers, json=payload, timeout=12) as response:
                if response.status != 200:
                    print(f"[Groq API] Код ответа: {response.status}, переключаюсь на локальный RAG")
                    return smart_local_rag_reply(user_message, kb_text)
                data = await response.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception as error:
            print(f"[Ошибка Groq API]: {error}")
            return smart_local_rag_reply(user_message, kb_text)