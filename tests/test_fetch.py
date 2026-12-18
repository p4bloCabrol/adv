import urllib.robotparser

import httpx
import pytest

from ingestion.fetch import (
    MAX_PAGE_BYTES,
    USER_AGENT,
    CrawlNotAllowed,
    PoliteClient,
    RobotsUnreachable,
    UnsafeResponse,
    ai_input_allowed,
    parse_content_signals,
)


def test_parse_content_signals_reads_pairs_and_ignores_comments() -> None:
    robots = (
        "# Content-Signal: ai-input=no\nUser-agent: *\nContent-Signal: search=yes, ai-input=no\n"
    )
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
        return httpx.Response(
            status, text=body, headers={"content-type": "text/html; charset=utf-8"}
        )

    http = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT})
    return PoliteClient("https://example.org/agenda", client=http, pause_seconds=0), seen


def test_fetch_sends_user_agent_after_checking_robots() -> None:
    client, seen = client_for(
        {
            "https://example.org/robots.txt": (200, "User-agent: *\nDisallow: /admin/\n"),
            "https://example.org/agenda": (200, "<html>ok</html>"),
        }
    )
    client.check_permissions()
    assert client.fetch("https://example.org/agenda") == "<html>ok</html>"
    assert [str(r.url) for r in seen] == [
        "https://example.org/robots.txt",
        "https://example.org/agenda",
    ]
    assert all(r.headers["User-Agent"] == USER_AGENT for r in seen)


def test_robots_disallow_stops_the_fetch() -> None:
    client, _ = client_for(
        {"https://example.org/robots.txt": (200, "User-agent: *\nDisallow: /agenda\n")}
    )
    client.check_permissions()
    with pytest.raises(CrawlNotAllowed):
        client.fetch("https://example.org/agenda")


def test_ai_input_no_stops_the_whole_pass() -> None:
    client, _ = client_for(
        {"https://example.org/robots.txt": (200, "Content-Signal: ai-input=no\n")}
    )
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


@pytest.mark.parametrize("status", [401, 403, 500, 503])
def test_robots_forbidden_or_server_error_stops_the_pass(status: int) -> None:
    # RFC 9309: a 5xx means "assume everything is disallowed". Found in code review.
    client, _ = client_for({"https://example.org/robots.txt": (status, "")})
    with pytest.raises(CrawlNotAllowed):
        client.check_permissions()


def test_robots_network_error_stops_the_pass() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = PoliteClient("https://example.org/agenda", client=http, pause_seconds=0)
    with pytest.raises(CrawlNotAllowed):
        client.check_permissions()


def test_robots_too_many_requests_stops_the_pass() -> None:
    # Found in code review: a 429 was read as "no robots.txt" and the crawl went ahead.
    client, _ = client_for({"https://example.org/robots.txt": (429, "")})
    with pytest.raises(CrawlNotAllowed):
        client.check_permissions()


def test_robots_network_error_is_reported_as_unreachable_not_as_forbidden() -> None:
    # Found in code review: a timeout was reported as "not allowed".
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = PoliteClient("https://example.org/agenda", client=http, pause_seconds=0)
    with pytest.raises(RobotsUnreachable):
        client.check_permissions()


# --- D-21: attacks a crawled site could try ------------------------------------------


def html_client(handler) -> PoliteClient:
    client = PoliteClient(
        "https://example.org/agenda",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        pause_seconds=0,
    )
    client._robots = urllib.robotparser.RobotFileParser()
    client._robots.parse([])  # an empty robots.txt: everything allowed
    return client


HTML = {"content-type": "text/html; charset=utf-8"}


def test_a_redirect_to_another_site_is_refused_before_following_it() -> None:
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://evil.example/agenda"})

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")
    assert requested == ["https://example.org/agenda"]  # evil.example is never contacted


def test_a_redirect_to_another_port_is_refused_before_following_it() -> None:
    # Found in the stage 6 audit: the per-hop check was a copy of safety.py without the port.
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://example.org:8443/agenda"})

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")
    assert requested == ["https://example.org/agenda"]


def test_a_same_site_redirect_is_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/agenda":
            return httpx.Response(301, headers={"location": "/agenda/"})
        return httpx.Response(200, text="<p>ok</p>", headers=HTML)

    assert html_client(handler).fetch("https://example.org/agenda") == "<p>ok</p>"


def test_a_redirect_loop_is_cut() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "/agenda"})

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")


