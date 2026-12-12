import time  # Библиотека для антиспам-паузы между сообщениями
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# Импортируем базу знаний, функции профиля и ИИ-движок
from storage import PRESET_KNOWLEDGE_BASES, get_user_profile, update_user_profile
from ai_engine import extract_belarus_phone, generate_ai_response

router = Router()

# Твои контакты и ID для безлимитного режима 24/7
DEV_USERNAME = "@jensheny"
PORTFOLIO_CHANNEL = "https://t.me/+7NIkcum_v19mMjEy"
VIP_IDS = [636499482]
DEMO_MSG_LIMIT = 15  # Максимум сообщений для одного гостя в демо-режиме


class CustomKBSetup(StatesGroup):
    """Состояния для загрузки заказчиком своей базы знаний (прайса/описания бизнеса)."""
    waiting_for_company_name = State()  # Шаг 1: ждём название компании
    waiting_for_kb_text = State()       # Шаг 2: ждём текст с услугами, ценами и адресом


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Нижнее меню управления ИИ-консультантом."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🏢 Выбрать нишу бизнеса"), KeyboardButton(text="🪄 Обучить на моём бизнесе")],
            [KeyboardButton(text="📄 Посмотреть базу знаний"), KeyboardButton(text="🧹 Сбросить диалог")],
            [KeyboardButton(text="👨‍💻 Заказать такого ИИ-бота")]
        ],
        resize_keyboard=True
    )


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Кнопка отмены на время загрузки своего прайса."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True
    )


def get_niches_inline_keyboard() -> InlineKeyboardMarkup:
    """Инлайн-кнопки быстрого переключения готовых бизнес-ниш."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚗 Детейлинг-студия (Минск)", callback_data="niche_detailing")],
        [InlineKeyboardButton(text="🦷 Стоматология (Минск)", callback_data="niche_dental")],
        [InlineKeyboardButton(text="💇‍♀️ Студия красоты (Минск)", callback_data="niche_beauty")]
    ])


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Приветствие и объяснение возможностей умного ИИ-менеджера."""
    await state.clear()
    profile = get_user_profile(message.from_user.id)

    await message.answer(
        f"Привет, <b>{message.from_user.first_name}</b>! 👋\n"
        f"Я — <b>умный ИИ-консультант и менеджер по продажам</b> для бизнеса.\n\n"
        f"📌 Сейчас я работаю от лица компании:\n"
        f"<b>{profile['kb_name']}</b>\n\n"
        f"<b>Чем я отличаюсь от обычных ботов:</b>\n"
        f"• Отвечаю строго по прайсу и регламенту компании (не выдумываю цены).\n"
        f"• Сам веду клиента к записи и перехватываю номер телефона (<code>+375...</code>) для CRM.\n"
        f"• Вы можете нажать <b>«🪄 Обучить на моём бизнесе»</b>, отправить свой прайс — и сразу протестировать меня на своей компании!\n\n"
        f"💬 <i>Напишите любой вопрос в чат (например: «Сколько стоит и где вы находитесь?») 👇</i>",
        reply_markup=get_main_keyboard(),
        parse_mode="HTML"
    )


@router.message(F.text == "❌ Отмена")
async def cancel_action(message: Message, state: FSMContext):
    """Отмена загрузки своей базы знаний."""
    await state.clear()
    await message.answer("Действие отменено. Можете продолжать общение с ИИ-менеджером 👇", reply_markup=get_main_keyboard())


@router.message(F.text == "🏢 Выбрать нишу бизнеса")
async def choose_niche(message: Message):
    """Показывает кнопки готовых ниш бизнеса для быстрого теста."""
    await message.answer(
        "Выберите готовую компанию, от лица которой я буду консультировать клиентов 👇",
        reply_markup=get_niches_inline_keyboard()
    )


