"""Tests for the subtle support link in the web UI."""

from html.parser import HTMLParser

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings


class SupportLinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.icons = []
        self.text = []
        self.active = False
        self.parents = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("id") == "coffee-link":
            self.links.append(attrs)
            self.parents.extend(parent for parent in self.stack if parent in ("header", "footer.statusbar", "template"))
            self.active = True
        elif self.active and tag == "svg":
            self.icons.append(attrs)
        if tag not in ("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"):
            classes = (attrs.get("class") or "").split()
            self.stack.append(tag + ("." + classes[0] if classes and tag == "footer" else ""))

    def handle_endtag(self, tag):
        if self.active and tag == "a":
            self.active = False
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i].split(".")[0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.active:
            self.text.append(data)


def test_buy_me_a_coffee_link():
    app = create_app(Settings(mode="demo"))
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        parser = SupportLinkParser()
        parser.stack = []
        parser.feed(response.text)

        assert len(parser.links) == 1
        link = parser.links[0]
        assert link["href"] == "https://buymeacoffee.com/CrysVega"
        assert link["target"] == "_blank"
        assert link["rel"] == "noopener noreferrer"
        assert "".join(parser.text).strip() == "Buy me a coffee"
        assert parser.parents == ["template"]
        footer = response.text.split('<footer class="statusbar">', 1)[1].split("</footer>", 1)[0]
        assert "buymeacoffee.com" not in footer
        mission = client.get("/js/panels/mission_panel.js?v=0.4.3-coffee2")
        assert mission.status_code == 200
        assert 'document.getElementById("coffee-link-template")' in mission.text
        assert "elQrTabs : elStageTabs" in mission.text
        assert "target.appendChild(coffeeLink)" in mission.text
        assert len(parser.icons) == 1
        assert parser.icons[0]["aria-hidden"] == "true"
        assert parser.icons[0]["fill"] == "none"

        css_response = client.get("/css/styles.css?v=0.4.3-coffee2")
        assert css_response.status_code == 200
        css = css_response.text.split("/* Subtle support link */", 1)[1]
        assert "background: transparent;" in css
        placement = css.split("html body .cl-stage-tabs > a.coffee-link", 1)[1].split("}", 1)[0]
        assert "margin-left: auto;" in placement
        assert "white-space: nowrap;" in placement
        assert "flex-shrink: 0;" in placement
        hidden = css.split("/* The VR status bar remains hidden. */", 1)[1]
        for selector in (
            'html[data-cam="1"] body a.coffee-link',
            'html[data-transparent-bg="1"] body a.coffee-link',
            'html[data-vr="1"] body a.coffee-link',
            "html body.vr-mode a.coffee-link",
        ):
            assert selector in hidden
        assert "display: none !important;" in hidden