def test_a_page_on_another_host_is_never_requested() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("must not be requested")

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://evil.example/agenda")


def test_a_huge_declared_response_is_refused() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={**HTML, "content-length": str(MAX_PAGE_BYTES + 1)}, content=b"x"
        )

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")


def test_a_huge_response_without_content_length_is_cut_while_streaming() -> None:
    def endless():
        while True:
            yield b"<p>" + b"x" * 65536

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers=HTML, content=endless())

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")


@pytest.mark.parametrize("content_type", ["application/pdf", "application/octet-stream", ""])
def test_a_response_that_is_not_html_is_refused(content_type: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": content_type}, content=b"%PDF")

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")


def test_a_redirect_from_https_to_http_is_refused() -> None:
    # Found in code review: a same-host redirect to http:// dropped TLS.
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(301, headers={"location": "http://example.org/agenda"})

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")
    assert requested == ["https://example.org/agenda"]


def test_a_redirect_into_a_disallowed_path_is_refused() -> None:
    # Found in code review: robots.txt was checked only for the first URL, not redirect targets.
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/agenda":
            return httpx.Response(302, headers={"location": "/privado/x"})
        raise AssertionError("the disallowed page must not be requested")

    client = html_client(handler)
    client._robots.parse(["User-agent: *", "Disallow: /privado/"])
    with pytest.raises(CrawlNotAllowed):
        client.fetch("https://example.org/agenda")


def test_an_oversized_robots_txt_is_read_up_to_the_cap() -> None:
    # Found in code review: RFC 9309 asks to parse the first 500 KiB, not to give up.
    big = "User-agent: *\nDisallow: /privado/\n" + "# padding\n" * 100_000
    client, _ = client_for({"https://example.org/robots.txt": (200, big)})
    client.check_permissions()
    with pytest.raises(CrawlNotAllowed):
        client.fetch("https://example.org/privado/x")


def test_a_slow_drip_response_is_cut_by_a_total_deadline(monkeypatch) -> None:
    # Found in code review: httpx's timeout is per read, so 1 byte every 25 s never ended.
    from ingestion import fetch as fetch_module

    monkeypatch.setattr(fetch_module, "MAX_RESPONSE_SECONDS", 0.0)

    def drip():
        while True:
            yield b"<p>"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers=HTML, content=drip())

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")


def test_a_page_without_content_type_is_accepted_if_it_is_html() -> None:
    # Found in code review: an empty Content-Type rejected real HTML pages.
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<!DOCTYPE html><p>ok</p>")

    assert "ok" in html_client(handler).fetch("https://example.org/agenda")


@pytest.mark.parametrize("status", [300, 301, 304])
def test_a_3xx_that_is_not_a_redirect_is_a_failure(status: int) -> None:
    # Found in code review: a 301 without Location came back as an empty page.
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers=HTML)

    with pytest.raises(httpx.HTTPStatusError):
        html_client(handler).fetch("https://example.org/agenda")


def test_a_redirect_with_parser_tricks_is_refused() -> None:
    # Found in code review: redirect targets skipped the "\\@" check that links get.
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://example.org\\@evil.example/"})

    with pytest.raises(UnsafeResponse):
        html_client(handler).fetch("https://example.org/agenda")
    assert len(requested) == 1


# --- Mutation testing (D-20): each test below kills mutants that survived the first run. ---


def test_content_signal_trailing_comments_and_other_lines_are_ignored() -> None:
    robots = (
        "User-agent: *\n"
        "Disallow: /buscar?ai-input=no\n"
        "Content-Signal: search=yes # a comment # with ai-input=no inside\n"
    )
    assert parse_content_signals(robots) == {"search": "yes"}


def test_a_404_robots_body_is_not_read_as_rules() -> None:
    client, _ = client_for(
        {
            "https://example.org/robots.txt": (404, "User-agent: *\nDisallow: /\n"),
            "https://example.org/agenda": (200, "<html>ok</html>"),
        }
    )
    client.check_permissions()
    assert client.fetch("https://example.org/agenda") == "<html>ok</html>"


def test_robots_rules_for_our_own_user_agent_are_obeyed() -> None:
    rules = "User-agent: adonde-vamos-bot\nDisallow: /agenda\n\nUser-agent: *\nAllow: /\n"
    client, _ = client_for({"https://example.org/robots.txt": (200, rules)})
    client.check_permissions()
    with pytest.raises(CrawlNotAllowed):
        client.fetch("https://example.org/agenda")


