# ruff: noqa: E501
"""Record a 45-second 1280x720 H.264 MP4 demo video of the live ECOllateral web explorer.

Serves ``src/web/`` locally, drives real interactive UI actions via Playwright + Chrome,
burns crisp presenter captions onto frames, and writes:
  - ``docs/a4/demo/ecollateral-demo.mp4`` (and ``output/ecollateral-demo.mp4``)
  - ``docs/a4/demo/demo-poster.png`` (thumbnail for the PowerPoint slide)
"""

from __future__ import annotations

import functools
import http.server
import io
import shutil
import threading
import time
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = PROJECT_ROOT / "src" / "web"
DEMO_DIR = PROJECT_ROOT / "docs" / "a4" / "demo"
OUTPUT_MP4 = DEMO_DIR / "ecollateral-demo.mp4"
OUTPUT_POSTER = DEMO_DIR / "demo-poster.png"
CHROME_PATH = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

WIDTH = 1280
HEIGHT = 720
FPS = 12  # Smooth UI capture with compact MP4 size for PowerPoint embedding


def _start_static_server(directory: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

    handler = functools.partial(QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


FONT_BADGE = _load_font(13, bold=True)
FONT_CAPTION = _load_font(19, bold=False)


def _overlay_caption(img: Image.Image, step_label: str, caption: str) -> np.ndarray:
    """Draw a clean semi-transparent caption bar at the bottom of the 1280x720 frame."""
    canvas = img.convert("RGBA")
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    bar_h = 54
    y0 = HEIGHT - bar_h
    draw.rectangle([(0, y0), (WIDTH, HEIGHT)], fill=(15, 23, 42, 232))
    draw.rectangle([(0, y0), (WIDTH, y0 + 3)], fill=(15, 118, 110, 255))

    # Step badge pill with generous horizontal padding
    pill_w = 178
    draw.rounded_rectangle(
        [(16, y0 + 12), (16 + pill_w, y0 + 42)],
        radius=6,
        fill=(15, 118, 110, 255),
    )
    draw.text(
        (16 + pill_w / 2, y0 + 27),
        step_label,
        fill=(255, 255, 255, 255),
        font=FONT_BADGE,
        anchor="mm",
    )
    draw.text((210, y0 + 27), caption, fill=(241, 245, 249, 255), font=FONT_CAPTION, anchor="lm")

    composed = Image.alpha_composite(canvas, overlay).convert("RGB")
    return np.asarray(composed, dtype=np.uint8)


def _capture_png(page) -> Image.Image:
    raw = page.screenshot(type="png")
    return Image.open(io.BytesIO(raw)).convert("RGB")


def _append_hold(
    frames: list[np.ndarray], img: Image.Image, step: str, caption: str, seconds: float
) -> None:
    arr = _overlay_caption(img, step, caption)
    count = max(1, int(round(seconds * FPS)))
    frames.extend([arr] * count)


def _append_transition(
    frames: list[np.ndarray],
    img_a: Image.Image,
    img_b: Image.Image,
    step: str,
    caption: str,
    seconds: float = 0.35,
) -> None:
    arr_a = _overlay_caption(img_a, step, caption).astype(np.float32)
    arr_b = _overlay_caption(img_b, step, caption).astype(np.float32)
    n = max(2, int(round(seconds * FPS)))
    for i in range(1, n + 1):
        alpha = i / n
        blended = ((1.0 - alpha) * arr_a + alpha * arr_b).astype(np.uint8)
        frames.append(blended)


def _scroll_panel(page, y_px: int) -> None:
    page.evaluate(
        f"window.scrollTo({{top: {y_px}, behavior: 'instant'}}); "
        f"const p = document.querySelector('.panel'); if (p) p.scrollTop = {y_px};"
    )
    time.sleep(0.25)


def main() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    server, port = _start_static_server(WEB_DIR)
    url = f"http://127.0.0.1:{port}/index.html"
    frames: list[np.ndarray] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=str(CHROME_PATH),
                headless=True,
                args=["--disable-gpu", "--no-sandbox"],
            )
            context = browser.new_context(
                viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1
            )
            page = context.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)
            # Wait for Leaflet tiles to settle
            page.wait_for_timeout(2500)

            # Scene 1 (6.0s): Default Northern Virginia 40 MW Tower July + 2019-2030 Trend
            img1 = _capture_png(page)
            img1.save(OUTPUT_POSTER)
            _append_hold(
                frames,
                img1,
                "1. SIX U.S. HUBS",
                "Observed 2024-2026 USGS/NOAA hubs: 40 MW Cooling Tower in N. Virginia (July) = 0.422 MGD",
                5.5,
            )

            # Scene 2 (6.5s): Switch to 2023 Backtest tab
            page.click('button[data-tab="backtest"]')
            page.wait_for_timeout(450)
            img2 = _capture_png(page)
            _append_transition(
                frames,
                img1,
                img2,
                "2. 2023 BACKTEST",
                "Held-out 2023 ACM e-Energy WUE validation: AI prediction vs. unseen monthly ground truth",
            )
            _append_hold(
                frames,
                img2,
                "2. 2023 BACKTEST",
                "Held-out 2023 ACM e-Energy WUE validation: AI prediction vs. unseen monthly ground truth",
                6.0,
            )

            # Scene 3 (7.0s): Scale capacity 40 -> 60 -> 100 MW & toggle Direct Evaporative
            prev = img2
            for idx, mw_lbl in ((3, "60 MW"), (4, "80 MW"), (5, "100 MW")):
                page.eval_on_selector(
                    "#mw-slider",
                    f"(el) => {{ el.value = '{idx}'; el.dispatchEvent(new Event('input')); }}",
                )
                page.wait_for_timeout(300)
                cur = _capture_png(page)
                _append_hold(
                    frames,
                    cur,
                    "3. SCALING LOAD",
                    f"Interactive scenario controls: scaling IT load to {mw_lbl} updates map, intervals & ceiling",
                    1.1,
                )
                prev = cur

            page.click('button[data-cooling="direct_evaporative"]')
            page.wait_for_timeout(400)
            img3 = _capture_png(page)
            _append_transition(
                frames,
                prev,
                img3,
                "3. COOLING TECH",
                "Switching to Direct Evaporative (XGBoost) updates cooling comparison & physical limit",
            )
            _append_hold(
                frames,
                img3,
                "3. COOLING TECH",
                "Switching to Direct Evaporative (XGBoost) updates cooling comparison & physical limit",
                3.3,
            )

            # Scene 4 (7.5s): Switch to Phoenix Metro (15060106) and scroll to verbatim AZ statute
            # Find the circleMarker SVG path closest to Phoenix (southwest-most marker)
            page.evaluate(
                """() => {
                    const paths = Array.from(document.querySelectorAll('path.leaflet-interactive'));
                    // Sort by x (leftmost/west) then y (bottommost/south): Phoenix is bottom-left among markers
                    let best = null, bestScore = -1e9;
                    for (const el of paths) {
                        const r = el.getBoundingClientRect();
                        const score = r.top * 1.4 - r.left;
                        if (score > bestScore) { bestScore = score; best = el; }
                    }
                    if (best) best.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
                }"""
            )
            page.wait_for_timeout(500)
            img4a = _capture_png(page)
            _append_transition(
                frames,
                img3,
                img4a,
                "4. PHOENIX HUB",
                "Selecting Phoenix Metro (HUC 15060106, 100 MW Direct Evap) updates watershed & forecast",
            )
            _append_hold(
                frames,
                img4a,
                "4. PHOENIX HUB",
                "Selecting Phoenix Metro (HUC 15060106, 100 MW Direct Evap) updates watershed & forecast",
                2.8,
            )

            _scroll_panel(page, 420)
            img4b = _capture_png(page)
            _append_transition(
                frames,
                img4a,
                img4b,
                "4. PERMIT GROUNDING",
                "Deterministic HUC8 filtering retrieves verbatim Arizona A.R.S. § 45-632 (0 legal guessing)",
            )
            _append_hold(
                frames,
                img4b,
                "4. PERMIT GROUNDING",
                "Deterministic HUC8 filtering retrieves verbatim Arizona A.R.S. § 45-632 (0 legal guessing)",
                4.2,
            )

            # Scene 5 (5.5s): Out-of-radius (>50 km) refusal guardrail on map click
            _scroll_panel(page, 0)
            map_box = page.locator("#map").bounding_box()
            assert map_box is not None
            # Click open Pacific Ocean / mountain area far from all 6 hubs
            page.mouse.click(
                map_box["x"] + map_box["width"] * 0.25, map_box["y"] + map_box["height"] * 0.50
            )
            page.wait_for_timeout(450)
            img5 = _capture_png(page)
            _append_transition(
                frames,
                img4b,
                img5,
                "5. GEO GUARDRAIL",
                "Clicking >50 km from any USGS gauge triggers an explicit refusal banner (no silent guessing)",
            )
            _append_hold(
                frames,
                img5,
                "5. GEO GUARDRAIL",
                "Clicking >50 km from any USGS gauge triggers an explicit refusal banner (no silent guessing)",
                5.0,
            )

            # Scene 6 (6.5s): Northern Virginia, 40 MW Tower, January, Future '19-'30 cold-snap cliff!
            page.evaluate(
                """() => {
                    const paths = Array.from(document.querySelectorAll('path.leaflet-interactive'));
                    // Rightmost marker is Northern Virginia (east coast)
                    let best = null, bestX = -1e9;
                    for (const el of paths) {
                        const r = el.getBoundingClientRect();
                        if (r.left > bestX) { bestX = r.left; best = el; }
                    }
                    if (best) best.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
                }"""
            )
            page.wait_for_timeout(300)
            page.click('button[data-cooling="cooling_tower"]')
            page.eval_on_selector(
                "#mw-slider",
                "(el) => { el.value = '2'; el.dispatchEvent(new Event('input')); }",
            )
            page.select_option("#month-select", "1")
            page.click('button[data-tab="future"]')
            page.wait_for_timeout(450)
            img6 = _capture_png(page)
            _append_transition(
                frames,
                img5,
                img6,
                "6. FREEZING CLIFF",
                "N. Virginia Jan (40 MW): 2025/2026 observed cold snaps drop to 0 MGD below T_wb < 0°C cliff",
            )
            _append_hold(
                frames,
                img6,
                "6. FREEZING CLIFF",
                "N. Virginia Jan (40 MW): 2025/2026 observed cold snaps drop to 0 MGD below T_wb < 0°C cliff",
                6.0,
            )

            # Scene 7 (6.0s): Open Model details & warnings accordion showing dual provenance & benchmark
            page.click("#details-toggle")
            page.wait_for_timeout(300)
            _scroll_panel(page, 900)
            img7 = _capture_png(page)
            _append_transition(
                frames,
                img6,
                img7,
                "7. PROVENANCE & CI",
                "Explicit dual provenance (observed weather vs. synthetic WUE) + RF/XGBoost benchmark table",
            )
            _append_hold(
                frames,
                img7,
                "7. PROVENANCE & CI",
                "Explicit dual provenance (observed weather vs. synthetic WUE) + RF/XGBoost benchmark table",
                5.5,
            )

            browser.close()
    finally:
        server.shutdown()

    duration_s = len(frames) / FPS
    print(f"Encoding {len(frames)} frames ({duration_s:.1f}s @ {FPS} fps) to {OUTPUT_MP4}...")
    with imageio.get_writer(
        OUTPUT_MP4,
        fps=FPS,
        codec="libx264",
        quality=None,
        ffmpeg_params=["-pix_fmt", "yuv420p", "-crf", "23", "-movflags", "+faststart"],
    ) as writer:
        for frame in frames:
            writer.append_data(frame)

    out_copy = PROJECT_ROOT / "output" / "ecollateral-demo.mp4"
    out_copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(OUTPUT_MP4, out_copy)
    size_mb = OUTPUT_MP4.stat().st_size / (1024 * 1024)
    print(
        f"Done! Saved {OUTPUT_MP4} ({size_mb:.2f} MB, {duration_s:.1f}s) and poster {OUTPUT_POSTER}"
    )


if __name__ == "__main__":
    main()
