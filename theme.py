from tkinter import font
import view_utils

BLOCK_HEIGHT_FONT_SIZE = 210

# Tk falls back gracefully when a family is not installed.  These are the
# platform fonts that get closest to the quiet, high-contrast system look.
FAMILY = "SF Pro Display" if __import__("platform").system() == "Darwin" else "Roboto"

blockheight_font = None
detail_font = None
card_value_font = None
card_title_font = None
eyebrow_font = None
small_font = None
small_font_italic = None
tiny_font = None

customizable_colors = {
    "background": "#0B0B0D",
    "text": "#A1A1AA",
    "blockheight": "#F5F5F7"
}

# This is a display preference rather than a color, but lives with the theme
# because it controls how the dashboard surface is rendered.
transparent_tiles = False

default_colors = {
    "frame_background": "#17171B",
    "card_background": "#17171B",
    "card_border": "#2A2A30",
    "white": "#F5F5F7",
    "muted": "#8E8E93",
    "subtle": "#63636B",
    "btc_orange": "#F7931A",
    "green": "#30D158",
    "red": "#FF453A",
}

def init_fonts(root):
    global blockheight_font, detail_font, card_value_font, card_title_font
    global eyebrow_font, small_font, small_font_italic, tiny_font

    blockheight_font = font.Font(root=root, family=FAMILY)
    detail_font = font.Font(root=root, family=FAMILY)
    card_value_font = font.Font(root=root, family=FAMILY, weight="bold")
    card_title_font = font.Font(root=root, family=FAMILY)
    eyebrow_font = font.Font(root=root, family=FAMILY, weight="bold")
    small_font = font.Font(root=root, family=FAMILY)
    small_font_italic = font.Font(root=root, family=FAMILY, slant="italic")
    tiny_font = font.Font(root=root, family=FAMILY)
    update_fonts(root)


def update_fonts(root):
    width, height = view_utils.get_active_monitor_geometry(root)
    scale = min(width / 1920, height / 1080, 2)
    for face, base in (
        (blockheight_font, BLOCK_HEIGHT_FONT_SIZE), (detail_font, 32),
        (card_value_font, 28), (card_title_font, 16), (eyebrow_font, 16),
        (small_font, 20), (small_font_italic, 18), (tiny_font, 14),
    ):
        size = max(20, int(base * scale))
        if face["size"] != size:
            face.configure(size=size)
