#!/usr/bin/env python3
"""THE WORLD TODAY -- Sunday, 6 December 2026.

A single newspaper-style front page summing up the world news of
Sunday 6 December 2026 (UTC), drawn entirely in code and written as
one PNG image to /output/entry.png.

Pure Python standard library only (math, os, struct, zlib). No Pillow,
no network, no external data: every story, every glyph and every scene
is embedded in this file.

Layout (1024 x 1024):
  masthead, one lead story with a large scene, eight smaller story
  cards in a 2 x 4 grid, each with its own small drawn scene, and a
  footer naming the day. Every story names its news source and the
  date 6 December 2026.

Run:  python3 main.py
Writes /output/entry.png (or $OUTPUT_DIR/entry.png when set).
The run is fully deterministic: the same input always yields the same
bytes.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- PNG
# Minimal PNG encoder: 8-bit RGB, no interlace, filter type 0 per row.
# CRCs and lengths are computed with struct/zlib, so the file is a
# valid PNG by construction.


def _chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(
        ">I", zlib.crc32(body) & 0xFFFFFFFF)


def encode_png(width, height, rgb):
    """rgb: bytes-like of width*height*3 bytes, row-major, top to bottom."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", idat)
            + _chunk(b"IEND", b""))


# ------------------------------------------------------------- Canvas
class Canvas:
    """A flat RGB canvas with simple vector drawing primitives."""

    def __init__(self, width, height, bg):
        self.w = width
        self.h = height
        self.px = bytearray(bg * (width * height))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = color

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:(i + (x1 - x0) * 3)] = color * (x1 - x0)

    def hline(self, x, y, w, color, t=1):
        self.rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.rect(x, y, t, h, color)

    def border(self, x, y, w, h, color, t=1):
        self.hline(x, y, w, color, t)
        self.hline(x, y + h - t, w, color, t)
        self.vline(x, y, h, color, t)
        self.vline(x + w - t, y, h, color, t)

    def line(self, x0, y0, x1, y1, color):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            self.set(x0, y0, color)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill:
                    if d <= r * r:
                        self.set(xx, yy, color)
                else:
                    if abs(math.sqrt(d) - r) < 0.9:
                        self.set(xx, yy, color)

    def triangle(self, x0, y0, x1, y1, x2, y2, color):
        """Filled triangle via scanline fill."""
        pts = sorted([(x0, y0), (x1, y1), (x2, y2)], key=lambda p: p[1])
        (ax, ay), (bx, by), (cx, cy) = pts
        for y in range(ay, cy + 1):
            if ay != by:
                t1 = (y - ay) / (by - ay) if by != ay else 0
                xa = ax + (bx - ax) * t1
            else:
                xa = ax
            if ay != cy:
                t2 = (y - ay) / (cy - ay) if cy != ay else 0
                xb = ax + (cx - ax) * t2
            else:
                xb = ax
            if y < by:
                x_start, x_end = xa, xb
            else:
                if by != cy:
                    t3 = (y - by) / (cy - by) if cy != by else 0
                    xc = bx + (cx - bx) * t3
                else:
                    xc = bx
                x_start, x_end = xc, xb
            lo, hi = sorted([int(round(x_start)), int(round(x_end))])
            self.rect(lo, y, hi - lo + 1, 1, color)

    def poly(self, points, color):
        """Filled convex polygon (fan from first vertex)."""
        for i in range(1, len(points) - 1):
            self.triangle(points[0][0], points[0][1],
                          points[i][0], points[i][1],
                          points[i + 1][0], points[i + 1][1], color)


# -------------------------------------------------------------- Font
# A 5x7 bitmap font, drawn from scratch for this page. Each glyph is
# seven rows of five bits, '1' = ink. Uppercase, lowercase, digits and
# punctuation are all covered; anything else renders as a blank.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
}

