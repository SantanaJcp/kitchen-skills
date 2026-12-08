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
import sys
import tempfile
import threading
import unittest
import zlib
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ANNOTATE = REPO / "skills" / "ui-proposal" / "annotate.js"
CORPUS = REPO / "tests" / "corpus" / "annotate"
FIXTURE = CORPUS / "proposal.html"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
NOTES = {"rev": "r2", "notes": [
    {"id": "n1", "rev": "r2", "anchor": "data-ann", "regionId": "filters", "selector": '[data-ann="filters"]',
     "bbox": {"x": 24, "y": 80, "w": 400, "h": 36}, "comment": "Filtros más compactos"},
    {"id": "n2", "rev": "r2", "anchor": "region", "regionId": None, "selector": None,
     "bbox": {"x": 40, "y": 140, "w": 300, "h": 90}, "comment": "Añadir acción rápida aquí, por favor"},
    {"id": "n3", "rev": "r2", "anchor": "data-ann", "regionId": "header", "selector": '[data-ann="header"]', "comment": "Sin bbox: rect vivo"},
]}
VARIANT_STATE_NOTES = {"rev": "r2", "notes": [
    {"id": "n1", "rev": "r2", "v": "b", "state": "dense", "anchor": "data-ann", "regionId": "filters",
     "selector": '[data-ann="filters"]', "comment": "Live filters on v=b dense"},
    {"id": "n2", "rev": "r2", "v": "a", "state": "empty", "anchor": "region", "regionId": None,
     "selector": None, "bbox": {"x": 10, "y": 10, "w": 100, "h": 40}, "comment": "Hidden on v=b dense"},
]}


def b64url(payload) -> str:
    return base64.urlsafe_b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode("ascii").rstrip("=")


def find_chromium():
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if path := shutil.which(name):
            return path
    return None


def linux_userns_restricted() -> bool:
    try:
        return Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns").read_text(encoding="utf-8").strip() == "1"
    except OSError:
        return False


def browser_args(chromium: str, work: Path, mode: str, url: str, *, platform: str = sys.platform,
                 env=None, userns_restricted=None) -> list[str]:
    env = os.environ if env is None else env
    restricted = linux_userns_restricted() if userns_restricted is None else userns_restricted
    output = ["--dump-dom"] if mode == "dump" else [f"--screenshot={work / 'shot.png'}", "--force-device-scale-factor=2"]
    sandbox = ["--no-sandbox", "--disable-dev-shm-usage"] if platform == "linux" and (env.get("CI") or restricted) else []
    return [chromium, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            *sandbox, f"--user-data-dir={work / 'profile'}", "--window-size=1280,800", *output, url]


def clip_stderr(stderr: str) -> str:
    return stderr if len(stderr) <= 2000 else stderr[:1000] + "\n...\n" + stderr[-1000:]


def decode_png_rows(data: bytes, max_rows: int) -> tuple[int, int, int, list[bytearray]]:
    """Decode the first max_rows scanlines of an 8-bit non-interlaced RGB/RGBA PNG using stdlib only."""
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG")
    pos = len(PNG_SIGNATURE)
    idat = bytearray()
    width = height = bit_depth = color_type = interlace = 0
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
        elif kind == b"IDAT":
            idat.extend(chunk)
        elif kind == b"IEND":
            break
    if bit_depth != 8 or interlace != 0 or color_type not in (2, 6):
        raise ValueError(f"unsupported PNG format: bit_depth={bit_depth}, color_type={color_type}, interlace={interlace}")
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    rows = []
    prev = bytearray(stride)
    limit = min(height, max_rows)
    for y in range(limit):
        start = y * (stride + 1)
        ftype = raw[start]
        line = bytearray(raw[start + 1:start + 1 + stride])
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        elif ftype != 0:
            raise ValueError(f"unsupported PNG filter type {ftype}")
        rows.append(line)
        prev = line
    return width, height, bpp, rows


