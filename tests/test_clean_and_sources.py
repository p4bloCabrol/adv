import dataclasses

import httpx
import pytest

from ingestion.clean import html_to_text, is_widget_link
from ingestion.sources import PARANA, SANTA_FE, links_matching, walk

LISTING_SF_1 = """
<html><head><script>track()</script><style>p{}</style></head><body>
<nav><a href="/">Inicio</a></nav>
<a href="/evento/feria-de-libros/">Feria de libros</a><p>20 diciembre, 2026</p><p>Gratuito</p>
<a href="https://facebook.com/sharer?u=x">Compartir</a>
<a href="/eventos/?pno=2">2</a>
<footer>Todos los derechos reservados</footer>
</body></html>
"""
# A source read from its listings only, for the pagination tests (Santa Fe was one before D-23).
LISTINGS_ONLY = dataclasses.replace(SANTA_FE, name="listings_only", detail_pattern=None)
LISTING_SF_2 = '<a href="/evento/coro-navideno/">Coro navideño</a><a href="/eventos/?pno=1">1</a>'

LISTING_PR = """
<a href="/landingsagenda/concierto-de-coro">Concierto de coro</a>
<a href="/landingsagenda/concierto-de-coro">Ver más</a>
<a href="/agenda?page=2">2</a>
"""
LISTING_PR_2 = '<a href="/landingsagenda/muestra-de-danza">Muestra de danza</a>'


def test_html_to_text_drops_noise_and_keeps_absolute_links() -> None:
    text = html_to_text(LISTING_SF_1, "https://agenda.santafeciudad.gov.ar/eventos/")
    assert "Feria de libros <https://agenda.santafeciudad.gov.ar/evento/feria-de-libros/>" in text
    assert "20 diciembre, 2026" in text
    for noise in ("track()", "Inicio", "derechos reservados", "facebook"):
        assert noise not in text


def test_html_to_text_drops_empty_links_and_contact_widgets() -> None:
    html = (
        '<a href="/uploads/a.jpg"><img src="a.jpg"></a>'
        '<a href="https://wa.me/+5434351">147</a>'
        '<a href="https://telegram.me/share/url?u=x">Telegram</a>'
        '<a href="/cdn-cgi/l/email-protection#abc">mail</a>'
        "<p>Concierto</p>"
    )
    text = html_to_text(html, "https://www.parana.gob.ar/landingsagenda/x")
    assert "uploads" not in text and "wa.me" not in text and "cdn-cgi" not in text
    assert "Concierto" in text


def fake_fetch(pages: dict[str, str]):
    requested: list[str] = []

    def fetch(url: str) -> str:
        requested.append(url)
        return pages[url]

    return fetch, requested


def test_santa_fe_walk_follows_pagination_and_returns_each_event_page() -> None:
    # D-23: Santa Fe's listing has no address, so each event's own page is read.
    base = "https://agenda.santafeciudad.gov.ar"
    fetch, requested = fake_fetch(
        {
            f"{base}/eventos/": LISTING_SF_1,
            f"{base}/eventos/?pno=2": LISTING_SF_2,
            f"{base}/eventos/?pno=1": LISTING_SF_2,
            f"{base}/evento/feria-de-libros/": "<p>Dónde: Plaza 25 de Mayo</p>",
            f"{base}/evento/coro-navideno/": "<p>Dónde: Catedral</p>",
        }
    )
    pages = walk(SANTA_FE, fetch)
    assert [p.url for p in pages] == [
        f"{base}/evento/feria-de-libros/",
        f"{base}/evento/coro-navideno/",
    ]
    assert f"{base}/eventos/?pno=2" in requested
    assert f"{base}/eventos/categorias/agenda-de-verano/" not in requested


def test_parana_walk_returns_each_detail_page_once() -> None:
    fetch, requested = fake_fetch(
        {
            "https://www.parana.gob.ar/agenda": LISTING_PR,
            "https://www.parana.gob.ar/agenda?page=2": LISTING_PR_2,
            "https://www.parana.gob.ar/landingsagenda/concierto-de-coro": "<h1>Concierto de coro</h1>",
            "https://www.parana.gob.ar/landingsagenda/muestra-de-danza": "<h1>Muestra de danza</h1>",
        }
    )
    pages = walk(PARANA, fetch)
    assert [p.url for p in pages] == [
        "https://www.parana.gob.ar/landingsagenda/concierto-de-coro",
        "https://www.parana.gob.ar/landingsagenda/muestra-de-danza",
    ]
    assert requested.count("https://www.parana.gob.ar/landingsagenda/concierto-de-coro") == 1


