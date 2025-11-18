import random
import time
from typing import Optional, Dict, List
import logging
import requests
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type,
    retry_if_result
)

logger = logging.getLogger(__name__)

DESKTOP_USER_AGENTS: List[str] = [
    # Windows - Chrome
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",

    # Windows - Edge
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",

    # Windows - Firefox
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) "
    "Gecko/20100101 Firefox/124.0",

    # macOS - Chrome
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",

    # macOS - Safari
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5_0) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Safari/605.1.15",

    # macOS - Firefox
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:124.0) "
    "Gecko/20100101 Firefox/124.0",
]

MOBILE_USER_AGENTS: List[str] = [
    # Android - Chrome
    "Mozilla/5.0 (Linux; Android 14; SM-G991B) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",

    # Android - Firefox
    "Mozilla/5.0 (Android 14; Mobile; rv:124.0) "
    "Gecko/124.0 Firefox/124.0",

    # iOS - Safari (iPhone / iPad)
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1",

    # iOS - Chrome
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/124.0.0.0 "
    "Mobile/15E148 Safari/604.1",

    # iOS - Firefox
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) FxiOS/124.0 "
    "Mobile/15E148 Safari/605.1.15",
]

ALL_USER_AGENTS: List[str] = DESKTOP_USER_AGENTS + MOBILE_USER_AGENTS

ACCEPT_LANGUAGE_CANDIDATES = [
    "en-US,en;q=0.9",
    "en-GB,en;q=0.9",
    "en-IN,en;q=0.9",
]

TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}
_SESSION = requests.Session()

class ScraperError(Exception):
    """Custom exception for scraper-related errors."""

def _choose_user_agent(force_mobile: Optional[bool] = None) -> str:
    """
    Pick a random user-agent
    :param force_mobile: True ==> only mobile, False ==> only desktop
    """
    if force_mobile:
        pool = MOBILE_USER_AGENTS
    elif force_mobile is False:
        pool = DESKTOP_USER_AGENTS
    else:
        pool = ALL_USER_AGENTS
    ua = random.choice(pool)
    return ua

def _build_headers(force_mobile: Optional[bool] = None):
    ua = _choose_user_agent(force_mobile)
    accept_language = random.choice(ACCEPT_LANGUAGE_CANDIDATES)
    is_mobile = any(x in ua for x in ["Android", "iPhone", "iPad"])
    headers: Dict[str, str] = {
        "User-Agent": ua,
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;"
            "q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
        ),
        "Accept-Language": accept_language,
        "connection": "keep-alive",
        "Upgrade-Insecure-Requests": str(1),
    }
    headers["Sec-Fetch-Site"] = "none"
    headers["Sec-Fetch-Mode"] = "navigate"
    headers["Sec-Fetch-Dest"] = "document"

    if "Windows NT 10.0" in ua:
        platform = "windows"
    elif "Macintosh" in ua:
        platform = "macOS"
    elif "Android" in ua:
        platform = "Android"
    elif "iPhone" in ua or "iPad" in ua:
        platform = "iOS"
    else:
        platform = "Unknown"

    headers["sec-ch-ua-platform"] = f"\"{platform}\""
    headers["sec-ch-ua-mobile"] = "?1" if is_mobile else "?0"

    return headers

def _is_retryable_response(response: Optional[requests.Response]) -> bool:
    """
    Decide Whether a response should trigger a retryable response.
    """
    if response is None:
        return True
    if response.status_code in TRANSIENT_STATUS_CODES:
        return True
    return False

@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential_jitter(initial=1, max=10),
    retry=(
        retry_if_exception_type(requests.exceptions.RequestException) | retry_if_result(_is_retryable_response)
    ),
)
def safe_get(
        url: str,
        *,
        timeout: int = 20,
        proxies: Optional[Dict[str, str]] = None,
        min_delay: float = 1.0,
        max_delay: float = 3.0,
        force_mobile: Optional[bool] = None,
        session: Optional[requests.Session] = None,
        allow_redirects: bool = True,
)-> requests.Response:
    """
    Politely perform a GET with:
    - Random delay
    - Rotating headers / user-agents
    - Retries with exponential backoff on transient errors

    :param url: Target URL
    :param timeout: Request timeout
    :param proxies: Optional proxy dict for requests
    :param min_delay: Minimum random delay before request
    :param max_delay: Maximum random delay before request
    :param force_mobile: True => mobile UA, False => desktop UA, None => either
    :param session: Optional requests.Session (uses shared one by default)
    :param allow_redirects: Whether to follow redirects
     """
    delay = random.uniform(min_delay, max_delay)
    time.sleep(delay)
    headers = _build_headers(force_mobile)
    sess = session or _SESSION

    try:
        resp = sess.get(url, headers=headers, proxies=proxies, timeout=timeout, allow_redirects=allow_redirects,)
    except requests.exceptions.RequestException as e:
        logging.error("Request error for %s: %s", url,e)
        raise
    if resp.status_code in TRANSIENT_STATUS_CODES:
        logger.warning(
            "Transient HTTP status %s for %s, will be retried",
            resp.status_code,
            url
        )
        raise ScraperError(f"HTTP {resp.status_code} for {url}")

    logger.debug("Fetched %s with status %s", url, resp.status_code)
    return resp

def safe_get_json(
        url: str,
        *,
        timeout: int = 20,
        proxies: Optional[Dict[str, str]] = None,
        min_delay: float = 1.0,
        max_delay: float = 3.0,
        force_mobile: Optional[bool] = None,
        session: Optional[requests.Session] = None,
)-> Dict:
    """
        Convenience wrapper for JSON APIs.
        """
    resp = safe_get(
        url,
        timeout=timeout,
        proxies=proxies,
        min_delay=min_delay,
        max_delay=max_delay,
        force_mobile=force_mobile,
        session=session,
        allow_redirects=True,
    )
    resp.raise_for_status()
    return resp.json()


