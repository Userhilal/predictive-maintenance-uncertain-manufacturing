"""The look of the application: light files, honest drawings, and movement that a person can stop."""
import http.client
import re
from pathlib import Path
from threading import Thread

import pytest

from dashboard.server import SCRIPTS, DashboardServer

from src.integration.evidence import Evidence

FOLDER = Path(__file__).resolve().parents[2] / "dashboard"
STYLE = (FOLDER / "experience.css").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def get():
    with DashboardServer(0, Evidence()) as app:
        worker = Thread(target=app.serve_forever, daemon=True)
        worker.start()

        def ask(path):
            connection = http.client.HTTPConnection(app.authority, timeout=5)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                return response.status, dict(response.getheaders()), response.read()
            finally:
                connection.close()

        yield ask
        app.shutdown()
        worker.join()


def test_drawings_are_served_kept_by_the_browser_and_light(get):
    total = 0
    for name in ("motor", "motor-spin", "truck", "hall", "works"):
        status, headers, body = get(f"/scenes/{name}.webp")
        assert status == 200 and headers["Content-Type"] == "image/webp" and body[8:12] == b"WEBP"
        assert headers["Cache-Control"] == "max-age=3600"
        total += len(body)
    assert total < 400_000  # The first page stays quick on a modest computer.
    assert get("/experience.css")[1]["Cache-Control"] == "no-store"
    assert get("/scenes/other.webp")[0] == 404


def test_every_address_used_by_the_style_is_served(get):
    for address in set(re.findall(r"url\((/[^)]+)\)", STYLE)):
        assert get(address)[0] == 200, address


def test_drawings_say_that_they_are_illustrations():
    scene = (FOLDER / "scene.js").read_text(encoding="utf-8")
    assert '"Illustration"' in scene and "scenes-paused" in scene
    page = (FOLDER / "index.html").read_text(encoding="utf-8")
    assert "sans suivi en direct" in page  # No live position is suggested next to the truck.
    assert "il ne localise pas une panne" in (FOLDER / "diagnosis.js").read_text(encoding="utf-8")


def test_reduced_motion_stops_every_animation():
    last = STYLE.rindex("@media (prefers-reduced-motion:reduce)")
    assert "animation:none!important" in STYLE[last:] and STYLE[last:].count("@media") == 1


def test_no_animation_is_named_without_being_defined():
    defined, words = set(re.findall(r"@keyframes ([a-z]+)", STYLE)), set(re.findall(r"animation:([a-z]+) ", STYLE))
    assert words <= defined, words - defined


def test_the_page_imports_no_script_from_outside():
    for name in SCRIPTS:
        assert not re.search(r"""from ["']https?:""", (FOLDER / name).read_text(encoding="utf-8")), name


def test_the_menu_changes_text_and_background_together():
    """The green used to fade behind text that was already dark: the word could not be read for a moment."""
    link = re.search(r"^\.rail nav a \{([^}]*)\}", STYLE, re.M).group(1)
    assert "transition:none" in link and "animation:arrived .3s step-end" in STYLE


def test_the_bar_shows_the_services_only_when_one_is_missing():
    page, start, core = ((FOLDER / name).read_text(encoding="utf-8") for name in ("index.html", "app.js", "core.js"))
    assert re.search(r'id="connection"[^>]* hidden>', page)
    assert "hidden = ready === list.length" in start and "byId(id).hidden = up" in start
    assert 'byId("connection").hidden = false' in core  # A stopped server is still announced.


def test_the_reports_keep_the_human_confirmation_notice():
    """The sentence left the bottom of the screen at the owner's request. The printed evidence keeps it."""
    text = (FOLDER.parent / "src" / "reports.py").read_text(encoding="utf-8")
    assert "Une personne qualifiée doit confirmer chaque action." in text


def test_a_collapsed_menu_moves_only_its_own_counters():
    """The counter of the page used to jump to the corner of its card when the menu was collapsed."""
    base = (FOLDER / "app.css").read_text(encoding="utf-8")
    assert ".collapsed .rail .count" in base and ".collapsed .count" not in base


def test_the_person_signs_in_from_the_foot_of_the_side_menu():
    page = (FOLDER / "index.html").read_text(encoding="utf-8")
    rail, bar = page[page.index('<aside class="rail"'):page.index("</aside>")], page[page.index('<header class="topbar"'):page.index("</header>", page.index('<header class="topbar"'))]
    assert 'id="account"' in rail and "Se connecter" in rail and 'id="account-logout"' in rail and "popover" in rail
    assert "account" not in bar and "connecter" not in bar
    start = (FOLDER / "app.js").read_text(encoding="utf-8")
    assert 'post("/api/logout"' in start and 'post("/api/login"' in start


def test_a_record_name_does_not_wear_the_style_of_a_card():
    """The type of a record was its class. « proposal » and « order » are also the names of two cards: the name was drawn in a stray frame."""
    script = (FOLDER / "reports.js").read_text(encoding="utf-8")
    assert '"with-icon")' in script and '"with-icon " +' not in script
