
# LeadHunter

**LeadHunter** is a Telegram bot designed to find potential clients for web development services by analyzing business listings on Yandex Maps.

The application automates business discovery, extracts contact information, and identifies companies whose Yandex Maps listings do not contain an external website link.

## Features

- Search businesses by city and category
- Collect up to 20 business listings per search
- Extract business names and phone numbers
- Detect external website links
- Collect social media links
- Send potential leads to Telegram in real time
- Receive a search summary after completion
- Control search sessions through an interactive Telegram keyboard

## Supported Categories

- Cafes
- Restaurants
- Coffee shops
- Dental clinics
- Auto repair shops
- Beauty salons
- Barbershops
- Flower shops
- Retail stores

## Tech Stack

- Python
- aiogram 3
- Playwright
- Chromium
- python-dotenv
- Yandex Maps

## Project Structure

```text
LeadHunter/
├── bot/
│   ├── handlers.py
│   └── keyboards.py
├── parser/
│   └── browser.py
├── config.py
├── run.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/zahar141106/LeadHunter.git
cd LeadHunter
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

**Windows:**
```powershell
.\venv\Scripts\Activate.ps1
```

**Linux:**
```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Chromium

```bash
playwright install chromium
```

### 5. Configure environment variables

Create a `.env` file in the project root:

```env
BOT_TOKEN=your_telegram_bot_token
```

### 6. Start the bot

```bash
python run.py
```

## How It Works

1. The user starts the Telegram bot.
2. Selects a city, business category, and search radius.
3. LeadHunter opens Yandex Maps using Playwright.
4. The parser collects business listings.
5. Each listing is checked for external website links.
6. Businesses without a listed website are identified as potential leads.
7. Lead information is sent to Telegram immediately after each check.
8. A summary is sent when the search is complete.

## Current Limitations

- The selected search radius is not yet applied as an actual geographic filter.
- A missing website link on Yandex Maps does not guarantee that a business has no website.
- Search results depend on Yandex Maps availability and page structure.
- CAPTCHA and access restrictions may interrupt searches.
- Search results are not stored in a database.
- Only one search session can run at a time per bot process.

## Future Improvements

- Geographic radius filtering
- Database integration
- Search history and duplicate detection
- Improved website verification
- 24/7 cloud deployment
- Advanced lead filtering

## License

This project is intended for educational and portfolio purposes.