def reap(procs: list[subprocess.Popen]) -> None:
    """Terminate, kill if needed, reap every live subprocess, and close its pipes."""
    for p in procs:
        if p.poll() is None:
            p.terminate()
    for p in procs:
        if p.poll() is None:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=5)
        for stream in (p.stdout, p.stderr):
            if stream:
                stream.close()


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

    def test_launch_failure_reaps_started_processes_before_cleanup(self):
        started = []

        class FailingBatch(Playback):
            RUNS = {"first": ("dump", "proposal.html"), "boom": ("dump", "proposal.html")}

            @classmethod
            def launch(cls, chromium, name, mode, url):
                if name == "boom":
                    raise RuntimeError("simulated browser launch failure")
                p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                started.append(p)
                return p

        orig_find = find_chromium
        try:
            globals()["find_chromium"] = lambda: "fake-chromium"
            with self.assertRaisesRegex(RuntimeError, "simulated browser launch failure"):
                FailingBatch.setUpClass()
        finally:
            globals()["find_chromium"] = orig_find

        self.assertEqual(len(started), 1)
        self.assertIsNotNone(started[0].poll(), "already-started subprocess must be terminated and reaped")
        self.assertFalse(FailingBatch.tmp.exists(), "throwaway directory must be deleted on setup failure")

    def test_linux_ci_or_apparmor_userns_adds_no_sandbox(self):
        work = Path("/tmp/fake")
        ci_args = browser_args("chromium", work, "dump", "http://127.0.0.1/", platform="linux", env={"CI": "true"}, userns_restricted=False)
        self.assertIn("--no-sandbox", ci_args)
        self.assertIn("--disable-dev-shm-usage", ci_args)
        apparmor_args = browser_args("chromium", work, "dump", "http://127.0.0.1/", platform="linux", env={}, userns_restricted=True)
        self.assertIn("--no-sandbox", apparmor_args)
        local_args = browser_args("chromium", work, "dump", "http://127.0.0.1/", platform="linux", env={}, userns_restricted=False)
        self.assertNotIn("--no-sandbox", local_args)
        mac_args = browser_args("chromium", work, "dump", "http://127.0.0.1/", platform="darwin", env={"CI": "true"}, userns_restricted=True)
        self.assertNotIn("--no-sandbox", mac_args)


