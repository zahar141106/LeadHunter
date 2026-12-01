from urllib.parse import quote_plus

from playwright.async_api import async_playwright

class BrowserManager:

    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.is_running = False

    async def start_search(self, city: str, category: str, radius: int):

        if self.is_running:
            return False, "Браузер уже запущен."

        try:
            self.playwright = await async_playwright().start()

            self.browser = await self.playwright.chromium.launch(
                headless=False
            )

            self.page = await self.browser.new_page(
                viewport={
                    "width": 1366,
                    "height": 900
                }
            )

            search_query = f"{category} в {city}"

            url = (
                "https://yandex.ru/maps/"
                f"?text={quote_plus(search_query)}"
            )

            await self.page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            self.is_running = True

            return True, (
                f"Яндекс Карты открыты.\n"
                f"Город: {city}\n"
                f"Категория: {category}\n"
                f"Радиус: {radius} км"
            )

        except Exception as error:

            await self.stop_search()

            return False, f"Ошибка запуска браузера: {error}"

    async def stop_search(self):

        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass

        if self.playwright:
            try:
                await self.playwright.stop()
            except Exception:
                pass

        self.browser = None
        self.playwright = None
        self.page = None
        self.is_running = False

        return "Браузер закрыт."