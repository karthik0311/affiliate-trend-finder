import re
from typing import List, Dict
from bs4 import BeautifulSoup
from loguru import logger

from frontend.safe_http import safe_get


def _clean(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _parse_products_from_html(html: str, limit: int) -> List[Dict]:
    """Parse product cards from Amazon Best Sellers HTML."""
    soup = BeautifulSoup(html, "html.parser")
    items: List[Dict] = []

    # Main card selector for Best Sellers layout
    cards = soup.select("div.p13n-sc-uncoverable-faceout")
    # Fallback: sometimes wrapped differently
    if not cards:
        cards = soup.select("div.zg-grid-general-faceout div.p13n-sc-uncoverable-faceout")

    logger.info(f"Found {len(cards)} raw bestseller cards on the page")

    for c in cards:
        title = None

        # Prefer image alt text for title (most stable)
        img_el = c.select_one("img[alt]")
        if img_el and img_el.get("alt"):
            title = _clean(img_el.get("alt"))
        else:
            title_el = c.select_one(
                "span._cDEzb_p13n-sc-css-line-clamp-3_g3dy1, span.a-text-normal"
            )
            if title_el:
                title = _clean(title_el.get_text())

        # Link
        link_element = c.select_one("a.a-link-normal")
        href = None
        if link_element and link_element.get("href"):
            href = link_element.get("href")
            if href.startswith("/"):
                href = "https://www.amazon.in" + href

        # Price
        price = None
        price_element = (
                c.select_one(".p13n-sc-price") or
                c.select_one(".a-price .a-offscreen") or
                c.select_one(".a-color-price") or
                c.select_one("span.a-price-whole")
        )
        if price_element:
            price = _clean(price_element.get_text())

        if not price:
            for el in c.select("span, div, a"):
                txt = el.get_text(strip=True)
                if "₹" in txt:
                    # Pick just the first ₹number, using regex
                    m = re.search(r"₹[\d,]+", txt)
                    if m:
                        price = m.group(0)
                        break

        # Rating
        rating_element = c.select_one(".a-icon-alt")
        rating = _clean(rating_element.get_text()) if rating_element else None

        if title and href:
            if price is None:
                # DEBUG: inspect the card HTML for this product
                print("DEBUG CARD HTML START".center(80, "-"))
                print(c.prettify()[:1500])  # first 1500 chars is enough
                print("DEBUG CARD HTML END".center(80, "-"))
            items.append(
                {
                    "title": title,
                    "url": href,
                    "price": price,
                    "rating": rating,
                }
            )

        if len(items) >= limit:
            break

    return items


def get_top_products(url: str, limit: int = 10) -> List[Dict]:
    """
    Scrape top N products from an Amazon Best Sellers page.

    We:
    - Call safe_get(url)
    - Detect captcha / bot-check pages
    - Parse cards with robust selectors
    - If we get 0 items on first attempt, we retry once
    """
    for attempt in range(2):  # try at most 2 times
        logger.info(f"Fetching Amazon bestsellers (attempt {attempt + 1}/2): {url}")
        response = safe_get(url)

        status = getattr(response, "status_code", None)
        if status and status != 200:
            logger.error(f"Amazon returned HTTP {status} for {url}")
            continue

        html = getattr(response, "text", "") or ""
        lower_html = html.lower()

        # Detect captcha / bot check
        if "captcha" in lower_html or "enter the characters you see below" in lower_html:
            logger.error("Captcha / bot check detected in Amazon response.")
            # Try again if this was the first attempt, otherwise give up
            if attempt == 0:
                continue
            else:
                return []

        items = _parse_products_from_html(html, limit=limit)
        logger.info(f"Parsed {len(items)} products from Amazon HTML")

        # If we got something, return it
        if items:
            return items

        # If we got nothing on the first attempt, loop and try once more
        logger.warning("No products parsed from page; will retry once." if attempt == 0 else
                       "No products parsed after retry; giving up.")

    # If both attempts failed
    return []