def test_walk_stops_at_max_pages() -> None:
    endless = {
        f"https://agenda.santafeciudad.gov.ar/eventos/?pno={n}": f'<a href="/eventos/?pno={n + 1}">next</a>'
        for n in range(1, 50)
    }
    endless["https://agenda.santafeciudad.gov.ar/eventos/"] = '<a href="/eventos/?pno=1">1</a>'
    fetch, requested = fake_fetch(endless)
    walk(LISTINGS_ONLY, fetch)
    assert len(requested) == LISTINGS_ONLY.max_pages


def test_ticket_links_keep_their_url_even_if_the_domain_contains_a_widget_name() -> None:
    # Found in code review: "boletix.com" contains "x.com" and lost its URL.
    text = html_to_text('<a href="https://www.boletix.com/show">Entradas</a>', "https://x.org/")
    assert "Entradas <https://www.boletix.com/show>" in text


@pytest.mark.parametrize(
    "url,widget",
    [
        ("https://x.com/share", True),
        ("https://www.facebook.com/sharer", True),
        ("https://wa.me/5434", True),
        ("tel:147", True),
        ("mailto:a@b.org", True),
        ("https://www.parana.gob.ar/cdn-cgi/l/email-protection", True),
        ("https://www.boletix.com/show", False),
        ("https://concert.me/x", False),
        ("https://www.parana.gob.ar/landingsagenda/coro", False),
    ],
)
def test_is_widget_link_matches_hosts_not_substrings(url: str, widget: bool) -> None:
    assert is_widget_link(url) is widget


def test_headers_inside_event_cards_are_kept() -> None:
    # Found in code review: <article><header> holds the title and date in many agendas.
    html = (
        "<header>Menú del sitio</header>"
        "<article><header><h3>Diseña Santa Fe</h3><time>12 dic</time></header><p>Gratis</p></article>"
        "<footer>Derechos reservados</footer>"
    )
    text = html_to_text(html, "https://x.org/")
    assert "Diseña Santa Fe" in text and "12 dic" in text
    assert "Menú del sitio" not in text and "Derechos reservados" not in text


def test_a_failing_detail_page_is_skipped_not_the_whole_source() -> None:
    # Found in code review: one 404 threw away every event of the source.
    def fetch(url: str) -> str:
        if url.endswith("muestra-de-danza"):
            raise httpx.HTTPStatusError(
                "404", request=httpx.Request("GET", url), response=httpx.Response(404)
            )
        return {
            "https://www.parana.gob.ar/agenda": LISTING_PR,
            "https://www.parana.gob.ar/agenda?page=2": LISTING_PR_2,
        }.get(url, "<h1>detalle</h1>")

    pages = walk(PARANA, fetch)
    assert [p.url for p in pages] == ["https://www.parana.gob.ar/landingsagenda/concierto-de-coro"]


def test_a_failing_second_listing_page_is_skipped() -> None:
    def fetch(url: str) -> str:
        if url.endswith("pno=2"):
            raise httpx.ConnectTimeout("timed out", request=httpx.Request("GET", url))
        return LISTING_SF_1

    pages = walk(LISTINGS_ONLY, fetch)
    assert [p.url for p in pages] == ["https://agenda.santafeciudad.gov.ar/eventos/"]


def test_a_failing_start_page_fails_the_source() -> None:
    def fetch(url: str) -> str:
        raise httpx.ConnectTimeout("timed out", request=httpx.Request("GET", url))

    with pytest.raises(httpx.ConnectTimeout):
        walk(LISTINGS_ONLY, fetch)


@pytest.mark.parametrize(
    "url", ["https://www.facebook.com.ar/x", "https://fb.me/x", "https://lnkd.in/x"]
)
def test_regional_and_short_share_domains_are_widgets(url: str) -> None:
    # Found in code review: exact-domain matching missed facebook.com.ar and fb.me.
    assert is_widget_link(url)


def test_failed_pagination_pages_do_not_use_up_the_page_budget() -> None:
    # Found in code review: three 404s in the pagination left only 7 of 10 listing pages.
    pages = {
        "https://agenda.santafeciudad.gov.ar/eventos/": "".join(
            f'<a href="/eventos/?pno={n}">{n}</a>' for n in range(2, 16)
        )
    }
    broken = {f"https://agenda.santafeciudad.gov.ar/eventos/?pno={n}" for n in (2, 3, 4)}

    def fetch(url: str) -> str:
        if url in broken:
            raise httpx.HTTPStatusError(
                "404", request=httpx.Request("GET", url), response=httpx.Response(404)
            )
        return pages.get(url, "<p>listado</p>")

    assert len(walk(LISTINGS_ONLY, fetch)) == LISTINGS_ONLY.max_pages


def test_pages_left_in_the_queue_after_too_many_failures_are_counted_as_lost() -> None:
    # Found in code review: unvisited pagination links were dropped without being counted.
    links = "".join(f'<a href="/eventos/?pno={n}">{n}</a>' for n in range(2, 30))
    lost: list[str] = []

    def fetch(url: str) -> str:
        if url.endswith("/eventos/"):
            return links
        raise httpx.ConnectTimeout("timed out", request=httpx.Request("GET", url))

    walk(LISTINGS_ONLY, fetch, on_skip=lost.append)
    assert len(lost) == 28  # 10 tried and failed + 18 never tried


