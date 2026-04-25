# bot.py — точка входа, запуск бота

import sys
import os

# Добавляем корневую папку проекта в sys.path,
# чтобы Python находил модули database, handlers, scheduler и т.д.
# независимо от того, из какой директории запускается бот (Railway, Docker и др.)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties

from config import BOT_TOKEN
from database.db import init_db, get_all_bookings
from handlers import user, admin
from scheduler.reminder import start_scheduler, restore_reminders

# Настройка логгирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot):
    """Действия при запуске бота."""
    logger.info("Инициализация базы данных...")
    init_db()

    logger.info("Запуск планировщика...")
    start_scheduler()

    logger.info("Восстановление напоминаний из БД...")
    bookings = get_all_bookings()
    restore_reminders(bot, bookings)

    logger.info("Бот запущен и готов к работе!")


async def on_shutdown(bot: Bot):
    """Действия при остановке бота."""
    from scheduler.reminder import stop_scheduler
    stop_scheduler()
    logger.info("Бот остановлен.")


async def main():
    """Главная функция запуска."""
    # Создаём бота и диспетчер
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Регистрируем startup/shutdown
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # Регистрируем роутеры
    dp.include_router(admin.router)   # Сначала Admin (приоритет)
    dp.include_router(user.router)    # Потом User

    # Запускаем polling
    logger.info("Запуск polling...")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
