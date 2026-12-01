import re

from urllib.parse import quote_plus, urljoin, urlparse

from playwright.async_api import async_playwright

SOCIAL_DOMAINS = {
    "t.me": "Telegram",
    "telegram.me": "Telegram",
    "vk.com": "VK",
    "vk.ru": "VK",
    "instagram.com": "Instagram",
    "youtube.com": "YouTube",
    "youtu.be": "YouTube",
    "tiktok.com": "TikTok",
    "ok.ru": "Одноклассники",
}

IGNORED_DOMAINS = {
    "yandex.ru",
    "ya.ru",
    "yastatic.net",
    "yandex.net",
    "google.com",
    "google.ru",
}

def get_domain(url):
    return urlparse(url).netloc.lower().split(":")[0].removeprefix("www.")

def is_ignored_domain(domain):
    return any(
        domain == ignored or domain.endswith("." + ignored)
        for ignored in IGNORED_DOMAINS
    )

def get_social_type(domain):
    for social_domain, social_name in SOCIAL_DOMAINS.items():
        if domain == social_domain or domain.endswith("." + social_domain):
            return social_name

    return None

async def extract_business_data(page, name, card_url):

    data = {
        "name": name,
        "card_url": card_url,
        "phone": None,
        "websites": [],
        "socials": {
            "Telegram": [],
            "VK": [],
            "Instagram": [],
            "YouTube": [],
            "TikTok": [],
            "Одноклассники": [],
        },
    }

    # Получаем текст полной карточки
    try:
        body_text = await page.locator("body").inner_text(
            timeout=10000
        )
    except Exception:
        body_text = ""

    # Ищем телефон
    phone_pattern = (
        r"(?:\+7|8)\s*"
        r"[\(\-]?\d{3}[\)\s\-]*"
        r"\d{3}[\s\-]*"
        r"\d{2}[\s\-]*"
        r"\d{2}"
    )

    phone_match = re.search(phone_pattern, body_text)

    if phone_match:
        data["phone"] = phone_match.group(0).strip()

    # Извлекаем ссылки
    links = page.locator("a[href]")
    links_count = await links.count()

    seen_urls = set()

    for index in range(links_count):

        link = links.nth(index)

        try:
            href = await link.get_attribute("href")
        except Exception:
            continue

        if not href:
            continue

        if href.startswith(("tel:", "mailto:", "javascript:")):
            continue

        full_url = urljoin(page.url, href)

        if not full_url.startswith(("http://", "https://")):
            continue

        if full_url in seen_urls:
            continue

        seen_urls.add(full_url)

        domain = get_domain(full_url)

        if not domain or is_ignored_domain(domain):
            continue

        social_type = get_social_type(domain)

        # Исключаем служебные аккаунты Яндекса
        if social_type:
            if any(
                word in full_url.lower()
                for word in [
                    "yandex.maps",
                    "mapsyandex",
                    "yandexmaps"
                ]
            ):
                continue

            data["socials"][social_type].append(full_url)

        else:
            data["websites"].append(full_url)

    return data

class BrowserManager:

    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.is_running = False

    async def start_search(self, city: str, category: str, radius: int):

        if self.is_running:
            return False, "Браузер уже запущен."

        detail_page = None

        try:
            self.playwright = await async_playwright().start()

            self.browser = await self.playwright.chromium.launch(
                headless=False
            )

            self.page = await self.browser.new_page(
                viewport={"width": 1366, "height": 900}
            )

            search_query = f"{category} в {city}"

            url = (
                "https://yandex.ru/maps/"
                f"?text={quote_plus(search_query)}"
            )

            print("\n================================")
            print("LEADHUNTER: ПОИСК")
            print("================================")
            print(f"Запрос: {search_query}")

            await self.page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            self.is_running = True

            print("\nОжидаем результаты...")
            await self.page.wait_for_timeout(7000)

            cards = self.page.locator(".search-snippet-view")
            count = await cards.count()

            print(f"Найдено карточек: {count}")

            if count == 0:
                return True, "Карточки организаций не найдены."

            # Пока тестируем одну организацию
            first_card = cards.nth(0)

            card_text = await first_card.inner_text()

            lines = [
                line.strip()
                for line in card_text.splitlines()
                if line.strip()
            ]

            name = lines[0] if lines else "Неизвестно"

            organization_links = first_card.locator(
                'a[href*="/maps/org/"]'
            )

            organization_url = None

            for index in range(await organization_links.count()):

                href = await organization_links.nth(
                    index
                ).get_attribute("href")

                if not href:
                    continue

                if any(
                    part in href
                    for part in ["/reviews/", "/gallery/", "/menu/"]
                ):
                    continue

                organization_url = urljoin(
                    "https://yandex.ru",
                    href
                )

                break

            if not organization_url:
                return True, "Ссылка на организацию не найдена."

            print(f"\nОткрываем: {name}")
            print(f"Карточка: {organization_url}")

            detail_page = await self.browser.new_page(
                viewport={"width": 1366, "height": 900}
            )

            await detail_page.goto(
                organization_url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            await detail_page.wait_for_timeout(5000)

            # Извлекаем данные
            business = await extract_business_data(
                detail_page,
                name,
                organization_url
            )

            # Выводим результат
            print("\n================================")
            print("ДАННЫЕ LEADHUNTER")
            print("================================")

            print(f"Название: {business['name']}")
            print(f"Телефон: {business['phone'] or 'Не найден'}")

            print("\nСАЙТЫ:")

            if business["websites"]:
                for website in business["websites"]:
                    print(f"  {website}")
            else:
                print("  Не обнаружены")

            print("\nСОЦИАЛЬНЫЕ СЕТИ:")

            for social, links in business["socials"].items():

                if links:
                    for link in links:
                        print(f"  {social}: {link}")

            print("\nССЫЛКА НА КАРТОЧКУ:")
            print(business["card_url"])

            print("\n================================")
            print("ИЗВЛЕЧЕНИЕ ЗАВЕРШЕНО")
            print("================================")

            await detail_page.close()
            detail_page = None

            return True, (
                f"Проверена организация: {name}\n"
                f"Телефон: {business['phone'] or 'не найден'}\n"
                f"Сайтов-кандидатов: {len(business['websites'])}\n"
                "Подробности смотри в терминале."
            )

        except Exception as error:

            return False, f"Ошибка: {error}"

        finally:

            if detail_page:
                try:
                    await detail_page.close()
                except Exception:
                    pass

    async def stop_search(self):

        if self.browser:
            try:
                await self.browser.close()
            except Exception: pass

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