@router.callback_query(F.data.startswith("niche_"))
async def process_niche_switch(callback: CallbackQuery):
    """Мгновенно переключает базу знаний на выбранную нишу."""
    niche_key = callback.data.replace("niche_", "")
    selected = PRESET_KNOWLEDGE_BASES.get(niche_key)

    if selected:
        update_user_profile(
            callback.from_user.id,
            kb_name=selected["name"],
            kb_text=selected["text"],
            history=[]
        )
        await callback.message.edit_text(
            f"✅ База знаний переключена!\n"
            f"Теперь я консультирую как старший менеджер:\n<b>{selected['name']}</b>\n\n"
            f"💬 Задайте мне любой вопрос по услугам или ценам!",
            parse_mode="HTML"
        )
    await callback.answer()
@router.message(F.text == "📄 Посмотреть базу знаний")
async def show_kb(message: Message):
    """Показывает заказчику, на каких данных прямо сейчас обучен бот."""
    profile = get_user_profile(message.from_user.id)
    await message.answer(
        f"📚 <b>Активная база знаний ({profile['kb_name']}):</b>\n\n"
        f"<i>{profile['kb_text']}</i>\n\n"
        f"💡 Задайте вопрос по этим данным или загрузите свои через <b>«🪄 Обучить на моём бизнесе»</b>.",
        parse_mode="HTML"
    )


@router.message(F.text == "🧹 Сбросить диалог")
async def reset_history(message: Message):
    """Очищает память текущего разговора, чтобы начать тест заново."""
    update_user_profile(message.from_user.id, history=[])
    await message.answer("🧹 Память диалога очищена! Можете начать разговор как новый клиент.")


# --- РЕЖИМ «ОБУЧИТЬ НА МОЁМ БИЗНЕСЕ» (FSM) ---

@router.message(F.text == "🪄 Обучить на моём бизнесе")
async def custom_kb_start(message: Message, state: FSMContext):
    """Шаг 1: просим ввести название компании заказчика."""
    await state.set_state(CustomKBSetup.waiting_for_company_name)
    await message.answer(
        "🪄 <b>Режим мгновенного обучения под ваш бизнес!</b>\n\n"
        "Шаг 1 из 2. Напишите <b>название вашей компании и город</b>\n"
        "<i>(например: Автосервис «МоторМастер», Минск)</i>:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )


@router.message(CustomKBSetup.waiting_for_company_name)
async def custom_kb_name(message: Message, state: FSMContext):
    """Шаг 2: сохраняем название и просим прайс / описание услуг."""
    company_name = message.text.strip()[:80]
    await state.update_data(kb_name=company_name)
    await state.set_state(CustomKBSetup.waiting_for_kb_text)

    await message.answer(
        f"Отлично: <b>{company_name}</b>!\n\n"
        f"Шаг 2 из 2. Отправьте одним сообщением <b>ваши услуги, цены, адрес и условия работы</b> "
        f"(можно просто скопировать текст из Instagram или с сайта, до 2000 символов):",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )


@router.message(CustomKBSetup.waiting_for_kb_text)
async def custom_kb_text(message: Message, state: FSMContext):
    """Сохраняем пользовательскую базу знаний и сразу включаем режим консультации."""
    kb_text = message.text.strip()[:2000]
    data = await state.get_data()
    company_name = data["kb_name"]

    update_user_profile(
        message.from_user.id,
        kb_name=company_name,
        kb_text=kb_text,
        history=[]
    )
    await state.clear()

    await message.answer(
        f"🚀 <b>Готово! Я изучил данные компании «{company_name}»!</b>\n\n"
        f"Теперь напишите мне в чат любой вопрос от лица вашего клиента (про цены, адрес или запись) — и посмотрите, как я продаю ваши услуги 👇",
        reply_markup=get_main_keyboard(),
        parse_mode="HTML"
    )


@router.message(F.text == "👨‍💻 Заказать такого ИИ-бота")
async def order_ai_bot(message: Message):
    """Бизнес-блок для продажи разработки ИИ-консультанта под ключ."""
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Обсудить внедрение с разработчиком", url="https://t.me/jensheny")],
        [InlineKeyboardButton(text="📸 Смотреть все кейсы в портфолио", url=PORTFOLIO_CHANNEL)]
    ])

    await message.answer(
        "🤖 <b>Внедрю ИИ-менеджера в ваш бизнес под ключ за 2–3 дня!</b>\n\n"
        "<b>Что входит в разработку:</b>\n"
        "• Обучение на ваших прайсах, регламентах, PDF-документах и сайте.\n"
        "• Автоматический сбор заявок (имя + телефон) и отправка в Telegram / Google Таблицу / CRM (Битрикс24, amoCRM).\n"
        "• Работа 24/7 без выходных, больничных и потери горячих лидов ночью.\n\n"
        "💰 Стоимость разработки под ключ: <b>от 350 до 700 BYN</b>.\n"
        f"📩 Пишите в личку: {DEV_USERNAME} 👇",
        reply_markup=inline_kb,
        parse_mode="HTML"
    )


