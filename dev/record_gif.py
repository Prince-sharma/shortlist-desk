"""Developer script: record the README GIF and landing-page screenshots from the --demo project.

  LLM_API_KEY=... python dev/record_gif.py --base-url ... --model ... [--key-header ...] [--extra-body '{...}']

Needs Playwright + Google Chrome (uses channel="chrome"). Writes docs/assets/demo.gif and docs/assets/*.png.
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "docs" / "assets"
SLUG = "demo-senior-product-manager"
W, H = 1280, 800
OUT_W = 1200
FONT = "/System/Library/Fonts/SFNS.ttf"
ACCENT = (61, 75, 214)


def font(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except OSError:
        return ImageFont.load_default()


def captioned(png: pathlib.Path, step: str, text: str) -> Image.Image:
    im = Image.open(png).convert("RGB").resize((OUT_W, round(OUT_W * H / W)), Image.LANCZOS)
    band = 64
    out = Image.new("RGB", (im.width, im.height + band), (28, 28, 26))
    out.paste(im, (0, band))
    d = ImageDraw.Draw(out)
    x = 24
    if step:
        d.rounded_rectangle((x, 17, x + 34, 47), 8, fill=ACCENT)
        d.text((x + 17, 32), step, font=font(19), fill="white", anchor="mm")
        x += 50
    d.text((x, 32), text, font=font(23), fill="white", anchor="lm")
    return out


def card(title: str, sub: str, code: str = "") -> Image.Image:
    im = Image.new("RGB", (OUT_W, round(OUT_W * H / W) + 64), (244, 243, 239))
    d = ImageDraw.Draw(im)
    cx, cy = im.width // 2, im.height // 2
    d.text((cx, cy - 70), title, font=font(54), fill=(28, 28, 26), anchor="mm")
    d.text((cx, cy - 8), sub, font=font(26), fill=(74, 74, 70), anchor="mm")
    if code:
        f = ImageFont.truetype("/System/Library/Fonts/SFNSMono.ttf", 20)
        tw = d.textlength(code, font=f)
        d.rounded_rectangle((cx - tw / 2 - 18, cy + 40, cx + tw / 2 + 18, cy + 86), 10, fill=(28, 28, 26))
        d.text((cx, cy + 63), code, font=f, fill=(236, 235, 230), anchor="mm")
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--key-header", default="Authorization")
    ap.add_argument("--extra-body", default="{}")
    a = ap.parse_args()
    ASSETS.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp())
    ws, shots = tmp / "ws", tmp / "shots"
    ws.mkdir()
    shots.mkdir()
    (ws / "settings.json").write_text(json.dumps({"llm": {"preset": "custom", "base_url": a.base_url, "model": a.model,
                                                          "key_header": a.key_header, "extra_body": json.loads(a.extra_body)}, "concurrency": 4}))
    import socket
    with socket.socket() as so:
        so.bind(("127.0.0.1", 0))
        port = so.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "shortlist_desk", "--demo", "--no-browser", "--port", str(port), "--workspace", str(ws)],
                           env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    base = f"http://127.0.0.1:{port}"
    frames = []  # (Image, ms)
    n = [0]

    def snap(page, step, text, ms, still=None):
        n[0] += 1
        p = shots / f"{n[0]:03d}.png"
        page.screenshot(path=str(p))
        frames.append((captioned(p, step, text), ms))
        if still:
            im = Image.open(p).convert("RGB")
            im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS).save(ASSETS / f"{still}.jpg", quality=84, optimize=True, progressive=True)

    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="chrome", headless=True)
            page = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2).new_page()
            page.goto(base + "/#/")
            page.evaluate("localStorage.setItem('sd_who', JSON.stringify('Priya'))")

            # 1 · criteria -> rubric
            page.goto(base + f"/#/p/{SLUG}/setup")
            page.wait_for_selector("#crit")
            crit = page.input_value("#crit")
            page.fill("#crit", "")
            lines = crit.split("\n")
            for i in range(len(lines)):
                page.fill("#crit", "\n".join(lines[: i + 1]))
                snap(page, "1", "Describe who you want, in plain language", 420 if i < len(lines) - 1 else 1600)
            page.evaluate("document.querySelector('table.rub').scrollIntoView({block:'start'}); window.scrollBy(0,-90)")
            time.sleep(0.3)
            snap(page, "1", "An LLM turns it into a weighted rubric you can edit", 3200, still="rubric")

            # 2 · review desk
            page.goto(base + f"/#/p/{SLUG}/review")
            page.wait_for_selector("#pages img")
            page.wait_for_load_state("networkidle")
            time.sleep(0.8)
            snap(page, "2", "Every resume is ranked and read against your rubric", 3200, still="review")
            page.evaluate("document.querySelector('#brief').scrollTo({top: 330})")
            time.sleep(0.4)
            snap(page, "2", "…with the evidence for each signal quoted from the resume", 3200, still="evidence")

            # 3 · advance
            page.click("#paper")
            page.keyboard.press("y")
            page.wait_for_selector("#toast.show")
            time.sleep(0.35)
            snap(page, "3", "Y advances them to your next stage in Ashby, and the next resume opens", 3400, still="advance")

            # 4 · reject with a note
            page.keyboard.press("n")
            page.wait_for_selector("#composer:not(.hide)")
            note = "Reviewed. Strong PM, but AI work so far is one assistant feature. Better fit for the Payments PM opening; flagging there."
            for k in (28, 60, len(note)):
                page.fill("#note", note[:k])
                snap(page, "4", "N rejects with a comment that is added to their Ashby notes, verbatim", 450 if k < len(note) else 2600)
            page.keyboard.press("Meta+Enter")
            page.wait_for_selector("#toast.show")
            time.sleep(0.35)
            snap(page, "4", "N rejects with a comment that is added to their Ashby notes, verbatim", 2200, still="reject")

            # 5 · natural-language find
            page.goto(base + f"/#/p/{SLUG}/find")
            page.wait_for_selector("#q")
            q = "ex-consultants who have shipped AI products, ideally from a tier-1 college"
            for k in (18, 44, len(q)):
                page.fill("#q", q[:k])
                snap(page, "5", "Ask for anyone in plain language", 380 if k < len(q) else 900)
            page.keyboard.press("Enter")
            page.wait_for_selector("#results .resh", timeout=120000)
            time.sleep(0.6)
            snap(page, "5", "One LLM call becomes editable filters over the signals already extracted", 4200, still="find")
            page.click("#rv")
            page.wait_for_selector("#pages img")
            page.wait_for_load_state("networkidle")
            time.sleep(0.6)
            snap(page, "5", "…then review just those people, with your query's criteria highlighted", 3000)

            # 6 · injection flag
            page.evaluate("document.querySelector('#qreset')?.click()")
            time.sleep(0.5)
            page.evaluate("[...document.querySelectorAll('.qi')].find(e=>e.textContent.includes('Kabir')).click()")
            page.wait_for_selector("#pages img")
            page.wait_for_load_state("networkidle")
            time.sleep(0.6)
            snap(page, "6", "It flags resumes with hidden text that tries to game AI screeners", 3400, still="flag")
            b.close()
    finally:
        srv.terminate()
        srv.wait(5)

    start = card("Shortlist Desk", "Rank and review your Ashby applicants against criteria you describe in plain language")
    end = card("Shortlist Desk", "Local-first · bring your own LLM · you make every decision",
               "uvx --from git+https://github.com/Prince-sharma/shortlist-desk shortlist-desk --demo")
    seq = [(start, 2200)] + frames + [(end, 4200)]
    seq[0][0].save(ASSETS / "demo.gif", save_all=True, append_images=[f for f, _ in seq[1:]], duration=[d for _, d in seq],
                   loop=0, optimize=True)
    print(f"{len(seq)} frames -> {ASSETS / 'demo.gif'} ({(ASSETS / 'demo.gif').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
