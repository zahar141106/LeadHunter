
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
    "wa.me": "WhatsApp",
    "whatsapp.com": "WhatsApp",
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
    return (
        urlparse(url)
        .netloc.lower()
        .split(":")[0]
        .removeprefix("www.")
    )


def is_ignored_domain(domain):
    return any(
        domain == ignored or domain.endswith("." + ignored)
        for ignored in IGNORED_DOMAINS
    )


def get_social_type(domain):
    for social_domain, social_name in SOCIAL_DOMAINS.items():
        if (
            domain == social_domain
            or domain.endswith("." + social_domain)
        ):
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
            "WhatsApp": [],
        },
    }

    try:
        body_text = await page.locator("body").inner_text(
            timeout=10000
        )
    except Exception:
        body_text = ""

    # Поиск российского номера телефона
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

    # Извлечение внешних ссылок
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

        if href.startswith(
            ("tel:", "mailto:", "javascript:")
        ):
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

        if social_type:

            # Убираем известные служебные аккаунты Яндекса
            if any(
                word in full_url.lower()
                for word in [
                    "yandex.maps",
                    "mapsyandex",
                    "yandexmaps",
                ]
            ):
                continue

            data["socials"][social_type].append(full_url)

        else:
            data["websites"].append(full_url)

    return data


async def get_organization_url(card):

    links = card.locator('a[href*="/maps/org/"]')

    for index in range(await links.count()):

        href = await links.nth(index).get_attribute("href")

        if not href:
            continue

        if any(
            part in href
            for part in [
                "/reviews/",
                "/gallery/",
                "/menu/",
            ]
        ):
            continue

        return urljoin("https://yandex.ru", href)

    return None


class BrowserManager:

    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.is_running = False
        self.last_results = []

    async def start_search(
        self,
        city: str,
        category: str,
        radius: int
    ):

        if self.is_running:
            return False, "Браузер уже запущен."

        detail_page = None
        self.last_results = []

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

            print("\n================================")
            print("LEADHUNTER: ПОИСК")
            print("================================")
            print(f"Запрос: {search_query}")
            print(f"Выбранный радиус: {radius} км")
            print(
                "Примечание: радиус пока не ограничивает "
                "выдачу Яндекс Карт."
            )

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

            # Сначала сохраняем ссылки и названия карточек,
            # чтобы переходы по страницам не мешали поисковой выдаче.
            organizations = []
            seen_cards = set()

            for index in range(count):

                card = cards.nth(index)

                try:
                    card_text = await card.inner_text()
                except Exception:
                    continue

                lines = [
                    line.strip()
                    for line in card_text.splitlines()
                    if line.strip()
                ]

                name = lines[0] if lines else "Неизвестно"

                organization_url = await get_organization_url(card)

                if not organization_url:
                    continue

                if organization_url in seen_cards:
                    continue

                seen_cards.add(organization_url)

                organizations.append({
                    "name": name,
                    "url": organization_url,
                })

            print(
                f"Карточек с найденной ссылкой: "
                f"{len(organizations)}"
            )

            if not organizations:
                return True, "Не удалось получить ссылки на организации."

            detail_page = await self.browser.new_page(
                viewport={
                    "width": 1366,
                    "height": 900
                }
            )

            # Последовательно проверяем карточки
            for index, organization in enumerate(organizations):

                if not self.is_running:
                    break

                name = organization["name"]
                organization_url = organization["url"]

                print("\n--------------------------------")
                print(
                    f"Проверка {index + 1} "
                    f"из {len(organizations)}"
                )
                print(f"Организация: {name}")
                print(f"Карточка: {organization_url}")

                try:
                    await detail_page.goto(
                        organization_url,
                        wait_until="domcontentloaded",
                        timeout=60000
                    )

                    await detail_page.wait_for_timeout(3000)

                    body_text = await detail_page.locator(
                        "body"
                    ).inner_text(timeout=10000)

                    # При признаках ограничения прекращаем проверку
                    lower_text = body_text.lower()

                    if any(
                        phrase in lower_text
                        for phrase in [
                            "подтвердите, что вы не робот",
                            "captcha",
                            "доступ ограничен",
                        ]
                    ):
                        print(
                            "Обнаружено возможное ограничение "
                            "доступа. Останавливаем проверку."
                        )
                        break

                    business = await extract_business_data(
                        detail_page,
                        name,
                        organization_url
                    )

                    # Сайт не указан в карточке,
                    # если не обнаружено внешних ссылок-кандидатов.
                    business["website_not_listed"] = (
                        len(business["websites"]) == 0
                    )

                    self.last_results.append(business)

                    print(f"Телефон: {business['phone'] or 'Не найден'}")
                    print(
                        "Внешних ссылок-кандидатов на сайт: "
                        f"{len(business['websites'])}"
                    )

                    if business["website_not_listed"]:
                        print("РЕЗУЛЬТАТ: сайт не указан")
                    else:
                        print("РЕЗУЛЬТАТ: найдена ссылка на внешний сайт")

                except Exception as error:
                    print(f"Ошибка проверки карточки: {error}")

                # Небольшая пауза между переходами
                await detail_page.wait_for_timeout(2000)

            # Формируем список потенциальных лидов
            leads = [
                business
                for business in self.last_results
                if business["website_not_listed"]
            ]

            print("\n================================")
            print("ИТОГИ ПОИСКА LEADHUNTER")
            print("================================")

            print(
                f"Проверено организаций: "
                f"{len(self.last_results)}"
            )
            print(f"Сайт не указан: {len(leads)}")

            for index, lead in enumerate(leads, start=1):

                print(f"\n{index}. {lead['name']}")
                print(
                    f"Телефон: "
                    f"{lead['phone'] or 'Не найден'}"
                )
                print(f"Карточка: {lead['card_url']}")

                for social, links in lead["socials"].items():
                    for link in links:
                        print(f"{social}: {link}")

            print("\n================================")
            print("ПОИСК ЗАВЕРШЁН")
            print("================================")

            summary = (
                f"Поиск завершён!\n\n"
                f"Найдено карточек: {count}\n"
                f"Проверено организаций: {len(self.last_results)}\n"
                f"Сайт не указан: {len(leads)}"
            )

            if leads:
                summary += "\n\nПотенциальные лиды:\n"

                for index, lead in enumerate(leads, start=1):
                    summary += (
                        f"\n{index}. {lead['name']}\n"
                        f"Телефон: "
                        f"{lead['phone'] or 'не найден'}\n"
                        f"Карточка: {lead['card_url']}\n"
                    )

            summary += (
                "\nПодробные результаты смотри в терминале."
            )

            return True, summary

        except Exception as error:
            return False, f"Ошибка поиска: {error}"

        finally:
            if detail_page:
                try:
                    await detail_page.close()
                except Exception:
                    pass

    async def stop_search(self):

        self.is_running = False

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

        return "Браузер закрыт."