def test_detail_pages_stop_after_too_many_failures() -> None:
    # Found in code review: a site going down after the listing got every detail URL tried.
    links = "".join(f'<a href="/landingsagenda/e{n}">e{n}</a>' for n in range(40))
    requested: list[str] = []
    lost: list[str] = []

    def fetch(url: str) -> str:
        requested.append(url)
        if url.endswith("/agenda"):
            return links
        raise httpx.ConnectTimeout("down", request=httpx.Request("GET", url))

    assert walk(PARANA, fetch, on_skip=lost.append) == []
    assert len(requested) == 1 + PARANA.max_pages  # the listing, then max_pages failures
    assert len(lost) == 40


def test_html_to_text_link_edge_cases_give_exact_text() -> None:
    html = (
        "<p>Inicio</p>"
        "<a>Sin destino</a>"  # no href at all
        '<a href="">Vacío</a>'
        '<a href="#arriba">Arriba</a>'
        '<a href="http://[roto">Roto</a>'  # urljoin raises ValueError
        '<a href="/landingsagenda/x"> <img src="a.png"> </a>'  # only an image and spaces
        '<a href="/entradas">Comprar<br>entradas</a>'
    )
    text = html_to_text(html, "https://www.parana.gob.ar/agenda")
    assert text == (
        "Inicio\nSin destino\nVacío\nArriba\nRoto\n"
        "Comprar entradas <https://www.parana.gob.ar/entradas>"
    )


def test_links_matching_skips_anchors_without_href_and_malformed_ones() -> None:
    html = '<a name="top">top</a><a href="http://[roto">x</a><a href="/landingsagenda/real">z</a>'
    found = links_matching(html, "https://www.parana.gob.ar/agenda", PARANA.detail_pattern)
    assert found == ["https://www.parana.gob.ar/landingsagenda/real"]


def test_listing_failures_stop_exactly_at_the_cap_and_report_each_lost_url() -> None:
    urls = [f"https://agenda.santafeciudad.gov.ar/eventos/?pno={n}" for n in range(2, 30)]
    requested: list[str] = []
    lost: list[str] = []

    def fetch(url: str) -> str:
        requested.append(url)
        if url == LISTINGS_ONLY.start_url:
            return "".join(f'<a href="{u}">p</a>' for u in urls)
        raise httpx.ConnectTimeout("timed out", request=httpx.Request("GET", url))

    walk(LISTINGS_ONLY, fetch, on_skip=lost.append)
    assert requested == [LISTINGS_ONLY.start_url] + urls[: LISTINGS_ONLY.max_pages]
    assert lost == urls  # the ones tried and failed, then the ones never tried, in order


def test_a_failing_detail_page_is_reported_by_its_url() -> None:
    lost: list[str] = []

    def fetch(url: str) -> str:
        if url == PARANA.start_url:
            return '<a href="/landingsagenda/roto">e</a>'
        raise httpx.ConnectTimeout("down", request=httpx.Request("GET", url))

    walk(PARANA, fetch, on_skip=lost.append)
    assert lost == ["https://www.parana.gob.ar/landingsagenda/roto"]


def test_listing_pages_that_link_back_are_fetched_once() -> None:
    page_2 = "https://agenda.santafeciudad.gov.ar/eventos/?pno=2"
    page_3 = "https://agenda.santafeciudad.gov.ar/eventos/?pno=3"
    links = f'<a href="{page_2}">2</a><a href="{page_3}">3</a>'
    fetch, requested = fake_fetch({LISTINGS_ONLY.start_url: links, page_2: links, page_3: links})

    walk(LISTINGS_ONLY, fetch)
    assert requested == [LISTINGS_ONLY.start_url, page_2, page_3]


def test_event_pages_per_pass_are_capped_and_the_rest_logged(caplog) -> None:
    # Found in review: a listing linking hundreds of event pages meant hundreds of requests
    # and paid model calls in one pass.
    capped = dataclasses.replace(PARANA, max_details=3)
    links = "".join(f'<a href="/landingsagenda/e{n}">e{n}</a>' for n in range(5))
    requested: list[str] = []
    lost: list[str] = []

    def fetch(url: str) -> str:
        requested.append(url)
        return links if url.endswith("/agenda") else "<p>evento</p>"

    pages = walk(capped, fetch, on_skip=lost.append)
    assert len(pages) == 3 and len(requested) == 1 + 3
    assert lost == []  # not failures: they must not trip the "pages lost" alert
    assert "2 event pages over the cap of 3 were not read" in caplog.text
