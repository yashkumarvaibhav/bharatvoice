"""06a contact sheet. Full-length pages stay in the private CI artifact."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path("docs/reports")
STATES = {
    "01-landing": "Landing",
    "03-access": "Invitation",
    "04-denied": "Wrong code",
    "07-keypad": "Verification",
    "08-confirm": "Confirmation",
    "09-applied": "Bank confirmed",
    "11-limit": "Demo limit reached",
}


def main():
    widths = [360, 390, 768, 1024, 1280, 1440, 1920]
    sheet = Image.new("RGB", (2352, 2060), "#faf8ff")
    draw = ImageDraw.Draw(sheet)
    ink = "#42265e"
    label = ImageFont.truetype("DejaVuSans.ttf", 20)
    draw.rectangle((0, 0, sheet.width, 72), fill=ink)
    draw.text(
        (24, 21),
        "06a    /    AU Voice Assist     ·     SIMULATED banking     /     Local HTTPS rehearsal",
        font=label,
        fill="white",
    )
    for col, (name, title) in enumerate(STATES.items()):
        x = 106 + 320 * col
        draw.text((x, 94), title, font=label, fill=ink)
        for row, width in enumerate(widths):
            top = 136 + 274 * row
            if col == 0:
                draw.text((20, top), str(width), font=label, fill=ink)
                draw.line((20, top - 10, 2330, top - 10), fill="#e3d7ee")
            path = ROOT / "06a-screens" / str(width) / (name + ".jpg")
            with Image.open(path) as frame:
                visible = frame.crop((0, 0, width, 960))
                visible.thumbnail((305, 248), Image.Resampling.LANCZOS)
                sheet.paste(visible, (x, top))
    output = ROOT / "06a-sheet.jpg"
    sheet.save(output, quality=82, optimize=True)
    assert output.stat().st_size <= 1_000_000


if __name__ == "__main__":
    main()
