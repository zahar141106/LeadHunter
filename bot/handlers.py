from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from bot.keyboards import (
    main_keyboard,
    categories_keyboard,
    radius_keyboard
)

from parser.browser import BrowserManager

router = Router()

browser_manager = BrowserManager()

class SearchStates(StatesGroup):
    waiting_city = State()
    waiting_category = State()
    waiting_radius = State()

CATEGORY_MAP = {
    "☕ Кафе": "кафе",
    "🍽 Рестораны": "рестораны",
    "🥐 Кофейни": "кофейни",
    "🦷 Стоматологии": "стоматологии",
    "🚗 Автосервисы": "автосервисы",
    "💇 Салоны красоты": "салоны красоты",
    "💈 Барбершопы": "барбершопы",
    "💐 Цветочные магазины": "цветочные магазины",
    "🏪 Магазины": "магазины"
}

@router.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):

    await state.clear()

    await message.answer(
        "Привет! Я LeadHunter.\n\n"
        "Помогаю искать потенциальных клиентов "
        "для разработки сайтов.\n\n"
        "Выбери действие:",
        reply_markup=main_keyboard
    )

@router.message(F.text == "🔎 Начать поиск")
async def start_search_handler(message: Message, state: FSMContext):

    if browser_manager.is_running:
        await message.answer("Поиск уже запущен.")
        return

    await state.clear()
    await state.set_state(SearchStates.waiting_city)

    await message.answer(
        "📍 В каком городе будем искать организации?\n\n"
        "Например: Великий Новгород"
    )

@router.message(F.text == "⚙️ Настройки")
async def settings_handler(message: Message, state: FSMContext):

    await state.clear()

    await message.answer(
        "⚙️ НАСТРОЙКИ LEADHUNTER\n\n"
        "Источник: Яндекс Карты\n"
        "Браузер: Chromium\n"
        "Радиус по умолчанию: 20 км\n"
        "Режим: ручное управление поисковой сессией\n"
        "База данных: отсутствует",
        reply_markup=main_keyboard
    )

@router.message(F.text == "⛔ Остановить поиск")
async def stop_handler(message: Message, state: FSMContext):

    await state.clear()

    if browser_manager.is_running:
        await browser_manager.stop_search()

        await message.answer(
            "⛔ Поисковая сессия остановлена.\n"
            "Chromium закрыт.",
            reply_markup=main_keyboard
        )
    else:
        await message.answer(
            "Сейчас активного поиска нет.",
            reply_markup=main_keyboard
        )

@router.message(F.text == "↩️ В меню")
async def menu_handler(message: Message, state: FSMContext):

    await state.clear()

    await message.answer(
        "Главное меню LeadHunter:",
        reply_markup=main_keyboard
    )

@router.message(SearchStates.waiting_city, F.text)
async def city_handler(message: Message, state: FSMContext):

    city = (message.text or "").strip()

    if len(city) < 2 or len(city) > 100:
        await message.answer("Укажи корректное название города.")
        return

    await state.update_data(city=city)
    await state.set_state(SearchStates.waiting_category)

    await message.answer(
        "Выбери категорию организаций:",
        reply_markup=categories_keyboard
    )

@router.message(SearchStates.waiting_category, F.text)
async def category_handler(message: Message, state: FSMContext):

    category = CATEGORY_MAP.get(message.text)

    if not category:
        await message.answer(
            "Выбери категорию с помощью кнопок."
        )
        return

    await state.update_data(category=category)
    await state.set_state(SearchStates.waiting_radius)

    await message.answer(
        "Выбери радиус поиска:",
        reply_markup=radius_keyboard
    )

@router.callback_query(
    SearchStates.waiting_radius,
    F.data.startswith("radius:")
)
async def radius_handler(callback: CallbackQuery, state: FSMContext):

    radius = int(callback.data.split(":")[1])

    data = await state.get_data()

    city = data["city"]
    category = data["category"]

    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)

    await callback.message.answer(
        "⏳ Запускаю Chromium...\n\n"
        f"Город: {city}\n"
        f"Категория: {category}\n"
        f"Радиус: {radius} км"
    )

    success, result = await browser_manager.start_search(
        city=city,
        category=category,
        radius=radius
    )

    await state.clear()

    await callback.message.answer(
        ("🟢 " if success else "🔴 ") + result,
        reply_markup=main_keyboard
    ) 