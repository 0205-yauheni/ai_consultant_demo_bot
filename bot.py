import asyncio  # Библиотека для асинхронного запуска бота
import os       # Библиотека для чтения токена из переменных окружения
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher

# Импортируем роутер со всеми обработчиками из handlers.py
from handlers import router

# Загружаем переменные из .env (при локальном запуске)
load_dotenv()

# Берём токен бота (на Bothost переменная обычно называется TOKEN)
BOT_TOKEN = os.getenv("TOKEN") or os.getenv("BOT_TOKEN")


async def main():
    """Главная точка входа для запуска ИИ-консультанта."""
    if not BOT_TOKEN:
        raise ValueError("Ошибка: не найден токен бота! Укажите TOKEN в .env или в настройках Bothost.")

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Подключаем роутер с кнопками и ИИ-логикой
    dp.include_router(router)

    print("Демо-бот ИИ-Консультант для бизнеса успешно запущен!")
    # Очищаем накопившиеся апдейты и запускаем поллинг
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())