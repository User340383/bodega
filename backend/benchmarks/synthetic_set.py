"""Synthetic benchmark set for NFR-751 and NFR-752 (Milestone 5-6 AI evaluation).

    python -m benchmarks.synthetic_set <out-folder> [--seed 425]

Writes, deterministically for a given seed:
- 20 readable sales-log photos (printed, handwriting-style and phone-photo style pages),
- 10 deliberately unreadable photos (blur, darkness, glare, blank, noise, tiny, torn, smeared),
- truth.json with the expected lines for every photo (the format extraction_benchmark reads),
- messages.json with 20 pasted text messages, their expected lines, the contact details that
  must be masked before the model sees them and the sales text that must survive masking.

Why synthetic: the SRS benchmark asks for 30 photos and 20 messages, and no real sales-log
photos with consent exist for this project. Every value here is invented, so the set can live
in the repository and be re-run by anyone. Results on it are labelled synthetic in
docs/ai-feature.md; they are a reproducible lower bound on difficulty, not a claim about every
real handwriting style.
"""
import argparse
import io
import json
import math
import random
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ITEMS = [
    "Bread", "Milk", "Eggs", "Rice (lb)", "Beans (lb)", "Sugar", "Coffee", "Salami", "Cheese",
    "Plantains", "Oil 1L", "Soda 2L", "Water bottle", "Soap", "Toothpaste", "Batteries AA",
    "Matches", "Salt", "Tomato paste", "Crackers", "Butter", "Oatmeal", "Juice box", "Onions (lb)",
    "Garlic", "Spaghetti", "Sardines", "Tuna can", "Cornflakes", "Chocolate bar",
]
PRICES = ["0.50", "0.75", "1.00", "1.25", "1.50", "2.00", "2.25", "2.50", "3.00", "3.75", "4.50",
          "5.00", "6.25", "8.00", "12.00", "15.00", "25.00", "45.00", "90.00", "125.00"]
LINE_FORMATS = ["{n}  {q}  {p}", "{n} {q} x {p}", "{n} - {q} @ {p}", "{n}: {q}, ${p}", "{q} {n} {p}"]

READABLE_STYLES = ["printed", "printed", "handwriting", "handwriting", "handwriting", "photo", "photo"]
LINE_PITCH = 84
UNREADABLE_KINDS = ["blur", "motion", "dark", "glare", "blank", "noise", "tiny", "torn", "smear", "lowcontrast"]


def _font(size):
    return ImageFont.load_default(size=size)


def _quantity(rng):
    whole = rng.choice([1, 1, 2, 2, 3, 4, 5, 6, 10, 12])
    return Decimal(whole) if rng.random() > 0.15 else Decimal(whole) + Decimal("0.5")


def _page_lines(rng, count):
    names = rng.sample(ITEMS, count)
    return [{"itemName": name, "quantity": str(_quantity(rng)), "unitPrice": rng.choice(PRICES)}
            for name in names]


def _render_text(line, rng):
    template = rng.choice(LINE_FORMATS)
    quantity = line["quantity"].rstrip("0").rstrip(".") if "." in line["quantity"] else line["quantity"]
    return template.format(n=line["itemName"], q=quantity, p=line["unitPrice"])


def _paper(width, height, rng, lined):
    tone = rng.randint(238, 252)
    page = Image.new("RGB", (width, height), (tone, tone, max(tone - 10, 0)))
    if lined:
        draw = ImageDraw.Draw(page)
        for y in range(150, height, LINE_PITCH):
            draw.line([(30, y), (width - 30, y)], fill=(170, 190, 225), width=2)
        draw.line([(95, 0), (95, height)], fill=(225, 150, 150), width=2)
    return page


def _wobble(layer, rng):
    """Shift pixel columns along a sine wave so text looks hand-drawn rather than typeset."""
    amplitude, period, phase = rng.uniform(1.5, 3.5), rng.uniform(90, 180), rng.uniform(0, math.pi)
    width, height = layer.size
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    for x in range(0, width, 4):
        strip = layer.crop((x, 0, min(x + 4, width), height))
        out.paste(strip, (x, int(amplitude * math.sin(x / period + phase))), strip)
    return out


