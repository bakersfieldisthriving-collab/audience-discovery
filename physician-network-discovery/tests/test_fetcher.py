from physician_network_discovery.crawl.fetcher import PageFetcher


class FakeResponse:
    def __init__(self, html: str) -> None:
        self.text = html
        self.headers = {"Content-Type": "text/html"}

    def raise_for_status(self) -> None:
        return None


class FakeClient:
    def __init__(self) -> None:
        self.pages = {
            "https://clinic.example/": "<a href='/contact'>Contact</a><p>Clinic home</p>",
            "https://clinic.example/contact": "<p>Email info@clinic.example</p>",
        }

    def get(self, url, timeout, headers):
        return FakeResponse(self.pages[url])


def test_fetch_site_follows_public_contact_page() -> None:
    fetcher = PageFetcher(client=FakeClient(), rate_limit_seconds=0, respect_robots=False)

    result = fetcher.fetch_site("https://clinic.example/", max_pages=3)

    assert result.ok
    assert "info@clinic.example" in result.page.text
    assert result.page.source_urls == ["https://clinic.example/", "https://clinic.example/contact"]
