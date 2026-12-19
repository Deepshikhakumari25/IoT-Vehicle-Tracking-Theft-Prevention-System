"""Compose labelled social/evidence assets from real captures.

All screenshots come from the running application
(frontend/scripts/capture-simulation-evidence.mjs); terminal evidence is
rendered verbatim from the logs produced by the actual simulator and broker.
No mock-ups, no fabricated data.
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "social-assets" / "simulation" / "raw"
EVIDENCE = ROOT / "social-assets" / "simulation" / "evidence"
OUT = ROOT / "social-assets" / "simulation"
LINKEDIN = ROOT / "social-assets" / "linkedin"
INSTAGRAM = ROOT / "social-assets" / "instagram"

BG = "#070d18"
PANEL = "#0b1424"
BORDER = "#213356"
BRAND = "#38e1c0"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
DIM = "#64748b"
AMBER = "#fbbf24"
ROSE = "#fb7185"

FONT_DIR = Path("C:/Windows/Fonts")


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


def mono(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return font("consolab.ttf" if bold else "consola.ttf", size)


def ui(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return font("segoeuib.ttf" if bold else "segoeui.ttf", size)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=fnt) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    fnt,
    x: int,
    y: int,
    max_width: int,
    fill: str,
    line_height: int | None = None,
) -> int:
    height = line_height or int(fnt.size * 1.35)
    for line in wrap_text(draw, text, fnt, max_width):
        draw.text((x, y), line, font=fnt, fill=fill)
        y += height
    return y


FOOTER_H = 84


def with_footer(image: Image.Image, caption: str) -> Image.Image:
    """Add an explicit SOFTWARE / VIRTUAL SIMULATION label band."""
    canvas = Image.new("RGB", (image.width, image.height + FOOTER_H), BG)
    canvas.paste(image, (0, 0))
    draw = ImageDraw.Draw(canvas)
    top = image.height
    draw.rectangle([0, top, canvas.width, top + 2], fill=BRAND)
    draw.text(
        (28, top + 12),
        "SOFTWARE / VIRTUAL SIMULATION",
        font=ui(18, bold=True),
        fill=BRAND,
    )
    draw.text((28, top + 42), caption, font=ui(16), fill=MUTED)
    return canvas


def save(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)
    print(f"wrote {path.relative_to(ROOT)} ({image.width}x{image.height})")


# ---------------------------------------------------------------------------
# Terminal evidence (verbatim output)
# ---------------------------------------------------------------------------
def read_log(path: Path) -> str:
    """Decode logs written by either PowerShell (UTF-16) or Python (UTF-8)."""
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig")
    return data.decode("utf-8", errors="replace")


def render_terminal(
    log_path: Path,
    title: str,
    command: str,
    out_path: Path,
    caption: str,
    width: int = 1500,
) -> None:
    raw_lines = read_log(log_path).splitlines()
    lines: list[str] = []
    for raw in raw_lines:
        raw = ANSI_ESCAPE.sub("", raw).replace("\ufeff", "").replace("\r", "")
        raw = "".join(char for char in raw if char == "\t" or char.isprintable())
        if not raw.strip():
            continue
        wrapped = textwrap.wrap(raw.rstrip(), width=132) or [""]
        lines.extend(wrapped)
    lines = lines[:48]

    line_height = 30
    header = 138
    height = header + line_height * len(lines) + 30
    image = Image.new("RGB", (width, height), PANEL)
    draw = ImageDraw.Draw(image)

    draw.rectangle([0, 0, width, 62], fill="#111d33")
    for index, colour in enumerate([ROSE, AMBER, "#34d399"]):
        draw.ellipse([24 + index * 26, 22, 38 + index * 26, 36], fill=colour)
    draw.text((122, 17), title, font=mono(20, bold=True), fill=TEXT)
    draw.text((28, 80), command, font=mono(17), fill=BRAND)
    draw.line([28, 116, width - 28, 116], fill=BORDER)

    y = header
    for line in lines:
        colour = TEXT
        if line.startswith("t="):
            colour = "#a7f3d0"
        elif line.startswith("vehicle/"):
            colour = "#7dd3fc"
        elif line.startswith("["):
            colour = MUTED
        draw.text((28, y), line, font=mono(20), fill=colour)
        y += line_height

    save(with_footer(image, caption), out_path)


# ---------------------------------------------------------------------------
# UI evidence
# ---------------------------------------------------------------------------
def labelled_screenshot(raw_name: str, out_name: str, caption: str) -> None:
    image = Image.open(RAW / f"{raw_name}.png").convert("RGB")
    save(with_footer(image, caption), OUT / out_name)


def composite_pair(
    left: tuple[str, str],
    right: tuple[str, str],
    out_name: str,
    caption: str,
    crop_height: int | None = None,
    scale: float = 1.0,
) -> None:
    panels = []
    for raw_name, label in (left, right):
        image = Image.open(RAW / f"{raw_name}.png").convert("RGB")
        if crop_height is not None:
            image = image.crop((0, 0, image.width, min(image.height, crop_height)))
        if scale != 1.0:
            image = image.resize(
                (int(image.width * scale), int(image.height * scale)),
                Image.Resampling.LANCZOS,
            )
        panels.append((image, label))

    gap = 24
    label_h = 46
    width = sum(panel.width for panel, _ in panels) + gap * (len(panels) + 1)
    height = max(panel.height for panel, _ in panels) + label_h + gap * 2
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)

    x = gap
    for panel, label in panels:
        draw.rectangle([x, gap, x + panel.width, gap + label_h - 10], fill=PANEL)
        draw.text((x + 14, gap + 8), label, font=ui(18, bold=True), fill=BRAND)
        canvas.paste(panel, (x, gap + label_h))
        x += panel.width + gap

    save(with_footer(canvas, caption), OUT / out_name)


# ---------------------------------------------------------------------------
# Promotional designs
# ---------------------------------------------------------------------------
def badge(draw: ImageDraw.ImageDraw, x: int, y: int, text: str) -> None:
    fnt = ui(15, bold=True)
    width = int(draw.textlength(text, font=fnt)) + 28
    draw.rounded_rectangle([x, y, x + width, y + 34], radius=17, outline=AMBER, width=1)
    draw.text((x + 14, y + 8), text, font=fnt, fill=AMBER)


def linkedin_design(
    raw_name: str,
    title: str,
    subtitle: str,
    out_name: str,
) -> None:
    width, height = 1200, 627
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, 8, height], fill=BRAND)

    draw.text((56, 54), "FLEETGUARD", font=ui(22, bold=True), fill=BRAND)
    y = draw_wrapped(draw, title, ui(42, bold=True), 56, 112, 520, TEXT, line_height=52)
    draw_wrapped(draw, subtitle, ui(20), 56, y + 18, 500, MUTED, line_height=30)
    badge(draw, 56, 468, "SOFTWARE SIMULATION")
    draw.text(
        (56, 528),
        "FastAPI · MQTT · React · PostgreSQL",
        font=ui(16),
        fill=DIM,
    )
    draw.text(
        (56, 556),
        "No physical hardware or real vehicle involved.",
        font=ui(15),
        fill=DIM,
    )

    shot = Image.open(RAW / f"{raw_name}.png").convert("RGB")
    shot = ImageOps.fit(shot, (540, 420), method=Image.Resampling.LANCZOS)
    frame_x, frame_y = 620, 104
    draw.rectangle(
        [frame_x - 3, frame_y - 3, frame_x + 543, frame_y + 423], fill=BORDER
    )
    image.paste(shot, (frame_x, frame_y))
    save(image, LINKEDIN / out_name)


def instagram_design(
    raw_name: str,
    title: str,
    subtitle: str,
    out_name: str,
) -> None:
    size = 1080
    image = Image.new("RGB", (size, size), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, size, 8], fill=BRAND)

    draw.text((64, 54), "FLEETGUARD", font=ui(24, bold=True), fill=BRAND)
    y = draw_wrapped(draw, title, ui(46, bold=True), 64, 108, 900, TEXT, line_height=56)
    draw_wrapped(draw, subtitle, ui(21), 64, y + 10, 900, MUTED, line_height=30)

    shot = Image.open(RAW / f"{raw_name}.png").convert("RGB")
    shot = ImageOps.fit(shot, (952, 540), method=Image.Resampling.LANCZOS)
    frame_x, frame_y = 64, 300
    draw.rectangle(
        [frame_x - 3, frame_y - 3, frame_x + 955, frame_y + 543], fill=BORDER
    )
    image.paste(shot, (frame_x, frame_y))

    badge(draw, 64, 886, "SOFTWARE SIMULATION")
    draw.text((64, 944), "Virtual GPS · MQTT · Geofencing · Theft detection", font=ui(19), fill=MUTED)
    draw.text((64, 992), "No physical hardware or real vehicle involved.", font=ui(16), fill=DIM)
    save(image, INSTAGRAM / out_name)


def main() -> None:
    # 01 / 04 - verbatim terminal evidence
    render_terminal(
        EVIDENCE / "01-simulator-output.log",
        "Virtual vehicle simulator - VEH-001 (terminal output)",
        "python simulator/run_simulator.py --vehicle-id VEH-001 --route sf-embarcadero --speed 45",
        OUT / "01-virtual-vehicle-running.png",
        "Real simulator process moving a virtual vehicle and printing GPS coordinates",
    )
    render_terminal(
        EVIDENCE / "04-mqtt-telemetry.log",
        "Mosquitto broker - live telemetry (mosquitto_sub)",
        "mosquitto_sub -h localhost -u vtp -t 'vehicle/+/telemetry' -v   # authenticated",
        OUT / "04-mqtt-telemetry-stream.png",
        "Real MQTT messages received from the local authenticated Mosquitto broker",
    )

    # 02 / 03 - direct dashboard captures
    labelled_screenshot(
        "02-live-gps",
        "02-live-gps-coordinates.png",
        "Dashboard live map with GPS coordinates, speed, heading and geofence overlay",
    )
    labelled_screenshot(
        "03-multi-vehicle",
        "03-multiple-vehicles-simulation.png",
        "Three virtual vehicles running concurrently on different routes",
    )

    # 05 / 06 - alert evidence
    labelled_screenshot(
        "05-geofence",
        "05-geofence-violation-simulation.png",
        "Genuine geofence-exit alert generated after the virtual vehicle left the 200 m fence",
    )
    labelled_screenshot(
        "06-theft",
        "06-theft-detection-scenario.png",
        "Theft scenario detected: movement while locked + ignition tamper (critical)",
    )

    # 07 - lock / unlock composite
    composite_pair(
        ("07-lock", "LOCK command applied"),
        ("07-unlock", "UNLOCK command applied"),
        "07-vehicle-lock-unlock-simulation.png",
        "Simulated LOCK/UNLOCK only changes the virtual vehicle state - no immobilizer exists",
    )

    # 08 - GPS disconnection and recovery
    composite_pair(
        ("08-gps-lost", "GPS lost (gps_loss scenario)"),
        ("08-gps-restored", "GPS recovered (gps_restore)"),
        "08-gps-disconnection-scenario.png",
        "GPS disconnection and recovery on the second virtual vehicle",
        crop_height=600,
    )

    # Promotional designs built from the same real captures.
    linkedin_design(
        "02-live-gps",
        "See every vehicle. Catch every anomaly.",
        "A fully simulated IoT vehicle tracking & theft prevention platform - live map, geofencing, theft detection and MQTT telemetry.",
        "linkedin-01-live-tracking.png",
    )
    linkedin_design(
        "06-theft",
        "Theft detection, simulated end-to-end.",
        "Movement while locked, ignition tampering, GPS loss and geofence exits raise severity-based alerts in real time.",
        "linkedin-02-theft-detection.png",
    )
    instagram_design(
        "03-multi-vehicle",
        "Multi-vehicle simulation.",
        "Three virtual vehicles. One MQTT pipeline. Live detection.",
        "instagram-01-multi-vehicle.png",
    )
    instagram_design(
        "05-geofence",
        "Geofence violations, caught live.",
        "Haversine geofencing with hysteresis, cooldowns and real alerts.",
        "instagram-02-geofence-alerts.png",
    )


if __name__ == "__main__":
    main()
