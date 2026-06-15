from physician_network_discovery.search.mock_provider import MockSearchProvider
from physician_network_discovery.search.serpapi_provider import SERPAPI_ENDPOINT, SerpAPIProvider
from physician_network_discovery.search.youtube_provider import YouTubeProvider


class FakeResponse:
    def __init__(self, data, status_code: int = 200) -> None:
        self._data = data
        self.status_code = status_code

    def json(self):
        return self._data

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"status {self.status_code}")


class FakeSerpAPIClient:
    def __init__(self, responses) -> None:
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append({"url": url, "params": params, "timeout": timeout})
        return self.responses.pop(0)


def test_mock_search_provider_is_deterministic() -> None:
    provider = MockSearchProvider()

    first = provider.search("california med spa", "california_med_spa", 2)
    second = provider.search("california med spa", "california_med_spa", 2)

    assert first == second
    assert len(first) == 2
    assert first[0].source == "mock"


def test_youtube_provider_missing_key_returns_empty() -> None:
    provider = YouTubeProvider(api_key="")

    assert provider.search("texas longevity clinic", "texas_longevity_clinic") == []
    assert "YOUTUBE_API_KEY" in (provider.warning or "")


def test_serpapi_provider_missing_key_returns_empty() -> None:
    provider = SerpAPIProvider(api_key="", rate_limit_seconds=0)

    assert provider.search("california med spa", "california_med_spa") == []
    assert "SERPAPI_API_KEY" in (provider.warning or "")


def test_serpapi_provider_paginates_and_dedupes_domains() -> None:
    client = FakeSerpAPIClient(
        [
            FakeResponse(
                {
                    "organic_results": [
                        {
                            "title": "Alpha Med Spa",
                            "link": "https://alpha.example",
                            "snippet": "Semaglutide and hormone optimization clinic.",
                        },
                        {
                            "title": "Duplicate Domain",
                            "link": "https://alpha.example/media-kit",
                            "snippet": "Media kit.",
                        },
                    ]
                }
            ),
            FakeResponse(
                {
                    "organic_results": [
                        {
                            "title": "Second Domain",
                            "link": "https://beta.example/sponsor",
                            "snippet": "TRT and longevity clinic.",
                        },
                        {
                            "title": "Third Domain",
                            "link": "https://gamma.example/contact",
                            "snippet": "Contact our wellness clinic.",
                        },
                    ]
                }
            ),
        ]
    )
    provider = SerpAPIProvider(api_key="key", client=client, page_size=2, rate_limit_seconds=0)

    results = provider.search("california med spa", "california_med_spa", limit=3)

    assert [result.domain for result in results] == ["alpha.example", "beta.example", "gamma.example"]
    assert results[0].title == "Alpha Med Spa"
    assert results[0].url == "https://alpha.example"
    assert results[0].snippet == "Semaglutide and hormone optimization clinic."
    assert results[0].source == "serpapi"
    assert client.calls[0]["url"] == SERPAPI_ENDPOINT
    assert client.calls[0]["params"]["engine"] == "google"
    assert client.calls[0]["params"]["q"] == "california med spa"
    assert client.calls[0]["params"]["start"] == 0
    assert client.calls[1]["params"]["start"] == 2


def test_serpapi_provider_retries_transient_failures() -> None:
    client = FakeSerpAPIClient(
        [
            FakeResponse({}, status_code=429),
            FakeResponse(
                {
                    "organic_results": [
                        {
                            "title": "Recovered",
                            "link": "https://recovered.example",
                            "snippet": "TRT clinic.",
                        }
                    ]
                }
            ),
        ]
    )
    provider = SerpAPIProvider(api_key="key", client=client, rate_limit_seconds=0, max_retries=1)

    results = provider.search("texas TRT clinic", "texas_trt_clinic", limit=1)

    assert len(client.calls) == 2
    assert results[0].domain == "recovered.example"