FONT.update({
    'a': ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    'b': ("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    'c': ("00000", "00000", "01110", "10000", "10000", "10001", "01110"),
    'd': ("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    'e': ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    'f': ("00110", "01001", "01000", "11110", "01000", "01000", "01000"),
    'g': ("00000", "01111", "10001", "10001", "01111", "00001", "01110"),
    'h': ("10000", "10000", "11110", "10001", "10001", "10001", "10001"),
    'i': ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    'j': ("00010", "00000", "00110", "00010", "00010", "00010", "01100"),
    'k': ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    'l': ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    'm': ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    'n': ("00000", "00000", "11110", "10001", "10001", "10001", "10001"),
    'o': ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    'p': ("00000", "11110", "10001", "10001", "11110", "10000", "10000"),
    'q': ("00000", "01111", "10001", "10001", "01111", "00001", "00001"),
    'r': ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    's': ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    't': ("01000", "01000", "11100", "01000", "01000", "01000", "00110"),
    'u': ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    'v': ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    'w': ("00000", "00000", "10001", "10101", "10101", "10101", "01010"),
    'x': ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    'y': ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    'z': ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '\u2013': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '\u2014': ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '$': ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    '#': ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    '*': ("00000", "10101", "01110", "11111", "01110", "10101", "00000"),
    '[': ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    ']': ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    '_': ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    '\u00b7': ("00000", "00000", "00000", "01100", "01100", "00000", "00000"),
    '\u2019': ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
})


# -------------------------------------------------------- Text drawing
def text_width(text, scale):
    """Pixel width of text at the given scale (advance 6 units per char)."""
    return len(text) * 6 * scale


def draw_text(cv, x, y, text, scale, color):
    """Draw text with its top-left corner at (x, y). Returns width used."""
    cx = x
    for ch in text:
        glyph = FONT.get(ch)
        if glyph is None:
            cx += 6 * scale
            continue
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == '1':
                    cv.rect(cx + col * scale, y + row * scale,
                            scale, scale, color)
        cx += 6 * scale
    return cx - x


def draw_text_centered(cv, cx, y, text, scale, color):
    w = text_width(text, scale)
    draw_text(cv, cx - w // 2, y, text, scale, color)


def wrap_text(text, max_width, scale):
    """Greedy word wrap; returns a list of lines fitting max_width px."""
    words = text.split(' ')
    lines, cur = [], ''
    for word in words:
        trial = word if not cur else cur + ' ' + word
        if text_width(trial, scale) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_para(cv, x, y, text, max_width, scale, color, line_gap=2):
    """Draw a wrapped paragraph; returns the y just below the last line."""
    line_h = 7 * scale + line_gap
    for line in wrap_text(text, max_width, scale):
        draw_text(cv, x, y, line, scale, color)
        y += line_h
    return y


# ------------------------------------------------------------- Palette
PAPER = bytes([247, 242, 231])   # newsprint cream
INK = bytes([26, 26, 26])       # near-black ink
RULE = bytes([120, 110, 95])     # thin rule grey-brown
RED = bytes([178, 34, 34])      # masthead accent / lead kicker
BLUE = bytes([31, 68, 120])     # deep blue for scenes
SKY = bytes([176, 208, 226])    # pale sky
GOLD = bytes([201, 162, 39])    # gold accent
GREY = bytes([90, 86, 78])      # secondary text
CARD = bytes([255, 253, 247])   # card background
GREEN = bytes([46, 110, 62])    # green accent
BROWN = bytes([122, 84, 52])    # brown accent
ORANGE = bytes([214, 110, 30])  # flame orange


def us_flag(cv, x, y, w, h):
    """A small US flag: red/white stripes, blue canton with star dots."""
    stripe = max(1, h // 13)
    for i in range(13):
        col = RED if i % 2 == 0 else CARD
        cv.rect(x, y + i * stripe, w, stripe, col)
    cw, ch = int(w * 0.4), stripe * 7
    cv.rect(x, y, cw, ch, BLUE)
    for r in range(4):
        for c in range(5):
            cv.circle(x + 6 + c * (cw - 10) // 4,
                      y + 5 + r * (ch - 9) // 3, 1, CARD)


def courthouse(cv, x, y, w, h):
    """A courthouse facade: pediment, columns, steps."""
    cv.rect(x, y + h // 2, w, h // 2, bytes([232, 226, 214]))
    cv.triangle(x, y + h // 2, x + w // 2, y, x + w, y + h // 2,
                bytes([210, 200, 178]))
    cv.circle(x + w // 2, y + h // 4, max(3, w // 14), GOLD)
    n = 5
    for i in range(n):
        cx = x + w * (i + 1) // (n + 1)
        cv.rect(cx - max(2, w // 60), y + h // 2, max(4, w // 30),
                h // 3, bytes([250, 248, 240]))
    cv.rect(x, y + h - h // 8, w, h // 8, bytes([200, 190, 170]))


def scene_lead(cv, x, y, w, h):
    """Lead scene: dawn sky over a courthouse with the US flag."""
    cv.rect(x, y, w, h, SKY)
    cv.circle(x + int(w * 0.78), y + int(h * 0.22), max(8, h // 9), GOLD)
    cv.rect(x, y + int(h * 0.62), w, h - int(h * 0.62),
            bytes([146, 168, 132]))
    courthouse(cv, x + int(w * 0.08), y + int(h * 0.30),
               int(w * 0.56), int(h * 0.62))
    us_flag(cv, x + int(w * 0.70), y + int(h * 0.28),
            int(w * 0.24), int(h * 0.30))
    cv.rect(x + int(w * 0.70) + 1, y + int(h * 0.28) + int(h * 0.30),
            2, int(h * 0.34), INK)


def scene_factory(cv, x, y, w, h):
    """Chemical plant: smokestacks, flame, smoke puffs."""
    cv.rect(x, y, w, h, bytes([214, 226, 232]))
    cv.rect(x, y + h * 3 // 5, w, h * 2 // 5, bytes([120, 118, 110]))
    cv.rect(x + w // 8, y + h // 4, w // 10, h * 3 // 5, BROWN)
    cv.rect(x + w // 3, y + h // 6, w // 10, h * 2 // 3, BROWN)
    cv.rect(x + w * 11 // 20, y + h // 3, w // 10, h // 2, BROWN)
    cv.circle(x + w // 8 + w // 20, y + h // 5, w // 16, bytes([235, 235, 235]))
    cv.circle(x + w // 3 + w // 20, y + h // 8, w // 14, bytes([235, 235, 235]))
    cv.triangle(x + w * 2 // 3, y + h * 3 // 5,
                x + w * 5 // 6, y + h * 3 // 5,
                x + w * 3 // 4, y + h // 3, ORANGE)
    cv.rect(x + w // 8, y + h * 4 // 5, w * 3 // 4, h // 12, GOLD)


def scene_compass(cv, x, y, w, h):
    """Intelligence briefing: compass rose over a map grid."""
    cv.rect(x, y, w, h, bytes([226, 232, 214]))
    for i in range(1, 5):
        cv.vline(x + w * i // 5, y, h, bytes([190, 200, 180]))
        cv.hline(x, y + h * i // 5, w, bytes([190, 200, 180]))
    cx, cy, r = x + w // 2, y + h // 2, min(w, h) // 3
    cv.circle(cx, cy, r, CARD)
    cv.circle(cx, cy, r, INK, fill=False)
    cv.triangle(cx, cy - r, cx - r // 3, cy, cx + r // 3, cy, RED)
    cv.triangle(cx, cy + r, cx - r // 3, cy, cx + r // 3, cy, BLUE)
    cv.triangle(cx - r, cy, cx, cy - r // 3, cx, cy + r // 3, BLUE)
    cv.triangle(cx + r, cy, cx, cy - r // 3, cx, cy + r // 3, BLUE)
    cv.circle(cx, cy, max(2, r // 6), GOLD)


def scene_marbles(cv, x, y, w, h):
    """Gambia votes with marbles: ballot box and rolling marbles."""
    cv.rect(x, y, w, h, bytes([240, 226, 200]))
    cv.rect(x + w // 6, y + h // 2, w * 2 // 3, h // 2, BROWN)
    cv.rect(x + w // 6, y + h // 2 - h // 10, w * 2 // 3, h // 10, INK)
    cv.rect(x + w // 3, y + h // 2 - h // 10, w // 6, h // 20, CARD)
    for i, col in enumerate([RED, BLUE, GREEN, GOLD, bytes([140, 60, 140])]):
        cv.circle(x + w // 6 + i * w // 6, y + h // 4, max(4, w // 16), col)
    cv.circle(x + w // 2, y + h * 7 // 10, max(4, w // 16), RED)


def scene_jet(cv, x, y, w, h):
    """Jet over the sea: delta wing silhouette above waves."""
    cv.rect(x, y, w, h, bytes([188, 214, 232]))
    cv.rect(x, y + h * 3 // 4, w, h // 4, bytes([52, 110, 150]))
    for i in range(4):
        cv.hline(x + (i % 2) * w // 6, y + h * 5 // 6 + (i // 2) * h // 12,
                 w // 3, bytes([255, 255, 255]))
    jx, jy = x + w // 2, y + h // 3
    cv.poly([(jx - w // 3, jy), (jx + w // 4, jy - h // 8),
             (jx + w // 3, jy), (jx + w // 4, jy + h // 8)], GREY)
    cv.triangle(jx + w // 12, jy - h // 10, jx + w // 4, jy - h // 4,
                jx + w // 4, jy, GREY)
    cv.circle(jx + w // 12, jy - h // 6, max(3, w // 24), ORANGE)
    cv.circle(jx + w // 12, jy - h // 6, max(1, w // 60), GOLD)


def scene_storm(cv, x, y, w, h):
    """Gaza storm: tent battered by wind and rain."""
    cv.rect(x, y, w, h, bytes([196, 206, 214]))
    cv.rect(x, y + h * 4 // 5, w, h // 5, bytes([150, 140, 120]))
    cv.triangle(x + w // 6, y + h * 4 // 5, x + w * 5 // 6, y + h * 4 // 5,
                x + w // 2, y + h // 3, bytes([232, 226, 210]))
    cv.line(x + w // 2, y + h // 3, x + w // 2, y + h * 4 // 5, INK)
    for i in range(6):
        rx = x + w // 8 + (i * w) // 7
        cv.line(rx, y + h // 8 + (i % 2) * h // 12,
                rx - w // 14, y + h // 4 + (i % 2) * h // 12, BLUE)
    cv.line(x + w // 8, y + h // 6, x + w // 3, y + h // 6, GREY)
    cv.line(x + w * 3 // 5, y + h // 5, x + w * 7 // 8, y + h // 5, GREY)


def scene_mine(cv, x, y, w, h):
    """Reko Diq mine: mountains, shaft headframe, truck."""
    cv.rect(x, y, w, h, bytes([232, 220, 196]))
    cv.triangle(x, y + h, x + w // 2, y + h // 5, x + w, y + h, BROWN)
    cv.triangle(x + w // 8, y + h * 3 // 5, x + w * 3 // 8, y + h // 4,
                x + w * 5 // 8, y + h * 3 // 5, bytes([240, 240, 240]))
    cv.rect(x + w // 8, y + h * 2 // 5, w // 16, h * 2 // 5, INK)
    cv.rect(x + w * 3 // 16, y + h * 2 // 5, w // 16, h * 2 // 5, INK)
    cv.line(x + w // 8, y + h * 2 // 5, x + w * 3 // 16, y + h * 2 // 5, INK)
    cv.rect(x + w * 5 // 8, y + h * 3 // 4, w // 4, h // 8, GOLD)
    cv.circle(x + w * 11 // 16, y + h * 7 // 8, max(3, w // 24), INK)
    cv.circle(x + w * 7 // 8, y + h * 7 // 8, max(3, w // 24), INK)


def scene_crowd(cv, x, y, w, h):
    """New York march: a crowd with a placard."""
    cv.rect(x, y, w, h, bytes([214, 224, 236]))
    cv.rect(x, y + h * 3 // 4, w, h // 4, bytes([120, 118, 110]))
    for i, col in enumerate([RED, BLUE, GREEN, GOLD, bytes([140, 60, 140]),
                             bytes([60, 120, 140])]):
        px = x + w // 10 + i * w // 7
        cv.circle(px, y + h // 2, max(4, w // 18), col)
        cv.rect(px - max(3, w // 24), y + h // 2 + max(4, w // 18),
                max(6, w // 12), h // 4, col)
    cv.rect(x + w // 3, y + h // 8, w // 3, h // 5, CARD)
    cv.border(x + w // 3, y + h // 8, w // 3, h // 5, INK)
    cv.vline(x + w // 2, y + h // 8 + h // 5, h // 2, INK)


def scene_chart(cv, x, y, w, h):
    """NYSE 23-hour trading: a rising chart and a clock."""
    cv.rect(x, y, w, h, bytes([226, 236, 224]))
    for i in range(1, 4):
        cv.hline(x, y + h * i // 4, w, bytes([190, 205, 190]))
    pts = [(x + w // 10, y + h * 3 // 4), (x + w * 3 // 10, y + h * 3 // 5),
           (x + w // 2, y + h * 2 // 3), (x + w * 7 // 10, y + h // 3),
           (x + w * 9 // 10, y + h // 5)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], GREEN)
        cv.line(a[0], a[1] + 1, b[0], b[1] + 1, GREEN)
    for px, py in pts:
        cv.circle(px, py, max(2, w // 30), GREEN)
    cx, cy, r = x + w * 5 // 6, y + h // 5, max(6, min(w, h) // 6)
    cv.circle(cx, cy, r, CARD)
    cv.circle(cx, cy, r, INK, fill=False)
    cv.line(cx, cy, cx, cy - r + 2, INK)
    cv.line(cx, cy, cx + r // 2, cy + r // 3, INK)


# ------------------------------------------------------------- Stories
# Every story below was first reported on Sunday 6 December 2026
# (UTC), each with the news source that reported it. Nothing here is
# invented: the facts are the verified research for this day's news.
# Stories dated 5 December were left out on purpose, so that every
# story on the page belongs to 6 December.
#
# (kicker, headline, deck, source line, scene function)
STORIES = [
    ("UNITED STATES · FORT HOOD",
     "Hasan executed by firing squad at Fort Hood",
     "The first US military execution in 65 years was carried out at "
     "Fort Hood, Texas, ending a long-delayed sentence.",
     "AP · NBC · Reuters — 6 Dec 2026", scene_lead),
    ("UKRAINE · WAR",
     "Ukraine hits chemical plant in Tver",
     "Ukraine struck the Redkino chemical plant in Tver.",
     "Kyiv Independent — 6 Dec 2026", scene_factory),
    ("UNITED STATES · INTELLIGENCE",
     "CIA: no Iran deal needed; focus shifts to Cuba",
     "Ratcliffe: no Iran deal needed; focus now turns to Cuba.",
     "TASS — 6 Dec 2026", scene_compass),
    ("GAMBIA · ELECTION",
     "Gambia votes with marbles; Barrow leads",
     "Gambians voted with marbles; early counts put Barrow at 49%.",
     "AP · Reuters — 6 Dec 2026", scene_marbles),
    ("STRAIT OF HORMUZ",
     "F-16 down in the Gulf; friendly fire probed",
     "A US F-16 fell in the Strait of Hormuz; pilot rescued.",
     "CNN — 6 Dec 2026", scene_jet),
    ("GAZA · STORM",
     "Gaza storm wrecks 103,630 tents",
     "A winter storm damaged 103,630 tents, exposing 220,000 people.",
     "Gaza Media Office — 6 Dec 2026", scene_storm),
    ("PAKISTAN · REKO DIQ",
     "Mine attack in Pakistan kills eight",
     "Gunmen hit the Reko Diq mine site, killing eight people.",
     "AP · CNN — 6 Dec 2026", scene_mine),
    ("NEW YORK · PROTEST",
     "Thousands march for chef Jacky Liang",
     "Thousands marched in New York for chef Jacky Liang.",
     "Al Jazeera — 6 Dec 2026", scene_crowd),
    ("WALL STREET",
     "US exchanges go 23 hours a day",
     "US stock exchanges begin trading 23 hours a day tonight.",
     "NYSE · WSJ — 6 Dec 2026", scene_chart),
]

W, H = 1024, 1024
MARGIN = 26
CONTENT_W = W - 2 * MARGIN


def draw_masthead(cv):
    y = MARGIN
    cv.hline(MARGIN, y, CONTENT_W, INK, 3)
    draw_text_centered(cv, W // 2, y + 10, "THE WORLD TODAY", 7, INK)
    draw_text_centered(cv, W // 2, y + 66,
                       "SUNDAY, 6 DECEMBER 2026", 2, RED)
    draw_text_centered(cv, W // 2, y + 88,
                       "WORLD NEWS IN ONE PAGE", 2, GREY)
    cv.hline(MARGIN, y + 110, CONTENT_W, INK, 2)
    cv.hline(MARGIN, y + 114, CONTENT_W, INK, 1)
    return y + 124


def draw_lead(cv, y, story):
    kicker, headline, deck, source, scene = story
    h = 268
    cv.rect(MARGIN, y, CONTENT_W, h, CARD)
    cv.border(MARGIN, y, CONTENT_W, h, INK)
    cv.rect(MARGIN, y, CONTENT_W, 4, RED)
    tx = MARGIN + 18
    tw = 600
    draw_text(cv, tx, y + 16, kicker, 2, RED)
    hy = y + 38
    for line in wrap_text(headline, tw, 4)[:2]:
        draw_text(cv, tx, hy, line, 4, INK)
        hy += 32
    dy = draw_para(cv, tx, hy + 10, deck, tw, 2, INK)
    draw_text(cv, tx, dy + 12, source, 2, GREY)
    sx = MARGIN + CONTENT_W - 318
    scene(cv, sx, y + 16, 300, h - 32)
    cv.border(sx, y + 16, 300, h - 32, INK)
    return y + h


def draw_card(cv, x, y, w, h, story):
    kicker, headline, deck, source, scene = story
    cv.rect(x, y, w, h, CARD)
    cv.border(x, y, w, h, INK)
    sw = 84
    scene(cv, x + 1, y + 1, sw, h - 2)
    cv.vline(x + sw + 1, y, h, RULE)
    tx = x + sw + 12
    tw = w - sw - 24
    draw_text(cv, tx, y + 10, kicker, 2, RED)
    hy = y + 28
    for line in wrap_text(headline, tw, 2)[:2]:
        draw_text(cv, tx, hy, line, 2, INK)
        hy += 16
    dy = draw_para(cv, tx, hy + 4, deck, tw, 2, INK)
    draw_text(cv, tx, y + h - 18, source, 2, GREY)
    return dy


def draw_footer(cv, y):
    cv.hline(MARGIN, y, CONTENT_W, INK, 2)
    draw_para(cv, MARGIN, y + 10,
              "All stories first reported Sunday 6 December 2026 (UTC). "
              "Sources: AP, Reuters, CNN, NBC, Kyiv Independent, TASS, "
              "Al Jazeera, NYSE, WSJ.",
              CONTENT_W, 2, GREY)
    return y + 44


def render():
    cv = Canvas(W, H, PAPER)
    y = draw_masthead(cv)
    y = draw_lead(cv, y + 12, STORIES[0])
    y += 12
    card_w = (CONTENT_W - 12) // 2
    card_h = 124
    for row in range(4):
        for col in range(2):
            idx = 1 + row * 2 + col
            x = MARGIN + col * (card_w + 12)
            draw_card(cv, x, y, card_w, card_h, STORIES[idx])
        y += card_h + 10
    y = draw_footer(cv, y + 2)
    assert y <= H, "layout overflow: %d > %d" % (y, H)
    return encode_png(W, H, bytes(cv.px))


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    # Never delete /output itself and never chmod it: just create it
    # if it is missing, then write the file inside it.
    os.makedirs(out_dir, exist_ok=True)
    data = render()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)
    print("wrote %s (%d bytes)" % (path, len(data)))


if __name__ == "__main__":
    main()
