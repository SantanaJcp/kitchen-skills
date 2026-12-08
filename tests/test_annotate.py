"""skills/ui-proposal/annotate.js: static safety, and its `#ann=` playback rendered by real headless Chromium.

The live cases serve tests/corpus/annotate/proposal.html and annotate.js from a throwaway directory on 127.0.0.1,
port 0, and run every Chromium in parallel with its own profile and HOME. Without Chromium they are skipped, never passed.
"""
import base64
import functools
import http.server
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import unittest
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ANNOTATE = REPO / "skills" / "ui-proposal" / "annotate.js"
CORPUS = REPO / "tests" / "corpus" / "annotate"
FIXTURE = CORPUS / "proposal.html"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
NOTES = {"rev": "r2", "notes": [
    {"id": "n1", "anchor": "data-ann", "regionId": "filters", "selector": '[data-ann="filters"]',
     "bbox": {"x": 24, "y": 80, "w": 400, "h": 36}, "comment": "Filtros más compactos"},
    {"id": "n2", "anchor": "region", "regionId": None, "selector": None,
     "bbox": {"x": 40, "y": 140, "w": 300, "h": 90}, "comment": "Añadir acción rápida aquí, por favor"},
    {"id": "n3", "anchor": "data-ann", "regionId": "header", "selector": '[data-ann="header"]', "comment": "Sin bbox: rect vivo"},
]}


def b64url(payload) -> str:
    return base64.urlsafe_b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode("ascii").rstrip("=")


def find_chromium():
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if path := shutil.which(name):
            return path
    return None


class Elements(HTMLParser):
    """Every start tag's attributes, plus the document's text."""

    def __init__(self):
        super().__init__()
        self.elements, self.text = [], []

    def handle_starttag(self, tag, attrs):
        self.elements.append(dict(attrs))

    def handle_data(self, data):
        self.text.append(data)


def parse(dom: str) -> Elements:
    parser = Elements()
    parser.feed(dom)
    return parser


def style_px(element: dict) -> dict:
    return {k: float(v) for k, v in re.findall(r"(left|top|width|height):\s*(-?[\d.]+)px", element.get("style", ""))}


