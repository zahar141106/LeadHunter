from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🔎 Начать поиск")],
        [KeyboardButton(text="⚙️ Настройки")],
        [KeyboardButton(text="⛔ Остановить поиск")]
    ],
    resize_keyboard=True
)

categories_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="☕ Кафе"), KeyboardButton(text="🍽 Рестораны")],
        [KeyboardButton(text="🥐 Кофейни"), KeyboardButton(text="🦷 Стоматологии")],
        [KeyboardButton(text="🚗 Автосервисы"), KeyboardButton(text="💇 Салоны красоты")],
        [KeyboardButton(text="💈 Барбершопы"), KeyboardButton(text="💐 Цветочные магазины")],
        [KeyboardButton(text="🏪 Магазины")],
        [KeyboardButton(text="↩️ В меню")]
    ],
    resize_keyboard=True
)

radius_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="5 км", callback_data="radius:5"),
            InlineKeyboardButton(text="10 км", callback_data="radius:10")
        ],
        [
            InlineKeyboardButton(text="15 км", callback_data="radius:15"),
            InlineKeyboardButton(text="20 км", callback_data="radius:20")
        ],
        [
            InlineKeyboardButton(text="30 км", callback_data="radius:30"),
            InlineKeyboardButton(text="50 км", callback_data="radius:50")
        ]
    ]
)