def test_a_redirect_into_a_path_disallowed_for_our_user_agent_is_refused() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/agenda":
            return httpx.Response(302, headers={"location": "/privado/x"})
        raise AssertionError("the disallowed page must not be requested")

    client = html_client(handler)
    client._robots.parse(["User-agent: adonde-vamos-bot", "Disallow: /privado/"])
    with pytest.raises(CrawlNotAllowed):
        client.fetch("https://example.org/agenda")


@pytest.mark.parametrize("redirects, ok", [(5, True), (6, False)])
def test_up_to_five_redirects_are_followed(redirects: int, ok: bool) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        hop = int(request.url.params.get("hop", "0"))
        if hop < redirects:
            return httpx.Response(302, headers={"location": f"/agenda?hop={hop + 1}"})
        return httpx.Response(200, text="<p>ok</p>", headers=HTML)

    client = html_client(handler)
    if ok:
        assert client.fetch("https://example.org/agenda") == "<p>ok</p>"
    else:
        with pytest.raises(UnsafeResponse):
            client.fetch("https://example.org/agenda")


def test_a_200_with_a_location_header_is_a_page_not_a_redirect() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<p>ok</p>", headers={**HTML, "location": "/otra"})

    assert html_client(handler).fetch("https://example.org/agenda") == "<p>ok</p>"


def test_a_failed_page_reports_its_status_and_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, headers=HTML)

    with pytest.raises(httpx.HTTPStatusError) as error:
        html_client(handler).fetch("https://example.org/agenda")
    assert error.value.response.status_code == 404
    assert str(error.value.request.url) == "https://example.org/agenda"


def test_size_caps_are_inclusive(monkeypatch) -> None:
    from ingestion import fetch as fetch_module

    monkeypatch.setattr(fetch_module, "MAX_PAGE_BYTES", 10)
    body = b"<p>12345</p>"[:10]

    def declared(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers=HTML, content=body)  # content-length: 10

    def streamed(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers=HTML, content=iter([body[:4], body[4:]]))

    for handler in (declared, streamed):
        assert html_client(handler).fetch("https://example.org/agenda") == body.decode()


def test_an_html_page_without_type_may_start_with_spaces_or_html_tag() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"\n   <HTML><p>ok</p></HTML>")

    assert "ok" in html_client(handler).fetch("https://example.org/agenda")


def test_pages_are_decoded_with_their_charset_and_bad_bytes_do_not_crash() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/latin":
            return httpx.Response(
                200,
                headers={"content-type": "text/html; charset=iso-8859-1"},
                content="<p>Paraná</p>".encode("latin-1"),
            )
        return httpx.Response(200, headers=HTML, content=b"<p>ok \xff</p>")

    client = html_client(handler)
    assert client.fetch("https://example.org/latin") == "<p>Paraná</p>"
    assert client.fetch("https://example.org/bad") == "<p>ok �</p>"


def test_requests_wait_the_polite_pause_between_them(monkeypatch) -> None:
    from ingestion import fetch as fetch_module

    clock = {"now": 100.0}
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock["now"] += seconds

    monkeypatch.setattr(fetch_module.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(fetch_module.time, "sleep", sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<p>ok</p>", headers=HTML)

    client = html_client(handler)
    client.pause_seconds = 2.0
    client.fetch("https://example.org/a")  # the first request never waits
    clock["now"] = 101.5
    client.fetch("https://example.org/b")  # 1.5 s after the last one: waits 0.5 s
    clock["now"] = 104.0
    client.fetch("https://example.org/c")  # exactly 2 s after: no wait
    assert sleeps == [0.5]


@pytest.mark.parametrize("status", [300, 301, 304, 399])
def test_a_robots_txt_that_cannot_be_read_as_a_3xx_stops_the_pass(status: int) -> None:
    # Found in code review: a 3xx without Location was read as "no robots.txt" (allow all).
    client, _ = client_for({"https://example.org/robots.txt": (status, "")})
    with pytest.raises(CrawlNotAllowed):
        client.check_permissions()


@pytest.mark.parametrize("status", [400, 404, 410])
def test_a_4xx_robots_txt_means_no_rules(status: int) -> None:
    # Killed mutants: the 3xx rule must stop at 399, so 400 still means "no robots.txt".
    client, _ = client_for({"https://example.org/robots.txt": (status, "")})
    assert client.check_permissions() == {}
