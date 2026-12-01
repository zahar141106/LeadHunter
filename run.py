import asyncio

from aiogram import Bot, Dispatcher

from config import BOT_TOKEN
from bot.handlers import router, browser_manager

async def main():

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    dp.include_router(router)

    print("LeadHunter запущен!")

    try:
        await dp.start_polling(bot)

    finally:
        await browser_manager.stop_search()
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())