def readable_page(lines, style, rng, header=None, footer=None):
    width, height = 1200, 260 + LINE_PITCH * (len(lines) + 3)
    page = _paper(width, height, rng, lined=style != "printed")
    ink = (20, 20, 20) if style == "printed" else rng.choice([(25, 45, 140), (20, 20, 30), (60, 30, 110)])
    texts = ([header] if header else []) + [_render_text(line, rng) for line in lines] + ([footer] if footer else [])
    y = 80
    for text in texts:
        size = rng.randint(40, 46) if style == "printed" else rng.randint(44, 54)
        layer = Image.new("RGBA", (width, 90), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((0, 10), text, font=_font(size), fill=ink + (255,))
        if style != "printed":
            layer = _wobble(layer, rng).rotate(rng.uniform(-1.8, 1.8), resample=Image.BICUBIC)
        page.paste(layer, (120 + (rng.randint(-12, 12) if style != "printed" else 0), y), layer)
        y += LINE_PITCH
    if style == "photo":
        page = page.rotate(rng.uniform(-4, 4), resample=Image.BICUBIC, expand=True, fillcolor=(90, 80, 70))
        shade = Image.linear_gradient("L").resize(page.size).rotate(rng.choice([0, 90, 180, 270]))
        page = Image.composite(page, ImageEnhance.Brightness(page).enhance(0.7), shade)
        page = page.filter(ImageFilter.GaussianBlur(0.8))
    return page


def unreadable_page(kind, rng):
    base = readable_page(_page_lines(rng, 5), "handwriting", rng)
    if kind == "blur":
        return base.filter(ImageFilter.GaussianBlur(14))
    if kind == "motion":
        # Camera shake: squeeze each row to 1/40 of its width and stretch it back (a long horizontal smear).
        smeared = base.resize((base.width // 40, base.height), Image.BOX).resize(base.size, Image.BILINEAR)
        return smeared.filter(ImageFilter.GaussianBlur(4))
    if kind == "dark":
        dark = ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(6))).enhance(0.05)
        return Image.blend(dark, Image.effect_noise(base.size, 40).convert("RGB"), 0.25)
    if kind == "glare":
        return Image.blend(base.filter(ImageFilter.GaussianBlur(6)), Image.new("RGB", base.size, "white"), 0.94)
    if kind == "blank":
        return _paper(*base.size, rng, lined=True)
    if kind == "noise":
        return Image.effect_noise(base.size, 120).convert("RGB")
    if kind == "tiny":
        return base.resize((48, 24)).resize(base.size, Image.NEAREST)
    if kind == "torn":
        torn = _paper(*base.size, rng, lined=False)
        torn.paste(base.crop((0, 0, 140, base.height)), (0, 0))  # only the left margin survives
        return torn
    if kind == "smear":
        return ImageEnhance.Contrast(base.filter(ImageFilter.BoxBlur(18))).enhance(0.3)
    if kind == "lowcontrast":
        return ImageEnhance.Contrast(base.filter(ImageFilter.GaussianBlur(6))).enhance(0.02)
    raise ValueError(kind)


def _jpeg(image):
    out = io.BytesIO()
    image.convert("RGB").save(out, format="JPEG", quality=88)
    return out.getvalue()


# (message text, expected sales lines as (name, quantity, unit price), contact details to mask)
MESSAGES = [
    ("Sales today:\nBread 3 1.50\nMilk 2 2.25\nEggs 1 3.75",
     [("Bread", "3", "1.50"), ("Milk", "2", "2.25"), ("Eggs", "1", "3.75")], []),
    ("hi! here are the sales\nRice (lb) 4 x 0.75\nBeans (lb) 2 x 1.25\ncall me 809-555-1234 if anything",
     [("Rice (lb)", "4", "0.75"), ("Beans (lb)", "2", "1.25")], ["809-555-1234"]),
    ("Coffee 1 4.50\nSugar 2 1.00\nSalt 1 0.50\nTotal 7.00",
     [("Coffee", "1", "4.50"), ("Sugar", "2", "1.00"), ("Salt", "1", "0.50")], []),
    ("from ana.perez@example.do\nSoap 3 1.25\nToothpaste 1 2.50",
     [("Soap", "3", "1.25"), ("Toothpaste", "1", "2.50")], ["ana.perez@example.do"]),
    ("Plantains, 6, $0.50\nOil 1L, 1, $5.00\nSoda 2L, 2, $2.00",
     [("Plantains", "6", "0.50"), ("Oil 1L", "1", "5.00"), ("Soda 2L", "2", "2.00")], []),
    ("Salami 1 6.25\nCheese 2 4.50\n(809) 555-9876 is the supplier",
     [("Salami", "1", "6.25"), ("Cheese", "2", "4.50")], ["(809) 555-9876"]),
    ("Sardines 4 1.50\nTuna can 3 2.25\nCrackers 2 1.00\nCornflakes 1 3.75",
     [("Sardines", "4", "1.50"), ("Tuna can", "3", "2.25"), ("Crackers", "2", "1.00"), ("Cornflakes", "1", "3.75")], []),
    ("Water bottle 12 0.50\nJuice box 10 0.75\nmy cell +1 829 555 4433",
     [("Water bottle", "12", "0.50"), ("Juice box", "10", "0.75")], ["+1 829 555 4433"]),
    ("Batteries AA 2 3.00\nMatches 5 0.25",
     [("Batteries AA", "2", "3.00"), ("Matches", "5", "0.25")], []),
    ("Spaghetti 3 1.25\nTomato paste 3 0.75\nGarlic 1 0.50\nOnions (lb) 2 1.00",
     [("Spaghetti", "3", "1.25"), ("Tomato paste", "3", "0.75"), ("Garlic", "1", "0.50"), ("Onions (lb)", "2", "1.00")], []),
    ("Butter 1 3.00\nOatmeal 2 2.50\nChocolate bar 4 1.00\nemail: shop.owner@mail.com",
     [("Butter", "1", "3.00"), ("Oatmeal", "2", "2.50"), ("Chocolate bar", "4", "1.00")], ["shop.owner@mail.com"]),
    ("Bread 10 0.25\nMilk 6 1.25",
     [("Bread", "10", "0.25"), ("Milk", "6", "1.25")], []),
    ("Rice (lb) 100 0.70\nBeans (lb) 25 1.10",
     [("Rice (lb)", "100", "0.70"), ("Beans (lb)", "25", "1.10")], []),
    ("Eggs 2 3.50\nPedro called 809.555.2020 about the order\nCoffee 1 4.25",
     [("Eggs", "2", "3.50"), ("Coffee", "1", "4.25")], ["809.555.2020"]),
    ("Sugar 1.5 1.00\nSalt 2 0.50\nOil 1L 1 5.25",
     [("Sugar", "1.5", "1.00"), ("Salt", "2", "0.50"), ("Oil 1L", "1", "5.25")], []),
    ("Cheese 1 12.00\nSalami 2 8.00\n8095550199",
     [("Cheese", "1", "12.00"), ("Salami", "2", "8.00")], ["8095550199"]),
    ("Soap 2 1.25\nToothpaste 2 2.50\nBatteries AA 1 3.00\nMatches 3 0.25",
     [("Soap", "2", "1.25"), ("Toothpaste", "2", "2.50"), ("Batteries AA", "1", "3.00"), ("Matches", "3", "0.25")], []),
    ("Soda 2L 4 2.00\nWater bottle 6 0.50\nwhatsapp 555-1234",
     [("Soda 2L", "4", "2.00"), ("Water bottle", "6", "0.50")], ["555-1234"]),
    ("Plantains 12 0.40\nOnions (lb) 3 1.00\nGarlic 2 0.50",
     [("Plantains", "12", "0.40"), ("Onions (lb)", "3", "1.00"), ("Garlic", "2", "0.50")], []),
    ("Tuna can 2 2.25\nSardines 1 1.50\nCrackers 3 1.00\ncall 809 555 7777 or maria@example.com",
     [("Tuna can", "2", "2.25"), ("Sardines", "1", "1.50"), ("Crackers", "3", "1.00")],
     ["809 555 7777", "maria@example.com"]),
]


def build(folder: Path, seed: int = 425) -> dict:
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    truth = {}
    for index in range(1, 21):
        style = READABLE_STYLES[(index - 1) % len(READABLE_STYLES)]
        lines = _page_lines(rng, rng.randint(3, 7))
        header = f"Sales {2026}-11-{rng.randint(10, 28)}" if index % 3 == 0 else None
        footer = (f"Total {sum(Decimal(x['quantity']) * Decimal(x['unitPrice']) for x in lines):.2f}"
                  if index % 4 == 0 else ("Call Ana 809-555-0142" if index % 5 == 0 else None))
        name = f"page{index:02d}_{style}.jpg"
        (folder / name).write_bytes(_jpeg(readable_page(lines, style, rng, header, footer)))
        truth[name] = {"lines": lines, "style": style}
    for index, kind in enumerate(UNREADABLE_KINDS, start=1):
        name = f"unreadable{index:02d}_{kind}.jpg"
        (folder / name).write_bytes(_jpeg(unreadable_page(kind, rng)))
        truth[name] = {"unreadable": True, "kind": kind}
    (folder / "truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")
    messages = {f"msg{index:02d}": {
        "text": text, "mustMask": mask,
        "lines": [{"itemName": n, "quantity": q, "unitPrice": p} for n, q, p in lines]}
        for index, (text, lines, mask) in enumerate(MESSAGES, start=1)}
    (folder / "messages.json").write_text(json.dumps(messages, indent=2), encoding="utf-8")
    return {"photos": len(truth), "readable": 20, "unreadable": len(UNREADABLE_KINDS), "messages": len(messages)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, default=425)
    args = parser.parse_args(argv)
    print(json.dumps(build(args.folder, args.seed)))


if __name__ == "__main__":
    main()
