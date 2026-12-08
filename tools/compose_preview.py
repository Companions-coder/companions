"""Make the cast sheet from the Blender inspection renders."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


CAST = (
    ("classic", "Classic", "#F3DFDB"),
    ("miles", "Miles Morales", "#E9DCE7"),
    ("gwen", "Spider-Gwen", "#F4E3F1"),
    ("noir", "Noir", "#E3E6ED"),
    ("2099", "2099", "#DDE6FA"),
)
ACTIONS = (
    ("hanging", "Hanging"),
    ("lounging", "Lounging"),
    ("typing", "Typing"),
    ("browsing", "Browsing"),
    ("researching", "Researching"),
    ("needs_input", "Waiting for input"),
)


def font(size, bold=False):
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default(size=size)


def panel(canvas, path, bounds, fill, label, model_height, floor=False):
    x, y, w, h = bounds
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((x, y, x + w, y + h), radius=18, fill=fill)
    with Image.open(path) as source:
        model = source.convert("RGBA")
    model = model.crop(model.getbbox())
    model.thumbnail((w - 24, model_height), Image.Resampling.LANCZOS)
    left = x + (w - model.width) // 2
    baseline = y + h - 51
    top = baseline - model.height if floor else y + (h - 39 - model.height) // 2
    if floor:
        shadow = Image.new("RGBA", (144, 36))
        ImageDraw.Draw(shadow).ellipse((12, 9, 132, 27), fill=(34, 26, 46, 76))
        canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6)), (x + (w - 144) // 2, baseline - 16))
    canvas.alpha_composite(model, (left, top))
    draw.text((x + 16, y + h - 32), label, fill="#252337", font=font(19, True), anchor="lm")


def compose(source, target):
    canvas = Image.new("RGBA", (1620, 887), "#F7F7F9")
    draw = ImageDraw.Draw(canvas)
    draw.text((48, 31), "Spider-Man companions", fill="#222131", font=font(54, True))
    draw.text((50, 108), "Five rigged 3D models", fill="#575368", font=font(24))
    for index, (slug, label, color) in enumerate(CAST):
        panel(canvas, source / f"{slug}.png", (48 + index * 309, 165, 288, 364),
              color, label, 294, floor=True)
    draw.text((48, 564), "Classic action poses", fill="#222131", font=font(31, True))
    for index, (slug, label) in enumerate(ACTIONS):
        panel(canvas, source / f"action-{slug}.png", (48 + index * 256, 617, 237, 221),
              "#EAE9F2", label, 155)
    canvas.convert("RGB").save(target, optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renders", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compose(args.renders, args.output)
