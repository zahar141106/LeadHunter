
import re
from urllib.parse import quote_plus, urljoin, urlparse

from playwright.async_api import async_playwright


TARGET_COUNT = 20
MAX_SCROLLS = 15
SCROLL_PAUSE_MS = 1800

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
            "WhatsApp": [],
        },
    }

    try:
        body_text = await page.locator("body").inner_text(timeout=10000)
    except Exception:
        body_text = ""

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

    links = page.locator("a[href]")
    seen_urls = set()

    for index in range(await links.count()):

        link = links.nth(index)

        try:
            href = await link.get_attribute("href")
        except Exception:
            continue

        if not href or href.startswith(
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


async def find_scroll_container(page):

    cards = page.locator(".search-snippet-view")

    if await cards.count() == 0:
        return None

    # Ищем ближайшего предка карточки,
    # который действительно имеет прокручиваемую область.
    result = await cards.first.evaluate("""
        (element) => {
            let node = element.parentElement;

            while (node && node !== document.body) {
                const style = getComputedStyle(node);

                if (
                    node.scrollHeight > node.clientHeight + 50 &&
                    (
                        style.overflowY === "auto" ||
                        style.overflowY === "scroll"
                    )
                ) {
                    return {
                        tag: node.tagName,
                        className: String(node.className),
                        selector: node.id
                            ? "#" + CSS.escape(node.id)
                            : null
                    };
                }

                node = node.parentElement;
            }

            return null;
        }
    """)

    if not result:
        print(
            "Не удалось автоматически определить "
            "панель прокрутки."
        )
        return None

    print("\nНайдена панель прокрутки:")
    print(result)

    # Используем сам элемент через JS-поиск по его
    # классу или ID, а не случайный контейнер страницы.
    selector = result.get("selector")

    if selector:
        return page.locator(selector).first

    class_name = result.get("className", "")

    if class_name:
        classes = [
            item for item in class_name.split()
            if item
        ]

        if classes:
            selector = "." + ".".join(classes)
            locator = page.locator(selector).first

            if await locator.count() > 0:
                return locator

    return None


class BrowserManager:

    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.is_running = False
        self.last_results = []

    async def collect_organizations(self):

        organizations = []
        seen_cards = set()
        unchanged_rounds = 0

        print("\nСобираем организации...")

        for scroll_number in range(MAX_SCROLLS):

            if not self.is_running:
                break

            cards = self.page.locator(".search-snippet-view")
            count = await cards.count()

            print(
                f"\nЦикл {scroll_number + 1}/{MAX_SCROLLS}. "
                f"Карточек сейчас: {count}"
            )

            previous_count = len(organizations)

            for index in range(count):

                if not self.is_running:
                    break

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
                    f"Добавлена организация "
                    f"{len(organizations)}: {name}"
                )

                if len(organizations) >= TARGET_COUNT:
                    break

            if len(organizations) >= TARGET_COUNT:
                break

            added = len(organizations) - previous_count

            if added == 0:
                unchanged_rounds += 1
            else:
                unchanged_rounds = 0

            if unchanged_rounds >= 3:
                print(
                    "Новых организаций нет три цикла подряд. "
                    "Завершаем сбор."
                )
                break

            # Прокручиваем найденную панель.
            scroll_container = await find_scroll_container(
                self.page
            )

            if scroll_container:
                await scroll_container.evaluate("""
                    element => {
                        element.scrollTop +=
                            Math.max(500, element.clientHeight * 0.8);
                    }
                """)
            else:
                print(
                    "Прокручиваем страницу как запасной вариант."
                )
                await self.page.mouse.wheel(0, 1000)

            await self.page.wait_for_timeout(SCROLL_PAUSE_MS)

        print(
            f"\nВсего уникальных организаций: "
            f"{len(organizations)}"
        )

        return organizations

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
            print(f"Цель: {TARGET_COUNT} организаций")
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

            organizations = await self.collect_organizations()

            if not self.is_running:
                return True, "Поиск остановлен."

            if not organizations:
                return True, "Организации не найдены."

            detail_page = await self.browser.new_page(
                viewport={
                    "width": 1366,
                    "height": 900
                }
            )

            for index, organization in enumerate(
                organizations,
                start=1
            ):

                if not self.is_running:
                    break

                name = organization["name"]
                organization_url = organization["url"]

                print("\n--------------------------------")
                print(
                    f"Проверка {index} из "
                    f"{len(organizations)}"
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
                            "Обнаружено возможное ограничение. "
                            "Останавливаем проверку."
                        )
                        break

                    business = await extract_business_data(
                        detail_page,
                        name,
                        organization_url
                    )

                    business["website_not_listed"] = (
                        len(business["websites"]) == 0
                    )

                    self.last_results.append(business)

                    print(
                        f"Телефон: "
                        f"{business['phone'] or 'Не найден'}"
                    )

                    print(
                        f"Ссылок-кандидатов на сайт: "
                        f"{len(business['websites'])}"
                    )

                    if business["website_not_listed"]:
                        print("РЕЗУЛЬТАТ: сайт не указан")
                    else:
                        print("РЕЗУЛЬТАТ: найдена внешняя ссылка")

                except Exception as error:
                    print(
                        f"Ошибка проверки карточки: {error}"
                    )

                await detail_page.wait_for_timeout(2000)

            leads = [
                business
                for business in self.last_results
                if business["website_not_listed"]
            ]

            print("\n================================")
            print("ИТОГИ ПОИСКА LEADHUNTER")
            print("================================")
            print(
                f"Собрано организаций: {len(organizations)}"
            )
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
                f"Собрано организаций: {len(organizations)}\n"
                f"Проверено организаций: "
                f"{len(self.last_results)}\n"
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
                "\nПодробности смотри в терминале."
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
