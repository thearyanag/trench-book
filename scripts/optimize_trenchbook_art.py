#!/usr/bin/env python3
"""Key, crop and grade the 22 TRENCHBOOK engravings with Pillow."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "web/assets/art"
SHEET = ROOT / "outputs/trenchbook-brand-exploration/asset-book-contact-sheet.png"
CORE = "liberty oracle atlas icarus winged-nike columns".split()
TOKENS = (
    "ansem meme cashcat stonk cate penguin pippin molt paid trump pump fartcoin "
    "whitewhale zcat binance-life mihao"
).split()
SIZE = 768
ALPHA_THRESHOLD = 8
PADDING = 4
GRADE_KEY = "trenchbook-art"
GRADE_VERSION = "crop-and-grade-v1"
BONE = (242, 239, 233)
OBSIDIAN = (9, 9, 11)
LANCZOS = Image.Resampling.LANCZOS


def smoothstep(value, low, high):
    t = max(0, min(1, (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


def key_pixel(rgb, bone):
    if bone:
        # Smallest opacity that can reproduce the pixel over bone without clipping.
        delta = [channel - matte for channel, matte in zip(rgb, BONE)]
        opacity = max(
            d / (255 - matte) if d > 0 else -d / matte
            for d, matte in zip(delta, BONE)
        )
        if opacity:
            rgb = tuple(round(matte + d / opacity) for d, matte in zip(delta, BONE))
        opacity *= smoothstep(max(map(abs, delta)), 1, 8)
    else:
        opacity = smoothstep(max(rgb), max(OBSIDIAN), 32)
        # Limit amplification of dark halftones near the key threshold.
        rgb = tuple(round(channel / max(opacity, 2 / 3)) for channel in rgb)
    return rgb, opacity


def key_source(source, bone):
    width, height = source.size
    # A separable edge distance keeps the outer 12 source pixels feathered.
    edge_x = [min(x, width - 1 - x, 12) for x in range(width)]
    edge_y = [min(y, height - 1 - y, 12) for y in range(height)]
    feather = [smoothstep(d, 0, 12) for d in range(13)]
    keyed = bytearray(width * height * 4)
    for i, pixel in enumerate(source.get_flattened_data()):
        rgb, opacity = key_pixel(pixel, bone)
        y, x = divmod(i, width)
        alpha = round(255 * opacity * feather[min(edge_x[x], edge_y[y])])
        if alpha:
            keyed[4 * i:4 * i + 4] = bytes((*rgb, alpha))

    return Image.frombytes("RGBA", source.size, bytes(keyed))


def grade(image, bone):
    red, green, blue, alpha = image.split()
    if bone:
        # The engraving's shadow density lives mostly in the keyed alpha.
        # Strengthen midtones while keeping the faint cloud edges transparent.
        ink_density = [round(a + .42 * a * (1 - a / 255)) for a in range(256)]
        channels = [channel.point([round(.91 * i + .09 * ink) for i in range(256)])
                    for channel, ink in zip((red, green, blue), OBSIDIAN)]
        return Image.merge("RGBA", (*channels, alpha.point(ink_density)))
    contrast = [round(i + 17 * (i / 255) * (1 - i / 255) * (2 * i / 255 - .36))
                for i in range(256)]
    return Image.merge("RGBA", (*(channel.point(contrast) for channel in (red, green, blue)), alpha))


def optimize(source, bone):
    image = source if source.mode == "RGBA" else key_source(source, bone)
    mask = image.getchannel("A").point(lambda a: 255 if a >= ALPHA_THRESHOLD else 0)
    box = mask.getbbox()
    if box is None:
        raise ValueError("Engraving has no visible pixels")
    left, top, right, bottom = box
    image = image.crop((max(0, left - PADDING), max(0, top - PADDING),
                        min(image.width, right + PADDING), min(image.height, bottom + PADDING)))
    scale = SIZE / max(image.size)
    # Pillow resamples RGBA in premultiplied form to avoid color fringes.
    return grade(image.resize(tuple(max(1, round(n * scale)) for n in image.size), LANCZOS), bone)


def save_asset(image, path):
    with NamedTemporaryFile(dir=path.parent, suffix=".png", delete=False) as temp:
        temporary = Path(temp.name)
    try:
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text(GRADE_KEY, GRADE_VERSION)
        image.save(temporary, optimize=True, pnginfo=metadata)
        temporary.chmod(path.stat().st_mode & 0o777)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def contact_sheet(assets):
    cell, gap, top = 220, 12, 56
    columns = 6
    rows = (len(assets) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * (cell + gap) + gap, top + rows * (cell + 36) + gap), "#222226")
    draw = ImageDraw.Draw(sheet)
    draw.text((gap, 14), "TRENCHBOOK / ENGRAVING ASSETS", fill="#F2EFE9", font=ImageFont.load_default(size=22))
    font = ImageFont.load_default(size=14)
    for i, (path, art) in enumerate(assets):
        x = gap + i % columns * (cell + gap)
        y = top + i // columns * (cell + 36)
        bone = path.stem == "fartcoin"
        tile = Image.new("RGBA", (cell, cell), BONE if bone else OBSIDIAN)
        if not bone:
            checker = ImageDraw.Draw(tile)
            for row in range(6):
                for col in range(row % 2, 6, 2):
                    left, upper = col * 8, row * 8
                    checker.rectangle((left, upper, left + 7, upper + 7), fill="#18181D")
        preview = art.copy()
        preview.thumbnail((cell, cell), LANCZOS)
        tile.alpha_composite(preview, ((cell - preview.width) // 2, (cell - preview.height) // 2))
        sheet.paste(tile.convert("RGB"), (x, y))
        draw.text((x, y + cell + 5), f"{path.parent.name} / {path.stem}", fill="#F2EFE9", font=font)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(SHEET, optimize=True)


def main():
    paths = [ART / folder / f"{name}.png" for folder, names in (("core", CORE), ("tokens", TOKENS)) for name in names]
    for path in paths:
        with Image.open(path) as source:
            if source.mode != "RGBA" and (source.mode, source.size) != ("RGB", (1254, 1254)):
                raise ValueError(f"Unexpected mode or dimensions for {path}: {source.mode} {source.size}")

    assets = []
    before_total = after_total = 0
    for path in paths:
        before = path.stat().st_size
        with Image.open(path) as source:
            current = (source.mode == "RGBA" and max(source.size) == SIZE
                       and source.info.get(GRADE_KEY) == GRADE_VERSION)
            image = source.copy() if current else optimize(source, path.stem == "fartcoin")
        if not current:
            save_asset(image, path)
        assets.append((path, image))
        after = path.stat().st_size
        before_total += before
        after_total += after
        print(f"{path.relative_to(ART)}: {image.width}x{image.height}, {before:,} -> {after:,} bytes")
    contact_sheet(assets)
    print(f"Total: {before_total:,} -> {after_total:,} bytes")
    print(SHEET)


if __name__ == "__main__":
    main()