class Static(unittest.TestCase):
    def test_annotate_js_is_self_contained_and_read_only(self):
        self.assertTrue(ANNOTATE.is_file(), "skills/ui-proposal/annotate.js ships next to SKILL.md")
        source = ANNOTATE.read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"https?://", source), [], "no external URLs or imports")
        for token in ("getUserMedia", "eval(", "new Function", "fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "import "):
            with self.subTest(token=token):
                self.assertNotIn(token, source)

    def test_fixture_is_wired(self):
        html = FIXTURE.read_text(encoding="utf-8")
        for token in ('<meta name="ann-rev" content="r2">', '<meta name="ann-states" content="empty,dense">',
                      'data-ann="header"', 'data-ann="filters"', 'data-ann="list"', '<script src="./annotate.js" defer></script>'):
            with self.subTest(token=token):
                self.assertIn(token, html)


class Playback(unittest.TestCase):
    """One parallel batch of headless Chromium runs; each test reads its own result."""

    RUNS = {
        "notes": ("dump", "proposal.html#ann=" + b64url(NOTES) + "&focus=n2"),
        "raw_list": ("dump", "proposal.html#ann=" + b64url(NOTES["notes"][:1])),
        "garbage": ("dump", "proposal.html#ann=!!!"),
        "not_json": ("dump", "proposal.html#ann=" + base64.urlsafe_b64encode(b"{nope").decode().rstrip("=")),
        "stale": ("dump", "proposal.html#ann=" + b64url({**NOTES, "rev": "r1"})),
        "plain": ("dump", "proposal.html?v=b&state=dense"),
        "drive": ("dump", "drive.html?v=a"),
        "png": ("screenshot", "proposal.html#ann=" + b64url(NOTES) + "&focus=n1"),
    }

    @classmethod
    def setUpClass(cls):
        chromium = find_chromium()
        if not chromium:
            raise unittest.SkipTest("no chromium or google-chrome on PATH: live playback checks skipped, not passed")
        cls.tmp = Path(tempfile.mkdtemp(prefix="kitchen-annotate-"))
        site = cls.tmp / "site"
        site.mkdir()
        for page in ("proposal.html", "drive.html"):
            shutil.copy(CORPUS / page, site / page)
        if ANNOTATE.is_file():
            shutil.copy(ANNOTATE, site / "annotate.js")
        handler = functools.partial(Quiet, directory=str(site))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{cls.server.server_address[1]}/"
        try:
            procs = {name: cls.launch(chromium, name, mode, base + suffix) for name, (mode, suffix) in cls.RUNS.items()}
            cls.results = {name: (p.communicate(timeout=60), p.returncode) for name, p in procs.items()}
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def launch(cls, chromium, name, mode, url):
        work = cls.tmp / name
        work.mkdir()
        output = ["--dump-dom"] if mode == "dump" else [f"--screenshot={work / 'shot.png'}", "--force-device-scale-factor=2"]
        args = [chromium, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                f"--user-data-dir={work / 'profile'}", "--window-size=1280,800", *output, url]
        env = {**os.environ, "HOME": str(work)}
        return subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)

    @classmethod
    def tearDownClass(cls):
        server = getattr(cls, "server", None)
        if server:
            server.shutdown()
            server.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def dom(self, name) -> Elements:
        (stdout, stderr), code = self.results[name]
        self.assertEqual(code, 0, stderr[-2000:])
        self.assertIn("</html>", stdout, stderr[-2000:])
        return parse(stdout)

    def boxes(self, page: Elements) -> dict:
        return {e["data-ann-box"]: e for e in page.elements if "data-ann-box" in e}

    def test_boxes_match_bbox_and_utf8_comment(self):
        page = self.dom("notes")
        boxes = self.boxes(page)
        self.assertEqual(sorted(boxes), ["n1", "n2", "n3"])
        for note in NOTES["notes"][:2]:
            with self.subTest(note=note["id"]):
                b = note["bbox"]
                self.assertEqual(style_px(boxes[note["id"]]), {"left": b["x"], "top": b["y"], "width": b["w"], "height": b["h"]})
        live = style_px(boxes["n3"])
        self.assertEqual((live["left"], live["top"], live["width"], live["height"]), (0, 0, 1280, 65), "no bbox: the live header rect, 64px + 1px border")
        self.assertEqual(boxes["n2"].get("data-ann-focus"), "1")
        self.assertNotIn("data-ann-focus", boxes["n1"])
        self.assertIn("#2 Añadir acción rápida aquí, por favor", "".join(page.text), "focused label shows the UTF-8 comment")
        self.assertEqual([e for e in page.elements if "data-ann-error" in e], [])
        self.assertFalse([e for e in page.elements if "ann-bar" in e.get("class", "")], "playback is read-only: no toolbar")

    def test_raw_note_list_is_accepted(self):
        self.assertEqual(sorted(self.boxes(self.dom("raw_list"))), ["n1"])

    def test_malformed_payloads_render_an_error_banner(self):
        for name in ("garbage", "not_json", "stale"):
            with self.subTest(case=name):
                page = self.dom(name)
                self.assertEqual([e.get("data-ann-error") for e in page.elements if "data-ann-error" in e], ["1"])
                self.assertIn("ann-rev r1, page ann-rev r2" if name == "stale" else "payload rejected", "".join(page.text))

    def test_annotate_mode_mounts_toolbar_with_rev_variant_and_states(self):
        page = self.dom("plain")
        root = next(e for e in page.elements if "data-ann-variant" in e)
        self.assertEqual((root["data-ann-variant"], root["data-ann-state"]), ("b", "dense"))
        bar = [e for e in page.elements if "ann-bar" in e.get("class", "")]
        self.assertEqual(len(bar), 1)
        self.assertEqual(bar[0].get("data-ann-ui"), "1")
        text = "".join(page.text)
        for label in ("r2", "1:a", "2:b", "empty", "dense", "Annotate", "0 notes", "Clear", "Export"):
            with self.subTest(label=label):
                self.assertIn(label, text)
        pressed = [e for e in page.elements if e.get("aria-pressed") == "true"]
        self.assertEqual(len(pressed), 2, "exactly the current variant and state chips are pressed")

    def test_annotate_mode_intercepts_clicks_and_records_typed_notes(self):
        page = self.dom("drive")
        result = json.loads(next(t for t in page.text if t.startswith('{"pageClicks"')))
        self.assertEqual(result["pageClicks"], 1, "the page never sees a click while annotating, and does after")
        self.assertEqual(result["focused"], [True, True, True], "the note textarea has focus as soon as it opens")
        self.assertFalse(result["popoverAfterEscape"], "Escape cancels")
        notes = result["stored"]
        self.assertEqual([(n["id"], n["anchor"], n["regionId"], n["comment"]) for n in notes], [
            ("n1", "data-ann", "filters", "Más aire, por favor"),
            ("n2", "css-path", None, "css path"),
            ("n3", "region", None, "región")])
        self.assertEqual(notes[0]["selector"], '[data-ann="filters"]')
        self.assertEqual(notes[0]["bbox"], {"x": 0, "y": 0, "w": 1280, "h": 240}, "snaps to the section: 200px + 2 x 20px padding")
        self.assertEqual(notes[1]["selector"], "body > section:nth-of-type(2) > p > em")
        self.assertEqual(notes[2]["bbox"], {"x": 100, "y": 300, "w": 200, "h": 80})
        self.assertIsNone(notes[2]["selector"])
        for n in notes:
            with self.subTest(note=n["id"]):
                self.assertEqual((n["rev"], n["v"], n["viewport"]["w"]), ("r9", "a", 1280))
                self.assertLessEqual(len(n["textSnippet"]), 60)
        self.assertEqual((result["variant"], result["search"]), ("b", "?v=b"), "key 2 switches to the second variant in the URL")
        self.assertEqual(result["changes"], [{"v": "b", "state": ""}])

    def test_screenshot_is_a_2x_png(self):
        (_, stderr), code = self.results["png"]
        self.assertEqual(code, 0, stderr[-2000:])
        data = (self.tmp / "png" / "shot.png").read_bytes()
        self.assertTrue(data.startswith(PNG_SIGNATURE), "valid PNG signature")
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (2560, 1600), "--force-device-scale-factor=2 doubles the 1280x800 window")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    unittest.main()
