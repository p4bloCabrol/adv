import httpx
import pytest

from ingestion.fetch import (
    USER_AGENT,
    CrawlNotAllowed,
    PoliteClient,
    ai_input_allowed,
    parse_content_signals,
)


def test_parse_content_signals_reads_pairs_and_ignores_comments() -> None:
    robots = "# Content-Signal: ai-input=no\nUser-agent: *\nContent-Signal: search=yes, ai-input=no\n"
    assert parse_content_signals(robots) == {"search": "yes", "ai-input": "no"}


def test_no_signals_means_allowed() -> None:
    assert ai_input_allowed({}) is True
    assert ai_input_allowed({"ai-train": "no"}) is True  # we never train
    assert ai_input_allowed({"ai-input": "no"}) is False


def client_for(routes: dict[str, tuple[int, str]]) -> tuple[PoliteClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        status, body = routes.get(str(request.url), (404, ""))
        return httpx.Response(status, text=body)

    http = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT})
    return PoliteClient("https://example.org/agenda", client=http, pause_seconds=0), seen


def test_fetch_sends_user_agent_after_checking_robots() -> None:
    client, seen = client_for({
        "https://example.org/robots.txt": (200, "User-agent: *\nDisallow: /admin/\n"),
        "https://example.org/agenda": (200, "<html>ok</html>"),
    })
    client.check_permissions()
    assert client.fetch("https://example.org/agenda") == "<html>ok</html>"
    assert [str(r.url) for r in seen] == ["https://example.org/robots.txt", "https://example.org/agenda"]
    assert all(r.headers["User-Agent"] == USER_AGENT for r in seen)


def test_robots_disallow_stops_the_fetch() -> None:
    client, _ = client_for({"https://example.org/robots.txt": (200, "User-agent: *\nDisallow: /agenda\n")})
    client.check_permissions()
    with pytest.raises(CrawlNotAllowed):
        client.fetch("https://example.org/agenda")


def test_ai_input_no_stops_the_whole_pass() -> None:
    client, _ = client_for({"https://example.org/robots.txt": (200, "Content-Signal: ai-input=no\n")})
    with pytest.raises(CrawlNotAllowed):
        client.check_permissions()


def test_missing_robots_allows_crawling() -> None:
    client, _ = client_for({"https://example.org/agenda": (200, "ok")})
    client.check_permissions()
    assert client.fetch("https://example.org/agenda") == "ok"


def test_fetch_requires_permission_check_first() -> None:
    client, _ = client_for({})
    with pytest.raises(RuntimeError):
        client.fetch("https://example.org/agenda")
