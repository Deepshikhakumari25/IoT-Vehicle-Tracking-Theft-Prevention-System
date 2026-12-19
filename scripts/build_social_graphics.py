"""Build the complete LinkedIn (7) and Instagram (5) social-media set.

Every graphic embeds genuine captures from social-assets/simulation/ (the
simulation evidence itself was produced by the running application). Styling
is navy/blue/cyan; all graphics carry a SOFTWARE / VIRTUAL SIMULATION label.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / "social-assets" / "simulation"
LINKEDIN = ROOT / "social-assets" / "linkedin"
INSTAGRAM = ROOT / "social-assets" / "instagram"

BG = "#070d18"
PANEL = "#0b1424"
BORDER = "#1e3a5f"
BRAND = "#38e1c0"
BLUE = "#38bdf8"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
DIM = "#64748b"
AMBER = "#fbbf24"
ROSE = "#fb7185"

FONT_DIR = Path("C:/Windows/Fonts")
SIM_FOOTER_H = 84
GITHUB = "github.com/Deepshikhakumari25/IoT-Vehicle-Tracking-Theft-Prevention-System"


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


def ui(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return font("segoeuib.ttf" if bold else "segoeui.ttf", size)


def mono(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return font("consolab.ttf" if bold else "consola.ttf", size)


def sim_image(name: str) -> Image.Image:
    """Load one of the 8 real simulation captures without its label band."""
    image = Image.open(SIM / name).convert("RGB")
    return image.crop((0, 0, image.width, image.height - SIM_FOOTER_H))


def new_canvas(width: int, height: int) -> Image.Image:
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 48):
        draw.line([x, 0, x, height], fill="#0c1626")
    for y in range(0, height, 48):
        draw.line([0, y, width, y], fill="#0c1626")
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse([width - 460, -260, width + 260, 420], fill=(56, 189, 248, 20))
    glow_draw.ellipse([-320, height - 420, 380, height + 200], fill=(20, 200, 166, 16))
    return Image.alpha_composite(image.convert("RGBA"), glow).convert("RGB")


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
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


def paragraph(
    draw: ImageDraw.ImageDraw,
    text: str,
    fnt,
    x: int,
    y: int,
    max_width: int,
    fill: str,
    line_gap: int = 1,
) -> int:
    line_h = int(fnt.size * (1.28 + 0.08 * line_gap))
    for line in wrap(draw, text, fnt, max_width):
        draw.text((x, y), line, font=fnt, fill=fill)
        y += line_h
    return y


def badge(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, size: int = 14) -> None:
    fnt = ui(size, bold=True)
    width = int(draw.textlength(text, font=fnt)) + 24
    draw.rounded_rectangle([x, y, x + width, y + size + 16], radius=(size + 16) // 2, outline=AMBER, width=1)
    draw.text((x + 12, y + 6), text, font=fnt, fill=AMBER)


def header(draw: ImageDraw.ImageDraw, width: int, margin: int) -> None:
    draw.text((margin, 26), "FLEETGUARD", font=ui(20, bold=True), fill=BRAND)
    brand_width = draw.textlength("FLEETGUARD", font=ui(20, bold=True))
    draw.text((margin + brand_width + 14, 32), "vehicle security", font=ui(12), fill=DIM)
    badge(draw, width - margin - 230, 22, "SOFTWARE SIMULATION")


def footer(draw: ImageDraw.ImageDraw, width: int, height: int, margin: int) -> None:
    draw.line([margin, height - 52, width - margin, height - 52], fill=BORDER)
    text = "SOFTWARE / VIRTUAL SIMULATION - no physical ESP32, GPS module or vehicle was tested."
    draw.text((margin, height - 38), text, font=ui(12), fill=DIM)
    tag = "FleetGuard - IoT Vehicle Tracking & Theft Prevention"
    tag_width = draw.textlength(tag, font=ui(12))
    draw.text((width - margin - tag_width, height - 38), tag, font=ui(12), fill=DIM)


def chips(draw: ImageDraw.ImageDraw, x: int, y: int, items: list[str], max_width: int) -> int:
    fnt = ui(14)
    cx, cy = x, y
    for item in items:
        text_w = draw.textlength(item, font=fnt)
        if cx + text_w + 28 > x + max_width:
            cx = x
            cy += 38
        draw.rounded_rectangle(
            [cx, cy, cx + text_w + 24, cy + 28], radius=14, fill="#111d33", outline=BORDER
        )
        draw.text((cx + 12, cy + 5), item, font=fnt, fill="#cbd5e1")
        cx += text_w + 32
    return cy + 36


def panel(
    canvas: Image.Image,
    image: Image.Image,
    box: tuple[int, int, int, int],
    caption: str | None = None,
    pad: int = 8,
) -> None:
    x, y, width, height = box
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [x, y, x + width, y + height], radius=14, fill=PANEL, outline=BORDER, width=1
    )
    caption_h = 28 if caption else 0
    available_w = width - pad * 2
    available_h = height - pad * 2 - caption_h
    fitted = ImageOps.contain(image, (available_w, available_h), Image.Resampling.LANCZOS)
    px = x + pad + (available_w - fitted.width) // 2
    py = y + pad + (available_h - fitted.height) // 2
    canvas.paste(fitted, (px, py))
    if caption:
        draw.text((x + 12, y + height - caption_h + 2), caption, font=ui(13), fill=MUTED)


def save(image: Image.Image, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    image.save(folder / name, optimize=True)
    print(f"wrote {folder.name}/{name} ({image.width}x{image.height})")


def bullets(draw: ImageDraw.ImageDraw, items: list[str], x: int, y: int, width: int) -> int:
    for item in items:
        draw.ellipse([x, y + 8, x + 5, y + 13], fill=BRAND)
        y = paragraph(draw, item, ui(15), x + 16, y, width - 16, MUTED)
        y += 6
    return y


# ---------------------------------------------------------------------------
# LinkedIn 1200x627
# ---------------------------------------------------------------------------
LI_W, LI_H, LI_M = 1200, 627, 48


def li_canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = new_canvas(LI_W, LI_H)
    draw = ImageDraw.Draw(image)
    header(draw, LI_W, LI_M)
    footer(draw, LI_W, LI_H, LI_M)
    return image, draw


def li_cover() -> None:
    image, draw = li_canvas()
    y = paragraph(
        draw,
        "IoT Vehicle Tracking & Theft Prevention System",
        ui(36, bold=True),
        48,
        102,
        460,
        TEXT,
    )
    y = paragraph(
        draw,
        "A fully simulated IoT platform: virtual GPS vehicles, MQTT telemetry, Haversine geofencing and theft detection.",
        ui(16),
        48,
        y + 10,
        450,
        MUTED,
    )
    chips(draw, 48, y + 14, ["FastAPI", "React", "MQTT", "PostgreSQL", "Docker"], 450)

    collage = [
        ("02-live-gps-coordinates.png", "Live map"),
        ("03-multiple-vehicles-simulation.png", "Multi-vehicle"),
        ("05-geofence-violation-simulation.png", "Geofence alert"),
        ("04-mqtt-telemetry-stream.png", "MQTT stream"),
    ]
    cell_w, cell_h = 300, 208
    for index, (name, caption) in enumerate(collage):
        col, row = index % 2, index // 2
        x = 528 + col * 316
        top = 96 + row * 224
        panel(image, sim_image(name), (x, top, cell_w, cell_h), caption, pad=6)
    save(image, LINKEDIN, "01-project-cover.png")


def li_split(
    title: str,
    subtitle: str,
    items: list[str],
    image_name: str,
    caption: str,
    out_name: str,
) -> None:
    image, draw = li_canvas()
    y = paragraph(draw, title, ui(32, bold=True), 48, 102, 440, TEXT)
    y = paragraph(draw, subtitle, ui(15), 48, y + 8, 440, MUTED)
    bullets(draw, items, 48, y + 12, 440)
    panel(image, sim_image(image_name), (520, 96, 632, 440), caption)
    save(image, LINKEDIN, out_name)


def li_full(
    title: str,
    subtitle: str,
    image_name: str,
    caption: str,
    out_name: str,
) -> None:
    image, draw = li_canvas()
    draw.text((48, 94), title, font=ui(30, bold=True), fill=TEXT)
    draw.text((48, 134), subtitle, font=ui(15), fill=MUTED)
    panel(image, sim_image(image_name), (48, 172, 1104, 340), caption)
    save(image, LINKEDIN, out_name)


def li_mqtt() -> None:
    image, draw = li_canvas()
    draw.text((48, 78), "Real MQTT telemetry stream", font=ui(28, bold=True), fill=TEXT)
    draw.text(
        (48, 116),
        "Authenticated Mosquitto broker - real JSON payloads captured with mosquitto_sub - QoS 1",
        font=ui(14),
        fill=MUTED,
    )
    # Give the dense terminal capture maximum height so it stays legible.
    panel(image, sim_image("04-mqtt-telemetry-stream.png"), (48, 148, 1104, 402))
    save(image, LINKEDIN, "04-mqtt-telemetry.png")


def li_theft() -> None:
    image, draw = li_canvas()
    draw.text((48, 92), "Theft detection, ignition tampering & simulated lock/unlock", font=ui(28, bold=True), fill=TEXT)
    draw.text(
        (48, 130),
        "Severity-based alerts from the running detection engine; LOCK/UNLOCK only change virtual state.",
        font=ui(14),
        fill=MUTED,
    )
    panel(image, sim_image("06-theft-detection-scenario.png"), (48, 168, 540, 344), "Theft alerts (critical)")
    panel(image, sim_image("07-vehicle-lock-unlock-simulation.png"), (612, 168, 540, 344), "Simulated LOCK / UNLOCK")
    save(image, LINKEDIN, "06-theft-prevention.png")


def li_architecture() -> None:
    image, draw = li_canvas()
    draw.text((48, 92), "Architecture & technology stack", font=ui(30, bold=True), fill=TEXT)
    draw.text(
        (48, 132),
        "Deterministic virtual vehicle -> authenticated MQTT -> FastAPI -> detection -> live dashboard",
        font=ui(14),
        fill=MUTED,
    )

    boxes = [
        ("Virtual vehicle\nsimulator", BRAND),
        ("Mosquitto\nMQTT broker", BLUE),
        ("FastAPI\nbackend", BRAND),
        ("Geofence + theft\nengines", AMBER),
        ("SQLite /\nPostgreSQL", BLUE),
        ("React dashboard\n+ WebSocket", BRAND),
    ]
    box_w, box_h, gap = 158, 66, 20
    x = 48
    for index, (label, colour) in enumerate(boxes):
        draw.rounded_rectangle([x, 172, x + box_w, 172 + box_h], radius=10, fill=PANEL, outline=colour, width=1)
        lines = label.split("\n")
        for line_index, line in enumerate(lines):
            line_w = draw.textlength(line, font=ui(12, bold=line_index == 0))
            draw.text(
                (x + (box_w - line_w) / 2, 190 + line_index * 18),
                line,
                font=ui(12, bold=line_index == 0),
                fill=TEXT if line_index == 0 else MUTED,
            )
        if index < len(boxes) - 1:
            draw.line([x + box_w + 4, 205, x + box_w + gap - 4, 205], fill=DIM, width=1)
            draw.polygon(
                [(x + box_w + gap - 4, 205), (x + box_w + gap - 10, 201), (x + box_w + gap - 10, 209)],
                fill=DIM,
            )
        x += box_w + gap

    chips(
        draw,
        48,
        266,
        [
            "Python 3.14",
            "FastAPI",
            "SQLAlchemy",
            "Alembic",
            "Pydantic v2",
            "MQTT / paho",
            "PostgreSQL 17",
            "SQLite",
            "React 19",
            "TypeScript",
            "Tailwind CSS",
            "Leaflet / OSM",
            "Recharts",
            "Docker Compose",
            "Pytest",
            "Vitest",
            "Playwright",
        ],
        1104,
    )

    paragraph(
        draw,
        "Verified locally: 92 backend tests, 9 frontend unit tests, 2 Playwright E2E tests and a running Docker Compose stack "
        "(Mosquitto, PostgreSQL 17, FastAPI, nginx).",
        ui(15),
        48,
        378,
        1104,
        MUTED,
    )

    draw.rounded_rectangle([48, 474, 1152, 536], radius=12, fill="#0d1c2f", outline=BRAND, width=1)
    draw.text((70, 488), "GitHub repository", font=ui(13, bold=True), fill=BRAND)
    draw.text((70, 508), GITHUB, font=mono(15), fill=TEXT)
    save(image, LINKEDIN, "07-architecture-and-tech-stack.png")


def build_linkedin() -> None:
    li_cover()
    li_split(
        "Virtual vehicle live tracking",
        "Vehicles move along real San Francisco street waypoints; positions, speed and heading stream to an OpenStreetMap dashboard.",
        [
            "Live GPS coordinates with stale-fix guards",
            "200 m geofence overlay and route history",
            "Speed, heading, ignition and security state",
        ],
        "02-live-gps-coordinates.png",
        "VEH-001 - live GPS fix - dashboard capture",
        "02-live-tracking.png",
    )
    li_split(
        "Three virtual vehicles running simultaneously",
        "Each vehicle has an independent simulation session with its own route, tick counter and controls.",
        [
            "Per-vehicle pause, resume and stop",
            "Concurrent MQTT publishers",
            "Independent alerts and trip history",
        ],
        "03-multiple-vehicles-simulation.png",
        "VEH-001 / VEH-002 / VEH-003 - all RUNNING",
        "03-multiple-vehicles.png",
    )
    li_mqtt()
    li_split(
        "Geofence violation detection",
        "A genuine geofence-exit alert raised when the virtual vehicle left its configured 200 m boundary.",
        [
            "Haversine great-circle distance",
            "Hysteresis + alert cooldown",
            "Invalid and stale GPS fixes ignored",
        ],
        "05-geofence-violation-simulation.png",
        "HIGH severity geofence exit - backend capture",
        "05-geofence-alerts.png",
    )
    li_theft()
    li_architecture()


# ---------------------------------------------------------------------------
# Instagram 1080x1350 (4:5)
# ---------------------------------------------------------------------------
IG_W, IG_H, IG_M = 1080, 1350, 56


def ig_canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = new_canvas(IG_W, IG_H)
    draw = ImageDraw.Draw(image)
    header(draw, IG_W, IG_M)
    footer(draw, IG_W, IG_H, IG_M)
    return image, draw


def ig_cover() -> None:
    image, draw = ig_canvas()
    y = paragraph(
        draw,
        "IoT Vehicle Tracking & Theft Prevention",
        ui(50, bold=True),
        56,
        112,
        940,
        TEXT,
    )
    y = paragraph(
        draw,
        "Fully simulated virtual vehicles, live GPS, MQTT telemetry, geofencing and theft detection.",
        ui(21),
        56,
        y + 12,
        900,
        MUTED,
    )
    panel(image, sim_image("02-live-gps-coordinates.png"), (56, y + 26, 968, 620), "Live dashboard - actual running application")
    chips(draw, 56, 930, ["FastAPI", "MQTT", "React", "PostgreSQL", "Docker"], 940)
    save(image, INSTAGRAM, "01-project-cover.png")


def ig_double(
    title: str,
    subtitle: str,
    first: tuple[str, str],
    second: tuple[str, str],
    out_name: str,
    heights: tuple[int, int] = (430, 430),
) -> None:
    image, draw = ig_canvas()
    y = paragraph(draw, title, ui(42, bold=True), 56, 104, 940, TEXT)
    y = paragraph(draw, subtitle, ui(19), 56, y + 6, 900, MUTED)
    top = y + 22
    panel(image, sim_image(first[0]), (56, top, 968, heights[0]), first[1])
    panel(image, sim_image(second[0]), (56, top + heights[0] + 26, 968, heights[1]), second[1])
    save(image, INSTAGRAM, out_name)


def ig_final() -> None:
    image, draw = ig_canvas()
    y = paragraph(draw, "GPS loss / recovery & simulated lock / unlock", ui(42, bold=True), 56, 104, 940, TEXT)
    y = paragraph(
        draw,
        "The engine keeps moving while reporting the last known fix, then recovers. LOCK/UNLOCK only change virtual state.",
        ui(18),
        56,
        y + 6,
        920,
        MUTED,
    )
    top = y + 18
    panel(image, sim_image("08-gps-disconnection-scenario.png"), (56, top, 968, 440), "GPS lost -> recovered")
    panel(image, sim_image("07-vehicle-lock-unlock-simulation.png"), (190, top + 466, 700, 270), "LOCK / UNLOCK (virtual only)")

    draw.rounded_rectangle([56, 1080, 1024, 1210], radius=14, fill="#0d1c2f", outline=BRAND, width=1)
    draw.text((80, 1094), "GitHub repository", font=ui(15, bold=True), fill=BRAND)
    url_lines = wrap(draw, GITHUB, mono(18), 900)
    for index, line in enumerate(url_lines):
        draw.text((80, 1122 + index * 24), line, font=mono(18), fill=TEXT)
    save(image, INSTAGRAM, "05-simulation-and-github.png")


def build_instagram() -> None:
    ig_cover()
    ig_double(
        "Virtual vehicle simulation & live GPS",
        "Deterministic movement along real SF waypoints, published over MQTT and rendered on the live map.",
        ("01-virtual-vehicle-running.png", "Simulator terminal - generated GPS coordinates"),
        ("02-live-gps-coordinates.png", "Dashboard live map - actual application"),
        "02-live-tracking.png",
    )
    ig_double(
        "Multiple vehicles & MQTT telemetry",
        "Three concurrent sessions and real broker messages captured with mosquitto_sub.",
        ("03-multiple-vehicles-simulation.png", "3 virtual vehicles RUNNING simultaneously"),
        ("04-mqtt-telemetry-stream.png", "Authenticated Mosquitto telemetry stream"),
        "03-multiple-vehicles-mqtt.png",
        heights=(370, 500),
    )
    ig_double(
        "Geofence alerts & theft detection",
        "Haversine geofencing plus severity-based theft rules: movement while locked and ignition tampering.",
        ("05-geofence-violation-simulation.png", "Genuine geofence-exit alert"),
        ("06-theft-detection-scenario.png", "Theft detection - critical alerts"),
        "04-geofence-and-theft-detection.png",
    )
    ig_final()


def main() -> None:
    build_linkedin()
    build_instagram()


if __name__ == "__main__":
    main()