# --- ОСНОВНОЙ ДИАЛОГ С ИИ-МЕНЕДЖЕРОМ И ДЕТЕКТОРОМ ЛИДОВ ---

@router.message(F.text)
async def handle_client_question(message: Message):
    """Обрабатывает любой текстовый вопрос клиента, ловит телефон и генерирует ответ ИИ."""
    user_id = message.from_user.id
    profile = get_user_profile(user_id)
    now = time.time()

    # Антиспам-защита (не чаще 1 сообщения в 3 секунды для гостей)
    if user_id not in VIP_IDS and (now - profile.get("last_msg_time", 0) < 3):
        await message.answer("⏳ Подождите пару секунд, я формулирую ответ...")
        return

    # Проверка демо-лимита (15 сообщений для гостей, безлимит для VIP)
    used = profile.get("messages_used", 0)
    if user_id not in VIP_IDS and used >= DEMO_MSG_LIMIT:
        await message.answer(
            f"⏳ <b>Демо-лимит ({DEMO_MSG_LIMIT} сообщений) исчерпан.</b>\n\n"
            f"Чтобы запустить такого ИИ-менеджера для вашей компании без ограничений и с интеграцией в CRM, "
            f"напишите разработчику: {DEV_USERNAME}",
            parse_mode="HTML"
        )
        return

    # Проверяем, оставил ли клиент белорусский номер телефона
    phone = extract_belarus_phone(message.text)
    if phone:
        update_user_profile(user_id, last_msg_time=now, messages_used=used + 1)
        await message.answer(
            f"✅ <b>Спасибо! Ваша заявка принята, номер {phone} передан администратору.</b>\n"
            f"Мы свяжемся с вами в ближайшие 5 минут!\n\n"
            f"────────────────────\n"
            f"👀 <i>Так в реальном проекте выглядит мгновенное уведомление для владельца бизнеса / CRM:</i>\n"
            f"🚨 <b>НОВЫЙ ГОРЯЧИЙ ЛИД!</b>\n"
            f"🏢 Компания: <b>{profile['kb_name']}</b>\n"
            f"👤 Клиент: {message.from_user.full_name} (@{message.from_user.username or 'скрыт'})\n"
            f"📞 Телефон: <code>{phone}</code>",
            parse_mode="HTML"
        )
        return

    # Показываем статус «печатает...» в шапке Telegram для ощущения живого собеседника
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")

    # Генерируем ответ ИИ-менеджера строго по базе знаний
    ai_reply = await generate_ai_response(
        user_message=message.text,
        kb_name=profile["kb_name"],
        kb_text=profile["kb_text"],
        history=profile.get("history", [])
    )

    # Сохраняем последние 6 реплик в историю диалога и увеличиваем счётчик
    history = profile.get("history", [])
    history.append({"role": "user", "content": message.text})
    history.append({"role": "assistant", "content": ai_reply})

    update_user_profile(
        user_id,
        history=history[-6:],
        messages_used=used + 1,
        last_msg_time=now
    )

    await message.answer(ai_reply, parse_mode="HTML")
