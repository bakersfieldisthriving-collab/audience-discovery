from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

import requests

from physician_network_discovery.crawl.extract import parse_html
from physician_network_discovery.crawl.robots import can_fetch
from physician_network_discovery.models import PageContent, UNKNOWN


USER_AGENT = "PhysicianNetworkDiscovery/0.2 (+public business research; respects robots.txt)"
CONTACT_PATH_TERMS = ("contact", "about", "team", "staff", "provider", "medical-director", "location")


class HttpClient(Protocol):
    def get(self, url: str, timeout: float, headers: dict[str, str]) -> requests.Response:
        ...


@dataclass
class FetchResult:
    ok: bool
    page: PageContent
    error: str = ""


class PageFetcher:
    def __init__(
        self,
        client: HttpClient | None = None,
        user_agent: str = USER_AGENT,
        timeout: float = 10.0,
        rate_limit_seconds: float = 1.0,
        respect_robots: bool = True,
    ) -> None:
        self.client = client or requests.Session()
        self.user_agent = user_agent
        self.timeout = timeout
        self.rate_limit_seconds = rate_limit_seconds
        self.respect_robots = respect_robots
        self._last_fetch_at = 0.0

    def fetch(self, url: str) -> FetchResult:
        if self.respect_robots and not can_fetch(url, self.user_agent):
            return FetchResult(False, PageContent(url=url), "Blocked by robots.txt")
        elapsed = time.monotonic() - self._last_fetch_at
        if elapsed < self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds - elapsed)
        try:
            response = self.client.get(url, timeout=self.timeout, headers={"User-Agent": self.user_agent})
            self._last_fetch_at = time.monotonic()
            response.raise_for_status()
        except requests.RequestException as exc:
            return FetchResult(False, PageContent(url=url), str(exc))

        content_type = response.headers.get("Content-Type", "")
        if "html" not in content_type.lower() and response.text.strip().startswith("<") is False:
            return FetchResult(False, PageContent(url=url, text=UNKNOWN), "Response did not look like HTML")
        return FetchResult(True, parse_html(url, response.text))

    def fetch_site(self, url: str, max_pages: int = 3) -> FetchResult:
        root = self.fetch(url)
        if not root.ok or max_pages <= 1:
            return root

        root_domain = urlparse(root.page.url).netloc.lower().removeprefix("www.")
        candidates = []
        for link in root.page.links:
            parsed = urlparse(link)
            link_domain = parsed.netloc.lower().removeprefix("www.")
            if parsed.scheme not in {"http", "https"} or link_domain != root_domain:
                continue
            lowered_path = parsed.path.lower()
            if any(term in lowered_path for term in CONTACT_PATH_TERMS):
                candidates.append(link.split("#", 1)[0])

        pages = [root.page]
        for candidate in list(dict.fromkeys(candidates))[: max_pages - 1]:
            fetched = self.fetch(candidate)
            if fetched.ok:
                pages.append(fetched.page)

        merged_text = " ".join(page.text for page in pages if page.text != UNKNOWN)
        merged_links = list(dict.fromkeys(link for page in pages for link in page.links))
        source_urls = list(dict.fromkeys(page.url for page in pages))
        return FetchResult(
            True,
            PageContent(
                url=root.page.url,
                title=root.page.title,
                meta_description=root.page.meta_description,
                text=merged_text or UNKNOWN,
                links=merged_links,
                source_urls=source_urls,
            ),
        )
