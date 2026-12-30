"""Tests for MyRig XR display modes, assets, and documentation."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(Settings(mode="demo"))) as c:
        yield c


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "url",
    [
        "/",
        "/?cam=1",
        "/?cam=0",
        "/?bg=transparent",
        "/?vr=1&bg=transparent",
        "/?vr=1&cam=1&bg=transparent",
    ],
)
def test_display_mode_pages_include_controls(client, url):
    response = client.get(url)
    assert response.status_code == 200
    header = response.text.split('<header class="topbar">', 1)[1].split("</header>", 1)[0]
    assert 'id="cam-toggle"' in header
    assert 'aria-pressed="false"' in header
    assert 'id="mode-toggle"' in header
    assert 'id="ui-scale-group"' in header
    for scale in ("compact", "auto", "large"):
        assert f'data-scale="{scale}"' in header
    for view in ("cockpit", "radios", "generic"):
        assert f'data-view="{view}"' in header
    assert 'src="/js/display_modes.js?v=0.4.3-coffee1"' in response.text


def test_display_mode_assets_and_styles(client):
    script = client.get("/js/display_modes.js?v=0.4.3")
    assert script.status_code == 200
    assert "cockpitpad_cam_mode_v1" in script.text

    response = client.get("/css/styles.css?v=0.4.3")
    assert response.status_code == 200
    css = response.text.split("v0.4.3: Single-line topbar", 1)[1]
    topbar = re.search(r"html body \.topbar\s*\{([^}]+)\}", css).group(1)
    assert "flex-wrap: nowrap" in topbar
    assert re.search(r"(?<![-\w])height:\s*36px", topbar)

    cam, transparent = css.split("v0.4.3: Transparent overlay", 1)
    assert "background: #000000 !important;" in cam
    assert "text-shadow: none !important;" in cam
    assert "box-shadow: none !important;" in cam

    selectors, declaration = transparent.split("{", 1)
    assert "background: transparent !important;" in declaration.split("}", 1)[0]
    for wrapper in ("html", "body", ".panel-stage", ".vr-kneeboard-root", ".vr-shell"):
        assert wrapper in selectors
    assert '.vr-cl-card' in transparent
    assert "rgba(0, 0, 0, 0.94)" in transparent


def run_display_script(search, stored=None, toggle=False, blocked=False):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required to execute the frontend display-mode script")
    harness = r"""
const fs = require('fs');
const vm = require('vm');
const input = JSON.parse(process.argv[1]);
const store = new Map();
if (input.stored !== null) store.set('cockpitpad_cam_mode_v1', input.stored);
const listeners = {};
const classes = new Set();
const button = {
  classList: { toggle(name, on) { if (on) classes.add(name); else classes.delete(name); } },
  setAttribute(name, value) { this[name] = value; },
  addEventListener(name, fn) { listeners[name] = fn; }
};
const location = new URL('http://localhost:8080/' + input.search);
const window = {
  location,
  localStorage: {
    getItem(k) { if (input.blocked) throw new Error('blocked'); return store.has(k) ? store.get(k) : null; },
    setItem(k, v) { if (input.blocked) throw new Error('blocked'); store.set(k, v); }
  },
  history: { state: null, replaceState(state, title, url) { window.location = new URL(url, location); } }
};
const theme = { setAttribute(k, v) { this[k] = v; } };
const document = {
  documentElement: { dataset: {} },
  readyState: 'complete',
  getElementById(id) { return id === 'cam-toggle' ? button : null; },
  querySelector() { return theme; }
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {window, document, URL, URLSearchParams});
if (input.toggle) listeners.click();
console.log(JSON.stringify({
  ...document.documentElement.dataset,
  stored: store.has('cockpitpad_cam_mode_v1') ? store.get('cockpitpad_cam_mode_v1') : null,
  pressed: button['aria-pressed'],
  search: window.location.search
}));
"""
    payload = json.dumps(dict(search=search, stored=stored, toggle=toggle, blocked=blocked))
    result = subprocess.run(
        [node, "-e", harness, payload, str(ROOT / "frontend/js/display_modes.js")],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    "search,stored,expected",
    [
        ("", None, "0"),
        ("?cam=1", None, "1"),
        ("?cam=1", "0", "1"),
        ("?cam=0", "1", "0"),
        ("", "1", "1"),
        ("", "0", "0"),
        ("?cam=invalid", "1", "1"),
        ("?vr=1&cam=1", None, "1"),
    ],
)
def test_cam_query_and_saved_preference(search, stored, expected):
    state = run_display_script(search, stored)
    assert state["cam"] == expected
    assert state["pressed"] == ("true" if expected == "1" else "false")
    if search in ("?cam=1", "?cam=0", "?vr=1&cam=1"):
        assert state["stored"] == expected
    assert state["transparentBg"] == "0"


@pytest.mark.parametrize("search", ["?bg=transparent", "?vr=1&bg=transparent", "/"])
def test_transparent_background_is_url_controlled(search):
    state = run_display_script("" if search == "/" else search, stored="1")
    assert state["transparentBg"] == ("1" if "transparent" in search else "0")
    assert state["cam"] == "1"


def test_cam_toggle_updates_preference_and_preserves_url():
    state = run_display_script("?vr=1&cam=1&bg=transparent", toggle=True)
    assert state["cam"] == "0"
    assert state["stored"] == "0"
    assert state["pressed"] == "false"
    assert "cam=0" in state["search"]
    assert "vr=1" in state["search"]
    assert "bg=transparent" in state["search"]
    restored = run_display_script("", stored=state["stored"], toggle=True)
    assert restored["cam"] == "1"
    assert restored["stored"] == "1"


def test_display_modes_work_when_storage_is_blocked():
    state = run_display_script("?cam=1&bg=transparent", toggle=True, blocked=True)
    assert state["cam"] == "0"
    assert state["transparentBg"] == "1"


def test_myrig_documentation_is_linked_and_complete():
    readme = read("README.md")
    assert "(docs/VR_OPENKNEEBOARD.md)" in readme
    assert "(docs/VR_MYRIG_XR.md)" in readme
    guide = read("docs/VR_MYRIG_XR.md")
    required = [
        "Setup A — Physical Tablet + Webcam Passthrough (Recommended for Touch)",
        "Setup B — Direct WebView2 Transparent Overlay",
        "📷 Camera (webcam)…",
        "Draw crop…",
        "Soft edge",
        "1280×720 · 60 fps",
        "3840×2160 · 30 fps",
        "When looking down",
        "Enable / disable selected panel",
        "Show while held",
        "Show / hide all",
        "Ctrl+F12",
        "system tray",
        "?cam=1",
        "http://127.0.0.1:8080/?vr=1&bg=transparent",
        "Use the window's own transparency",
    ]
    for text in required:
        assert text in guide


def test_current_version(client):
    assert client.get("/api/status").json()["version"] == "0.4.3"
    assert "## Features in v0.4.3" in read("README.md")
