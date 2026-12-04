#!/usr/bin/env python3
"""News-image entry for make.fun bounty news-image-20261204.

Draws a 1024x1024 newspaper front page summing up Friday 4 December 2026
in six stories, using only the Python standard library. No network, no
external files, no randomness: every run writes byte-identical output.
"""

import hashlib
import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------------------
# 5x7 pixel font (uppercase ASCII + digits + punctuation), one glyph = 7 rows
# of 5 cells. '#' is a set pixel, '.' is empty.
# ---------------------------------------------------------------------------

FONT = {
    "A": (" .###.".replace(" ", ""), "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    "'": ("..#..", "..#..", "..#..", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    "%": ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#.##."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    '"': (".#.#.", ".#.#.", ".#.#.", ".....", ".....", ".....", "....."),
}

BLANK = (".....",) * 7


def text_width(s, scale):
    return len(s) * 6 * scale - scale


# ---------------------------------------------------------------------------
# Canvas: flat RGB bytearray + primitive drawing
# ---------------------------------------------------------------------------

class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def fill_rect(self, x, y, w, h, color):
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.w), min(y + h, self.h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = color

    def rect_border(self, x, y, w, h, color, t=2):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.fill_rect(x, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        half = t // 2
        while True:
            self.fill_rect(x - half, y - half, t, t, color)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def filled_circle(self, cx, cy, r, color):
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(r * r - dy * dy, 0)))
            self.fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, color)

    def circle(self, cx, cy, r, color, t=2):
        steps = max(48, r * 8)
        for k in range(steps + 1):
            a = 2 * math.pi * k / steps
            self.fill_rect(int(cx + r * math.cos(a)) - t // 2,
                           int(cy + r * math.sin(a)) - t // 2, t, t, color)

    def text(self, x, y, s, scale, color, bold=False):
        cx = x
        for ch in s.upper():  # font is uppercase-only; fold case here
            glyph = FONT.get(ch, BLANK)
            for row, bits in enumerate(glyph):
                for col, bit in enumerate(bits):
                    if bit == "#":
                        self.fill_rect(cx + col * scale, y + row * scale,
                                       scale, scale, color)
                        if bold:
                            self.fill_rect(cx + col * scale + 1,
                                           y + row * scale, scale, scale, color)
            cx += 6 * scale
        return cx


def wrap(text, max_chars):
    lines = []
    cur = ""
    for word in text.split(" "):
        if not cur:
            cur = word
        elif len(cur) + 1 + len(word) <= max_chars:
            cur += " " + word
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------

NAVY = (20, 33, 61)
GOLD = (201, 162, 39)
PAPER = (250, 246, 238)
WHITE = (255, 255, 255)
INK = (26, 26, 26)
GREY = (90, 90, 90)
LIGHT = (238, 233, 222)

STORIES = [
    {
        "num": "1", "tag": "POLITICS", "color": (217, 119, 6),
        "headline": "INDIA PASSES WOMEN'S RESERVATION AND DELIMITATION BILLS",
        "summary": "Both houses pass three bills paving the way for reserved seats for women in legislatures.",
        "fact": "NEW DELHI - 4 DEC - LOK SABHA + RAJYA SABHA",
        "icon": "parliament",
    },
    {
        "num": "2", "tag": "TECH", "color": (21, 128, 61),
        "headline": "NVIDIA CHIEF GRILLED IN US SENATE OVER SMUGGLED AI CHIPS",
        "summary": "Jensen Huang admits some Nvidia AI chips were smuggled into China as senators press him on export controls.",
        "fact": "WASHINGTON - SENATE HEARING - 3 DEC",
        "icon": "chip",
    },
    {
        "num": "3", "tag": "DIPLOMACY", "color": (15, 118, 110),
        "headline": "UAE QUITS SUDAN PEACE QUAD",
        "summary": "Abu Dhabi walks out of the four-nation group mediating Sudan's war, citing differences over how to reach peace.",
        "fact": "ABU DHABI - 3 DEC - QUAD DOWN TO THREE",
        "icon": "quit",
    },
    {
        "num": "4", "tag": "CLIMATE", "color": (220, 38, 38),
        "headline": "STRONGEST EL NINO ON RECORD, UN WARNS",
        "summary": "The WMO says the 2026-27 El Nino is the strongest since 1950 and will peak in December-January, fuelling heat, floods and drought.",
        "fact": "GENEVA - WMO - SEAS +3.7C ABOVE NORMAL",
        "icon": "sun",
    },
    {
        "num": "5", "tag": "DISASTER", "color": (29, 78, 216),
        "headline": "M5.5 QUAKE SHAKES CENTRAL TURKEY",
        "summary": "A magnitude 5.5 earthquake hits Corum province and is felt in Ankara; homes crack but no deaths are reported.",
        "fact": "CORUM - 15:01 LOCAL - AFAD: M5.5, 12 KM DEEP",
        "icon": "quake",
    },
    {
        "num": "6", "tag": "CLIMATE", "color": (124, 58, 237),
        "headline": "CARNEY: CANADA WILL MISS 2030 CLIMATE TARGET",
        "summary": "PM Mark Carney admits Canada will fall far short of its 2030 emissions goal as his major-projects bill C-39 passes the House.",
        "fact": "OTTAWA - 3 DEC - EMISSIONS -25%, NOT -45%",
        "icon": "leaf",
    },
]


# ---------------------------------------------------------------------------
# Pictograms (simple line drawings inside a 52x52 box)
# ---------------------------------------------------------------------------

def draw_icon(cv, bx, by, kind, color):
    if kind == "parliament":
        cv.line(bx + 8, by + 22, bx + 26, by + 8, color, 3)
        cv.line(bx + 26, by + 8, bx + 44, by + 22, color, 3)
        for cx in (12, 22, 32):
            cv.vline(bx + cx, by + 24, 14, color, 3)
        cv.hline(bx + 8, by + 40, 36, color, 3)
    elif kind == "chip":
        cv.rect_border(bx + 12, by + 12, 28, 28, color, 3)
        cv.rect_border(bx + 21, by + 21, 10, 10, color, 2)
        for k in range(3):
            off = 18 + k * 8
            cv.vline(bx + off, by + 4, 8, color, 2)
            cv.vline(bx + off, by + 40, 8, color, 2)
            cv.hline(bx + 4, by + off, 8, color, 2)
            cv.hline(bx + 40, by + off, 8, color, 2)
    elif kind == "quit":
        cv.circle(bx + 26, by + 26, 16, color, 3)
        cv.line(bx + 14, by + 38, bx + 38, by + 14, color, 3)
    elif kind == "sun":
        cv.filled_circle(bx + 26, by + 18, 8, color)
        for k in range(8):
            a = math.pi * k / 4
            cv.line(bx + 26 + int(12 * math.cos(a)),
                    by + 18 + int(12 * math.sin(a)),
                    bx + 26 + int(17 * math.cos(a)),
                    by + 18 + int(17 * math.sin(a)), color, 2)
        for yy in (36, 43):
            cv.line(bx + 8, by + yy, bx + 16, by + yy - 4, color, 2)
            cv.line(bx + 16, by + yy - 4, bx + 24, by + yy, color, 2)
            cv.line(bx + 24, by + yy, bx + 32, by + yy - 4, color, 2)
            cv.line(bx + 32, by + yy - 4, bx + 40, by + yy, color, 2)
            cv.line(bx + 40, by + yy, bx + 44, by + yy - 2, color, 2)
    elif kind == "quake":
        pts = [(6, 28), (14, 28), (18, 14), (24, 40), (30, 18), (36, 34),
               (40, 28), (46, 28)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            cv.line(bx + x0, by + y0, bx + x1, by + y1, color, 3)
        cv.hline(bx + 6, by + 46, 40, color, 2)
    elif kind == "leaf":
        cv.filled_circle(bx + 26, by + 22, 12, color)
        cv.line(bx + 26, by + 12, bx + 26, by + 32, WHITE, 2)
        cv.line(bx + 26, by + 32, bx + 26, by + 44, color, 3)
        cv.line(bx + 26, by + 34, bx + 36, by + 42, color, 2)


# ---------------------------------------------------------------------------
# Page layout
# ---------------------------------------------------------------------------

def render():
    cv = Canvas(W, H, PAPER)

    # Masthead
    cv.fill_rect(0, 0, W, 104, NAVY)
    title = "THE WORLD IN ONE PAGE"
    cv.text((W - text_width(title, 5)) // 2, 22, title, 5, WHITE, bold=True)
    sub = "FRIDAY, 4 DECEMBER 2026"
    cv.text((W - text_width(sub, 2)) // 2, 68, sub, 2, GOLD, bold=True)
    cv.fill_rect(0, 104, W, 4, GOLD)

    # Story grid: 2 columns x 3 rows
    margin, gap = 20, 14
    pw = (W - 2 * margin - gap) // 2          # 485
    ph = 278
    top = 124
    for idx, st in enumerate(STORIES):
        col = idx % 2
        row = idx // 2
        x0 = margin + col * (pw + gap)
        y0 = top + row * (ph + gap)
        color = st["color"]

        cv.fill_rect(x0, y0, pw, ph, WHITE)
        cv.rect_border(x0, y0, pw, ph, NAVY, 2)
        cv.fill_rect(x0, y0, 8, ph, color)

        # Tag band
        cv.fill_rect(x0 + 8, y0, pw - 8, 42, color)
        cv.text(x0 + 20, y0 + 13, st["tag"], 2, WHITE, bold=True)
        cv.filled_circle(x0 + pw - 28, y0 + 21, 15, WHITE)
        num = st["num"]
        cv.text(x0 + pw - 28 - text_width(num, 2) // 2, y0 + 14, num, 2,
                color, bold=True)

        # Pictogram box, top right of the body area
        ix, iy = x0 + pw - 64, y0 + 54
        cv.fill_rect(ix, iy, 52, 52, LIGHT)
        cv.rect_border(ix, iy, 52, 52, color, 2)
        draw_icon(cv, ix, iy, st["icon"], color)

        # Headline (max 3 lines, scale 2, bold)
        hl_lines = wrap(st["headline"], 31)
        hy = y0 + 56
        for ln in hl_lines[:3]:
            cv.text(x0 + 20, hy, ln, 2, INK, bold=True)
            hy += 18

        # Summary (scale 2, up to 4 lines)
        by = max(hy + 8, y0 + 118)
        for ln in wrap(st["summary"], 37)[:4]:
            cv.text(x0 + 20, by, ln, 2, INK)
            by += 18

        # Fact strip at the bottom
        cv.hline(x0 + 20, y0 + ph - 40, pw - 40, LIGHT, 2)
        cv.text(x0 + 20, y0 + ph - 30, st["fact"], 1, GREY, bold=True)

    # Footer
    foot = "SIX STORIES FROM ONE DAY - FRIDAY 4 DECEMBER 2026"
    cv.text((W - text_width(foot, 1)) // 2, 1000, foot, 1, GREY, bold=True)
    return cv


# ---------------------------------------------------------------------------
# PNG encoding (deterministic: zlib level 9, no ancillary chunks)
# ---------------------------------------------------------------------------

def png_bytes(cv):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]

    def chunk(typ, payload):
        out = struct.pack(">I", len(payload)) + typ + payload
        return out + struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def validate(path, data):
    """Runtime checks on the written file: PNG signature, 1024x1024 IHDR,
    size limit, and byte-identical re-render (determinism self-check)."""
    assert len(data) <= 1048576, "entry.png over 1 MiB: %d bytes" % len(data)
    with open(path, "rb") as f:
        on_disk = f.read()
    assert on_disk == data, "file on disk differs from rendered bytes"
    assert on_disk[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    w, h = struct.unpack(">II", on_disk[16:24])
    assert (w, h) == (1024, 1024), "wrong size: %dx%d" % (w, h)
    assert png_bytes(render()) == data, "re-render is not byte-identical"
    for st in STORIES:
        assert st["tag"] and st["headline"] and st["summary"], "empty story"
    print("validate: OK (1024x1024, %d bytes, deterministic)" % len(data))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(render())
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (path, len(data)))
    print("sha256 %s" % hashlib.sha256(data).hexdigest())
    validate(path, data)


if __name__ == "__main__":
    main()
