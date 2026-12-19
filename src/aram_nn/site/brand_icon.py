"""M-05 B on a dark tile. Keep the legacy circular search asset in sync."""
from __future__ import annotations

from hashlib import sha256

BACKGROUND = "#0b0a10"
POLYGONS = (
    ((6, 77), (6, 23), (22, 14), (49.25, 41.25), (42.88604, 60.34188),
     (24, 41.45584), (24, 87.125)),
    ((78, 14), (94, 23), (94, 77), (76, 87.125), (76, 41.45584),
     (48.5, 68.95584), (61.22792, 30.77208)),
)
# Dark palette composited at 75% over #dea6ff.
STOPS = ((0, "#f7bbe2"), (27, "#f7a2e7"), (63, "#ca9efd"), (100, "#9ca0ff"))


def icon_svg(*, circular: bool = False) -> str:
    tile = '<circle cx="50" cy="50" r="50"' if circular else '<rect width="100" height="100" rx="20"'
    stops = "".join(f'<stop offset="{pct}%" stop-color="{color}"/>' for pct, color in STOPS)
    path = "".join("M" + " ".join(f"{x},{y}" for x, y in points) + "Z" for points in POLYGONS)
    scale = .8 if circular else .94
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<defs><radialGradient id="m" gradientUnits="userSpaceOnUse" cx="82" cy="21" r="81">'
        f'{stops}</radialGradient></defs>{tile} fill="{BACKGROUND}"/>'
        f'<path transform="translate(50 50) scale({scale}) translate(-50 -50)" fill="url(#m)" d="{path}"/>'
        '</svg>\n'
    )


def icon_version() -> str:
    return sha256((icon_svg() + icon_svg(circular=True)).encode()).hexdigest()[:12]


def icon_image(size: int, *, circular: bool = False):
    """Rasterize the same gradient and contours at 4x for the small tab icons."""
    import numpy as np
    from PIL import Image, ImageColor, ImageDraw

    side = size * 4
    scale = .8 if circular else .94
    image = Image.new("RGBA", (side, side))
    draw = ImageDraw.Draw(image)
    box = (0, 0, side - 1, side - 1)
    if circular:
        draw.ellipse(box, fill=BACKGROUND)
    else:
        draw.rounded_rectangle(box, radius=side / 5, fill=BACKGROUND)

    mask = Image.new("L", image.size)
    draw = ImageDraw.Draw(mask)
    for points in POLYGONS:
        draw.polygon([((.5 + (x - 50) * scale / 100) * side,
                       (.5 + (y - 50) * scale / 100) * side) for x, y in points], fill=255)
    axis = ((np.arange(side) + .5) / side - .5) * 100 / scale + 50
    distance = np.hypot(axis - 82, axis[:, None] - 21) * 100 / 81
    colors = [ImageColor.getrgb(color) for _, color in STOPS]
    channels = [np.interp(distance, [pct for pct, _ in STOPS], ch) for ch in zip(*colors)]
    image.paste(Image.fromarray(np.stack(channels, axis=-1).round().astype("uint8")), mask=mask)
    return image.resize((size, size), Image.Resampling.LANCZOS)
