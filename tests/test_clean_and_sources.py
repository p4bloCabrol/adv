from ingestion.clean import html_to_text
from ingestion.sources import PARANA, SANTA_FE, walk

LISTING_SF_1 = """
<html><head><script>track()</script><style>p{}</style></head><body>
<nav><a href="/">Inicio</a></nav>
<a href="/evento/feria-de-libros/">Feria de libros</a><p>20 diciembre, 2026</p><p>Gratuito</p>
<a href="https://facebook.com/sharer?u=x">Compartir</a>
<a href="/eventos/?pno=2">2</a>
<footer>Todos los derechos reservados</footer>
</body></html>
"""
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


def test_santa_fe_walk_follows_pagination_and_returns_listings() -> None:
    fetch, requested = fake_fetch({
        "https://agenda.santafeciudad.gov.ar/eventos/": LISTING_SF_1,
        "https://agenda.santafeciudad.gov.ar/eventos/?pno=2": LISTING_SF_2,
        "https://agenda.santafeciudad.gov.ar/eventos/?pno=1": LISTING_SF_2,
    })
    pages = walk(SANTA_FE, fetch)
    assert [p.url for p in pages] == requested
    assert "https://agenda.santafeciudad.gov.ar/eventos/?pno=2" in requested


def test_parana_walk_returns_each_detail_page_once() -> None:
    fetch, requested = fake_fetch({
        "https://www.parana.gob.ar/agenda": LISTING_PR,
        "https://www.parana.gob.ar/agenda?page=2": LISTING_PR_2,
        "https://www.parana.gob.ar/landingsagenda/concierto-de-coro": "<h1>Concierto de coro</h1>",
        "https://www.parana.gob.ar/landingsagenda/muestra-de-danza": "<h1>Muestra de danza</h1>",
    })
    pages = walk(PARANA, fetch)
    assert [p.url for p in pages] == [
        "https://www.parana.gob.ar/landingsagenda/concierto-de-coro",
        "https://www.parana.gob.ar/landingsagenda/muestra-de-danza",
    ]
    assert requested.count("https://www.parana.gob.ar/landingsagenda/concierto-de-coro") == 1


def test_walk_stops_at_max_pages() -> None:
    endless = {f"https://agenda.santafeciudad.gov.ar/eventos/?pno={n}":
               f'<a href="/eventos/?pno={n + 1}">next</a>' for n in range(1, 50)}
    endless["https://agenda.santafeciudad.gov.ar/eventos/"] = '<a href="/eventos/?pno=1">1</a>'
    fetch, requested = fake_fetch(endless)
    walk(SANTA_FE, fetch)
    assert len(requested) == SANTA_FE.max_pages