class Playback(unittest.TestCase):
    """One parallel batch of headless Chromium runs; each test reads its own result."""

    RUNS = {
        "notes": ("dump", "proposal.html#ann=" + b64url(NOTES) + "&focus=n2"),
        "variant_state": ("dump", "proposal.html?v=b&state=dense#ann=" + b64url(VARIANT_STATE_NOTES) + "&focus=n1"),
        "raw_list": ("dump", "proposal.html#ann=" + b64url(NOTES["notes"][:1])),
        "raw_no_rev": ("dump", "proposal.html#ann=" + b64url([{k: v for k, v in NOTES["notes"][0].items() if k != "rev"}])),
        "empty_rev": ("dump", "proposal.html#ann=" + b64url({"rev": "", "notes": NOTES["notes"][:1]})),
        "garbage": ("dump", "proposal.html#ann=!!!"),
        "not_json": ("dump", "proposal.html#ann=" + base64.urlsafe_b64encode(b"{nope").decode().rstrip("=")),
        "stale": ("dump", "proposal.html#ann=" + b64url({"rev": "r1", "notes": [{**n, "rev": "r1"} for n in NOTES["notes"]]})),
        "raw_stale": ("dump", "proposal.html#ann=" + b64url([{**NOTES["notes"][0], "rev": "r1"}])),
        "focus_mismatch": ("dump", "proposal.html?v=a#ann=" + b64url(VARIANT_STATE_NOTES) + "&focus=n1"),
        "plain": ("dump", "proposal.html?v=b&state=dense"),
        "drive": ("dump", "drive.html?v=a"),
        "png": ("screenshot", "proposal.html#ann=" + b64url(NOTES) + "&focus=n1"),
    }

    @classmethod
    def setUpClass(cls):
        chromium = find_chromium()
        if not chromium:
            raise unittest.SkipTest("no chromium or google-chrome on PATH: live playback checks skipped, not passed")
        cls.tmp = None
        cls.server = None
        cls.server_started = False
        cls.procs = []
        try:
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
            cls.server_started = True
            cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}/"
            cls.chromium = chromium
            cls.results = cls.run_batch(cls.RUNS)
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def run_batch(cls, runs: dict) -> dict:
        batch = {}
        try:
            for name, (mode, suffix) in runs.items():
                p = cls.launch(cls.chromium, name, mode, cls.base + suffix)
                cls.procs.append(p)
                batch[name] = p
            return {name: (p.communicate(timeout=60), p.returncode) for name, p in batch.items()}
        finally:
            reap(list(batch.values()))

    @classmethod
    def launch(cls, chromium, name, mode, url):
        work = cls.tmp / name
        work.mkdir()
        args = browser_args(chromium, work, mode, url)
        env = {**os.environ, "HOME": str(work)}
        return subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)

    @classmethod
    def tearDownClass(cls):
        reap(getattr(cls, "procs", []))
        cls.procs = []
        server = getattr(cls, "server", None)
        if server:
            if getattr(cls, "server_started", False):
                server.shutdown()
            server.server_close()
            cls.server = None
            cls.server_started = False
        if getattr(cls, "tmp", None):
            shutil.rmtree(cls.tmp, ignore_errors=True)

    def dom(self, name, results=None) -> Elements:
        (stdout, stderr), code = (results or self.results)[name]
        self.assertEqual(code, 0, clip_stderr(stderr))
        self.assertIn("</html>", stdout, clip_stderr(stderr))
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

    def test_playback_sets_variant_and_state_before_drawing_and_filters_view(self):
        page = self.dom("variant_state")
        root = next(e for e in page.elements if "data-ann-variant" in e)
        self.assertEqual((root["data-ann-variant"], root["data-ann-state"]), ("b", "dense"))
        self.assertEqual([e for e in page.elements if "data-ann-error" in e], [])
        boxes = self.boxes(page)
        self.assertEqual(sorted(boxes), ["n1"], "notes from other variants/states are hidden during playback")
        # v=b makes header 120px + 1px border = 121px; state=dense gives .filters margin-top 40px -> top = 161px.
        self.assertEqual(style_px(boxes["n1"])["top"], 161.0)

    def test_raw_note_list_with_rev_is_accepted(self):
        page = self.dom("raw_list")
        self.assertEqual([e for e in page.elements if "data-ann-error" in e], [])
        self.assertEqual(sorted(self.boxes(page)), ["n1"])

    def test_malformed_and_stale_payloads_reject_before_drawing(self):
        expected = {
            "garbage": "payload rejected",
            "not_json": "payload rejected",
            "empty_rev": "payload rejected",
            "raw_no_rev": "payload rejected",
            "stale": "ann-rev r1, page ann-rev r2",
            "raw_stale": "ann-rev r1, page ann-rev r2",
            "focus_mismatch": "belongs to v=b, state=dense",
        }
        for name, phrase in expected.items():
            with self.subTest(case=name):
                page = self.dom(name)
                self.assertEqual([e.get("data-ann-error") for e in page.elements if "data-ann-error" in e], ["1"])
                self.assertIn(phrase, "".join(page.text))
                self.assertEqual(self.boxes(page), {}, "rejected or stale payloads must not draw boxes")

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
        export_btn = next(e for e in page.elements if e.get("data-act") == "export")
        self.assertIn("disabled", export_btn, "Export is disabled when there are 0 notes")
        pressed = [e for e in page.elements if e.get("aria-pressed") == "true"]
        self.assertEqual(len(pressed), 2, "exactly the current variant and state chips are pressed")

    def test_annotate_mode_intercepts_clicks_handles_cancel_and_roundtrips_export(self):
        page = self.dom("drive")
        result = json.loads(next(t for t in page.text if t.startswith('{"pageClicks"')))
        self.assertTrue(result["exportDisabledWhenEmpty"], "Export starts disabled with 0 notes")
        self.assertEqual(result["pageClicks"], 1, "the page never sees a click while annotating, and does after")
        self.assertEqual(result["focused"], [True, True, True, True, True], "the note textarea has focus as soon as it opens")
        self.assertFalse(result["popoverAfterEscape"], "Escape cancels")
        self.assertTrue(result["previewDuringDrag"])
        self.assertFalse(result["popoverAfterWrongPointer"], "foreign pointerId cannot finish an active drag")
        self.assertFalse(result["previewAfterCancel"], "pointercancel removes the drag preview")
        self.assertFalse(result["popoverAfterCancel"], "pointerup after pointercancel does not open a popover")
        self.assertFalse(result["previewAfterToggleOff"], "turning Annotate off removes the drag preview")
        self.assertFalse(result["popoverAfterToggleOff"], "pointerup after turning Annotate off does not open a popover")
        self.assertEqual(result["boxesOnA"], ["n1", "n2", "n3", "n4", "n5"])
        self.assertEqual(result["boxesOnB"], [], "switching variant hides notes belonging to variant a")
        notes = result["stored"]
        self.assertEqual([(n["id"], n["anchor"], n["regionId"], n["comment"]) for n in notes], [
            ("n1", "data-ann", "filters", "Más aire, por favor"),
            ("n2", "css-path", None, "css path"),
            ("n3", "region", None, "región"),
            ("n4", "css-path", None, "custom tag"),
            ("n5", "data-ann", "pinned", "fijo al hacer scroll")])
        self.assertEqual(notes[0]["selector"], '[data-ann="filters"]')
        self.assertEqual(notes[0]["bbox"], {"x": 0, "y": 0, "w": 1280, "h": 240})
        self.assertEqual(notes[1]["selector"], "body > section:nth-of-type(2) > p > em")
        self.assertEqual(notes[2]["bbox"], {"x": 100, "y": 300, "w": 200, "h": 80})
        self.assertIsNone(notes[2]["selector"])
        self.assertIn(r"x-tag\.dot", notes[3]["selector"], "custom element tag name with dot is CSS-escaped")
        self.assertTrue(result["dotMatches"], "escaped custom-element selector resolves back to the clicked node")
        self.assertEqual((notes[4]["scrollX"], notes[4]["scrollY"]), (250, 900))
        self.assertEqual(notes[4]["bbox"], {"x": 1150, "y": 900, "w": 200, "h": 40})
        for n in notes:
            with self.subTest(note=n["id"]):
                self.assertEqual((n["rev"], n["v"], n["viewport"]["w"]), ("r9", "a", 1280))
                self.assertLessEqual(len(n["textSnippet"]), 60)
        self.assertEqual((result["variant"], result["search"]), ("b", "?v=b"), "key 2 switches to the second variant in the URL")
        self.assertEqual(result["changes"], [{"v": "b", "state": ""}])

        # Round-trip the actual Export output (#ann=<base64url>) back through headless Chromium playback.
        match = re.search(r"Playback:\s*#ann=([A-Za-z0-9_-]+)", result["exported"])
        self.assertIsNotNone(match, "Export modal emits a Playback #ann= hash")
        exported_hash = match.group(1)
        roundtrip = self.run_batch({
            "rt_utf8": ("dump", f"drive.html?v=a#ann={exported_hash}&focus=n1"),
            "rt_fixed": ("dump", f"drive.html?v=a#ann={exported_hash}&focus=n5"),
        })
        utf8_data = json.loads(next(t for t in self.dom("rt_utf8", roundtrip).text if t.startswith('{"playback"')))
        self.assertEqual(utf8_data["errors"], [])
        self.assertEqual(sorted(utf8_data["boxes"]), ["n1", "n2", "n3", "n4", "n5"])
        self.assertEqual(utf8_data["boxes"]["n1"]["focus"], "1")
        self.assertIn("#1 Más aire, por favor", utf8_data["boxes"]["n1"]["text"])

        fixed_data = json.loads(next(t for t in self.dom("rt_fixed", roundtrip).text if t.startswith('{"playback"')))
        self.assertEqual(fixed_data["errors"], [])
        self.assertEqual((fixed_data["scrollX"], fixed_data["scrollY"]), (250, 900), "playback replays captured scrollX and scrollY")
        self.assertEqual(fixed_data["boxes"]["n5"]["rect"], fixed_data["pinnedRect"],
                         "fixed header box aligns with the fixed header at the replayed scroll offset")

    def test_screenshot_is_a_2x_png_with_focus_overlay(self):
        (_, stderr), code = self.results["png"]
        self.assertEqual(code, 0, clip_stderr(stderr))
        data = (self.tmp / "png" / "shot.png").read_bytes()
        width, height, bpp, rows = decode_png_rows(data, max_rows=260)
        self.assertEqual((width, height), (2560, 1600), "--force-device-scale-factor=2 doubles the 1280x800 window")
        error_red = 0
        for y in range(40):
            row = rows[y]
            for x in range(0, width, 4):
                r, g, b = row[x * bpp], row[x * bpp + 1], row[x * bpp + 2]
                if 160 <= r <= 192 and g <= 16 and 16 <= b <= 48:
                    error_red += 1
        self.assertEqual(error_red, 0, "screenshot must not contain the #b00020 error banner")
        # n1 is at doc (24, 80, 400, 36); scrolled to y=20 -> viewport y=60..96 -> 2x pixels x=48..848, y=72..200.
        focus_yellow = 0
        for y in range(60, 220):
            row = rows[y]
            for x in range(32, 870):
                r, g, b = row[x * bpp], row[x * bpp + 1], row[x * bpp + 2]
                if r >= 240 and 195 <= g <= 225 and b <= 25:
                    focus_yellow += 1
        self.assertGreater(focus_yellow, 500, "screenshot must render the #ffd400 focus outline and badge on n1")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    unittest.main()
