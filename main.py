#!/usr/bin/env python3
"""A Cat Secretly Running a Christmas Bakery -- pure stdlib rasterizer + PNG.

No third-party modules. Draws at 2x then box-downsamples to 1024x1024.
"""
import math
import os
import struct

W = H = 1024
SS = 2
DW, DH = W * SS, H * SS

# ---------------------------------------------------------------- palette
WALL_T = (18, 52, 54)
WALL_B = (40, 96, 90)
FLOOR_A = (56, 40, 34)
FLOOR_B = (76, 54, 44)
FRAME = (86, 58, 44)
FRAME_HI = (120, 84, 60)
SKY_T = (10, 16, 40)
SKY_B = (26, 40, 76)
NAVY = (16, 26, 56)
MOON = (246, 242, 214)
SNOW = (240, 248, 252)
BRICK = (108, 60, 50)
BRICK_D = (86, 46, 40)
BRICK_HI = (128, 74, 60)
IRON = (52, 44, 46)
GLOWY = (255, 196, 96)
GLOWO = (255, 146, 52)
ORANGE = (236, 150, 66)
ORANGE_D = (206, 114, 44)
ORANGE_L = (250, 178, 96)
STRIPE = (176, 92, 38)
CREAM = (252, 238, 212)
CREAM_D = (228, 206, 174)
WHITE = (253, 252, 248)
WHITE_D = (219, 222, 228)
PINK = (244, 158, 166)
PINK_D = (214, 118, 130)
RED = (188, 42, 46)
RED_D = (146, 28, 36)
RED_L = (222, 74, 62)
GREEN = (46, 118, 62)
GREEN_D = (30, 82, 48)
GREEN_L = (74, 148, 74)
GOLD = (242, 190, 84)
GOLD_D = (204, 148, 52)
BROWN = (140, 88, 54)
BROWN_D = (104, 62, 40)
DOUGH = (206, 146, 78)
INK = (38, 26, 30)
EYE = (86, 196, 108)
EYE_D = (44, 146, 78)


def mix(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


# ---------------------------------------------------------------- raster
class Canvas:
    def __init__(self):
        self.buf = bytearray(DW * DH * 3)
        self.S = SS

    # -- raw span -----------------------------------------------------
    def span(self, y, xa, xb, color, alpha=255):
        if xb < xa:
            return
        n = xb - xa + 1
        off = (y * DW + xa) * 3
        if alpha >= 255:
            self.buf[off:off + n * 3] = bytes(color) * n
            return
        buf = self.buf
        r, g, b = color
        ia = 255 - alpha
        for i in range(off, off + n * 3, 3):
            buf[i] = (buf[i] * ia + r * alpha) // 255
            buf[i + 1] = (buf[i + 1] * ia + g * alpha) // 255
            buf[i + 2] = (buf[i + 2] * ia + b * alpha) // 255

    # -- filled polygon (even-odd scanline) ---------------------------
    def poly(self, pts, color, alpha=255):
        s = self.S
        dev = [(x * s, y * s) for x, y in pts]
        n = len(dev)
        ys = [p[1] for p in dev]
        y0 = max(0, int(min(ys)))
        y1 = min(DH - 1, int(max(ys)))
        edges = []
        for i in range(n):
            x1, y1p = dev[i]
            x2, y2p = dev[(i + 1) % n]
            if y1p == y2p:
                continue
            if y1p > y2p:
                x1, y1p, x2, y2p = x2, y2p, x1, y1p
            edges.append((y1p, y2p, x1, (x2 - x1) / (y2p - y1p)))
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for ey0, ey1, ex0, sl in edges:
                if ey0 <= yc < ey1:
                    xs.append(ex0 + (yc - ey0) * sl)
            if len(xs) < 2:
                continue
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                a = max(0, int(math.ceil(xs[i] - 0.5)))
                b = min(DW - 1, int(math.floor(xs[i + 1] - 0.5)))
                if b >= a:
                    self.span(y, a, b, color, alpha)

    # -- ellipse (optionally rotated) ---------------------------------
    def ell(self, cx, cy, rx, ry, color, alpha=255, ang=0.0):
        s = self.S
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        if rx <= 0 or ry <= 0:
            return
        ca, sa = math.cos(ang), math.sin(ang)
        ext = max(rx, ry) + 2
        x0 = max(0, int(cx - ext)); x1 = min(DW - 1, int(cx + ext))
        y0 = max(0, int(cy - ext)); y1 = min(DH - 1, int(cy + ext))
        inv_rx2 = 1.0 / (rx * rx); inv_ry2 = 1.0 / (ry * ry)
        for y in range(y0, y1 + 1):
            dy = y + 0.5 - cy
            row = (y * DW) * 3
            # cached per row: solve implicitly for span
            if abs(dy) > ext:
                continue
            for x in range(x0, x1 + 1):
                dx = x + 0.5 - cx
                if ang:
                    ux = dx * ca + dy * sa
                    uy = -dx * sa + dy * ca
                else:
                    ux, uy = dx, dy
                if ux * ux * inv_rx2 + uy * uy * inv_ry2 <= 1.0:
                    o = row + x * 3
                    buf = self.buf
                    if alpha >= 255:
                        buf[o] = color[0]; buf[o + 1] = color[1]; buf[o + 2] = color[2]
                    else:
                        ia = 255 - alpha
                        buf[o] = (buf[o] * ia + color[0] * alpha) // 255
                        buf[o + 1] = (buf[o + 1] * ia + color[1] * alpha) // 255
                        buf[o + 2] = (buf[o + 2] * ia + color[2] * alpha) // 255

    def ell_fast(self, cx, cy, rx, ry, color, alpha=255, ang=0.0):
        """Scanline ellipse fill; faster than per-pixel for unrotated shapes."""
        if ang:
            return self.ell(cx, cy, rx, ry, color, alpha, ang)
        s = self.S
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        if rx <= 0 or ry <= 0:
            return
        y0 = max(0, int(cy - ry)); y1 = min(DH - 1, int(cy + ry))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) > 1.0:
                continue
            hw = rx * math.sqrt(1.0 - dy * dy)
            a = int(math.ceil(cx - hw - 0.5))
            b = int(math.floor(cx + hw - 0.5))
            a = max(0, a); b = min(DW - 1, b)
            if b >= a:
                self.span(y, a, b, color, alpha)

    # -- capsule / thick segment --------------------------------------
    def cap(self, x0, y0, x1, y1, r, color, alpha=255):
        s = self.S
        x0, y0, x1, y1, r = x0 * s, y0 * s, x1 * s, y1 * s, r * s
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        bx0 = max(0, int(min(x0, x1) - r - 1)); bx1 = min(DW - 1, int(max(x0, x1) + r + 1))
        by0 = max(0, int(min(y0, y1) - r - 1)); by1 = min(DH - 1, int(max(y0, y1) + r + 1))
        r2 = r * r
        buf = self.buf
        ia = 255 - alpha
        for y in range(by0, by1 + 1):
            py = y + 0.5
            row = (y * DW) * 3
            for x in range(bx0, bx1 + 1):
                px = x + 0.5
                if L2 > 1e-9:
                    t = ((px - x0) * dx + (py - y0) * dy) / L2
                    if t < 0.0:
                        t = 0.0
                    elif t > 1.0:
                        t = 1.0
                    qx = x0 + t * dx - px
                    qy = y0 + t * dy - py
                else:
                    qx = x0 - px; qy = y0 - py
                if qx * qx + qy * qy <= r2:
                    o = row + x * 3
                    if alpha >= 255:
                        buf[o] = color[0]; buf[o + 1] = color[1]; buf[o + 2] = color[2]
                    else:
                        buf[o] = (buf[o] * ia + color[0] * alpha) // 255
                        buf[o + 1] = (buf[o + 1] * ia + color[1] * alpha) // 255
                        buf[o + 2] = (buf[o + 2] * ia + color[2] * alpha) // 255

    def line(self, pts, width, color, alpha=255):
        r = width * 0.5
        for i in range(len(pts) - 1):
            self.cap(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, color, alpha)

    def loop(self, pts, width, color, alpha=255):
        self.line(pts + [pts[0], pts[1]], width, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=255):
        self.poly([(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
                   (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)],
                  color, alpha)

    def rrect_out(self, x0, y0, x1, y1, r, width, color, alpha=255):
        pts = [(x1 - r, y0), (x1, y0 + r), (x1, y1 - r), (x1 - r, y1),
               (x0 + r, y1), (x0, y1 - r), (x0, y0 + r), (x0 + r, y0)]
        self.loop(pts, width, color, alpha)

    # -- soft radial glow ---------------------------------------------
    def glow(self, cx, cy, rx, ry, color, alpha, power=2.0):
        s = self.S
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        x0 = max(0, int(cx - rx)); x1 = min(DW - 1, int(cx + rx))
        y0 = max(0, int(cy - ry)); y1 = min(DH - 1, int(cy + ry))
        buf = self.buf
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            row = (y * DW) * 3
            for x in range(x0, x1 + 1):
                dx = (x + 0.5 - cx) / rx
                d2 = dx * dx + dy * dy
                if d2 >= 1.0:
                    continue
                f = (1.0 - d2) ** power
                a = int(alpha * f)
                if a <= 0:
                    continue
                o = row + x * 3
                ia = 255 - a
                buf[o] = (buf[o] * ia + color[0] * a) // 255
                buf[o + 1] = (buf[o + 1] * ia + color[1] * a) // 255
                buf[o + 2] = (buf[o + 2] * ia + color[2] * a) // 255

    # -- output -------------------------------------------------------
    def finish(self):
        s = SS
        out = bytearray(W * H * 3)
        buf = self.buf
        for y in range(H):
            r0 = (y * s) * DW * 3
            r1 = r0 + DW * 3
            dst = y * W * 3
            nxt = DW * 3
            for x in range(W):
                o = r0 + x * s * 3
                p = (buf[o] + buf[o + 3] + buf[o + nxt] + buf[o + nxt + 3]) >> 2
                q = (buf[o + 1] + buf[o + 4] + buf[o + nxt + 1] + buf[o + nxt + 4]) >> 2
                t = (buf[o + 2] + buf[o + 5] + buf[o + nxt + 2] + buf[o + nxt + 5]) >> 2
                d = dst + x * 3
                out[d] = p; out[d + 1] = q; out[d + 2] = t
        return out


# ---------------------------------------------------------------- geometry
def bez3(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
                    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]))
    return out


def arc(cx, cy, rx, ry, a0, a1, n=48):
    out = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        out.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return out


def arch(x0, y0, x1, y1, spring):
    """Closed arch outline: rectangle sides with a semicircular top."""
    cx = (x0 + x1) * 0.5
    r = (x1 - x0) * 0.5
    pts = [(x0, y1), (x0, spring)]
    pts += arc(cx, spring, r, r, math.pi, 2 * math.pi, 40)
    pts += [(x1, y1)]
    return pts


def star4(cx, cy, r):
    d = r * 0.30
    return [(cx, cy - r), (cx + d, cy - d), (cx + r, cy), (cx + d, cy + d),
            (cx, cy + r), (cx - d, cy + d), (cx - r, cy), (cx - d, cy - d)]


# ---------------------------------------------------------------- background
def draw_walls(c):
    # vertical gradient wall
    for i in range(0, 1024, 4):
        t = i / 1024.0
        c.rrect(-2, i, 1026, i + 4, 0.01, mix(WALL_T, WALL_B, t * t))
    # floor
    c.poly([(-20, 940), (1044, 940), (1044, 1040), (-20, 1040)], FLOOR_A)
    for i in range(14):
        x = -40 + i * 84
        c.poly([(x, 940), (x + 54, 940), (x + 20, 1040), (x - 46, 1040)],
               FLOOR_A if i % 2 else mix(FLOOR_A, FLOOR_B, 0.5))
    # skirting board
    c.rrect(-20, 908, 1044, 952, 4, FRAME)
    c.rrect(-20, 908, 1044, 918, 3, FRAME_HI)
    # wainscot panels on far left/right
    for x in (18, 88):
        c.rrect(x, 700, x + 58, 900, 6, (34, 82, 78))
        c.rrect_out(x, 700, x + 58, 900, 6, 4, (26, 66, 64))


def draw_window(c):
    # big arched window upper-right
    w0, w1, wt, wb = 700, 1000, 92, 470
    outline = arch(w0, wt, w1, wb, 210)
    # outer frame
    c.poly(arch(w0 - 26, wt - 24, w1 + 26, wb, 194), FRAME)
    c.poly(arch(w0 - 16, wt - 14, w1 + 16, wb, 202), FRAME_HI)
    # sky
    c.poly(outline, SKY_T)
    for i in range(6):
        t = i / 6.0
        c.poly(arch(w0 + i * 2, wt + i * 14, w1 - i * 2, wb, 210 + i * 8),
               mix(SKY_T, SKY_B, 0.18 + t * 0.14), 150)
    # moon
    c.glow(918, 176, 78, 78, (255, 246, 208), 60, 2.0)
    c.ell_fast(918, 176, 32, 32, MOON)
    c.ell_fast(904, 168, 30, 30, mix(SKY_T, SKY_B, 0.25))
    c.ell_fast(930, 186, 8, 8, (232, 226, 196), 90)
    c.ell_fast(922, 162, 5, 5, (232, 226, 196), 70)
    # stars
    for (sx, sy, sr) in ((746, 148, 7), (782, 196, 5), (966, 250, 6), (720, 226, 4),
                         (860, 130, 4), (990, 330, 5), (760, 330, 3.5), (952, 388, 4)):
        c.poly(star4(sx, sy, sr * 2.0), (255, 250, 214), 210)
        c.ell_fast(sx, sy, sr * 0.55, sr * 0.55, (255, 255, 240))
    # snowflakes outside
    fl = [(740, 180, 3.4), (800, 250, 2.6), (860, 200, 3.0), (900, 300, 2.4),
          (760, 300, 2.2), (830, 340, 3.2), (940, 230, 2.2), (980, 420, 2.6),
          (712, 380, 2.4), (866, 430, 2.2), (924, 350, 1.9), (798, 420, 2.0),
          (718, 268, 1.8), (888, 268, 1.6), (960, 190, 1.8)]
    for (fx, fy, fr) in fl:
        c.ell_fast(fx, fy, fr, fr * 0.92, SNOW, 195)
    # night sill snow build-up inside frame bottom
    c.poly([(714, 452), (986, 452), (986, 470), (714, 470)], (198, 214, 230), 120)
    # glazing bars
    c.cap(850, 84, 850, 470, 5.0, FRAME)
    c.cap(700, 262, 1000, 262, 5.0, FRAME)
    c.cap(700, 268, 1000, 268, 2.0, FRAME_HI, 120)
    # frost corners
    for (fx, fy, sx, sy) in ((706, 92, 1, 1), (994, 92, -1, 1), (994, 462, -1, -1), (706, 462, 1, -1)):
        c.ell_fast(fx + sx * 34, fy + sy * 30, 62, 54, (222, 238, 248), 70)
        c.ell_fast(fx + sx * 20, fy + sy * 18, 34, 30, (240, 250, 255), 80)
    # inner mullion outline
    c.loop([(w0, wb), (w0, 210)] + arc(850, 210, 150, 150, math.pi, 2 * math.pi, 44) + [(w1, wb)],
           6.0, INK, 190)
    # sill
    c.rrect(684, 466, 1016, 500, 6, FRAME)
    c.rrect(684, 466, 1016, 476, 5, FRAME_HI)
    c.rrect(690, 500, 1010, 512, 4, (64, 44, 36))


def draw_fairy_lights(c):
    # swag across the top
    wire = bez3((92, 74), (330, 150), (700, 150), (960, 70), 30)
    c.line(wire, 3.0, (30, 40, 40), 200)
    cols = [RED_L, GOLD, GREEN_L, GOLD, RED_L, GREEN_L, GOLD]
    for i, p in enumerate(wire):
        if i % 4 != 1:
            continue
        col = cols[(i // 4) % len(cols)]
        c.glow(p[0], p[1] + 6, 30, 30, mix(col, (255, 240, 190), 0.35), 85, 2.2)
        c.cap(p[0], p[1], p[0], p[1] + 7, 1.6, (46, 52, 52))
        c.ell_fast(p[0], p[1] + 16, 7.5, 10.5, col)
        c.ell_fast(p[0] - 2, p[1] + 13, 3.0, 4.4, mix(col, WHITE, 0.62))
    # second swag right side lower
    wire2 = bez3((690, 96), (790, 148), (900, 150), (1000, 108), 18)
    c.line(wire2, 2.4, (30, 40, 40), 170)
    for i, p in enumerate(wire2):
        if i % 5 != 2:
            continue
        col = cols[(i // 5) % len(cols)]
        c.glow(p[0], p[1] + 5, 22, 22, mix(col, (255, 240, 190), 0.4), 80, 2.2)
        c.ell_fast(p[0], p[1] + 12, 6, 8.4, col)
        c.ell_fast(p[0] - 1.6, p[1] + 10, 2.4, 3.4, mix(col, WHITE, 0.6))


def draw_wreath(c):
    cx, cy, r = 168, 250, 92
    # berries behind
    for a in range(0, 360, 26):
        rad = math.radians(a)
        c.ell_fast(cx + r * math.cos(rad) * 0.98, cy + r * math.sin(rad) * 0.98,
                   15, 15, GREEN_D)
    # leaf ring
    for i in range(64):
        a = i / 64.0 * math.tau
        rr = r + math.sin(a * 5) * 8
        lx, ly = cx + rr * math.cos(a), cy + rr * math.sin(a)
        c.ell_fast(lx, ly, 20, 12, GREEN if i % 2 else GREEN_L, 255, ang=a + 0.5)
    for i in range(40):
        a = (i + 0.5) / 40.0 * math.tau
        rr = r - 14 + math.cos(a * 4) * 6
        lx, ly = cx + rr * math.cos(a), cy + rr * math.sin(a)
        c.ell_fast(lx, ly, 15, 9, GREEN_D if i % 2 else GREEN, 255, ang=a - 0.6)
    # hole
    c.ell_fast(cx, cy, r - 26, r - 26, (26, 74, 66), 240)
    c.ell_fast(cx, cy - 4, r - 34, r - 34, (22, 62, 56), 200)
    # berries
    for (bx, by) in ((cx - 44, cy + 40), (cx - 26, cy + 58), (cx + 30, cy - 46),
                     (cx + 46, cy - 22), (cx - 52, cy - 34)):
        c.ell_fast(bx, by, 7.5, 7.5, RED)
        c.ell_fast(bx - 2.2, by - 2.4, 3.0, 3.0, RED_L)
    # bow at bottom
    c.poly([(cx - 6, cy + r - 8), (cx - 62, cy + r - 34), (cx - 66, cy + r + 12),
            (cx - 8, cy + r + 6)], RED_D)
    c.poly([(cx + 6, cy + r - 8), (cx + 62, cy + r - 34), (cx + 66, cy + r + 12),
            (cx + 8, cy + r + 6)], RED)
    c.poly([(cx - 4, cy + r + 2), (cx - 30, cy + r + 62), (cx - 12, cy + r + 58),
            (cx + 2, cy + r + 8)], RED_D)
    c.poly([(cx + 4, cy + r + 2), (cx + 30, cy + r + 62), (cx + 12, cy + r + 58),
            (cx - 2, cy + r + 8)], RED)
    c.ell_fast(cx, cy + r, 16, 15, RED_L)
    c.ell_fast(cx - 4, cy + r - 4, 7, 6, mix(RED_L, WHITE, 0.35))


def draw_door_sign(c):
    # hanging blank sign, tilted, on the left
    c.cap(96, 300, 96, 352, 2.5, (60, 48, 40))
    c.cap(196, 300, 196, 352, 2.5, (60, 48, 40))
    c.poly([(96, 292), (108, 300), (96, 308)], (150, 120, 82))
    c.poly([(196, 292), (196, 308), (184, 300)], (150, 120, 82))
    c.poly([(112, 528), (214, 546), (200, 664), (98, 646)], (46, 86, 62), 220)
    # board
    c.poly([(108, 356), (206, 380), (192, 520), (96, 496)], (232, 204, 152))
    c.poly([(96, 496), (192, 520), (190, 532), (94, 508)], (198, 166, 116))
    c.poly([(108, 356), (206, 380), (204, 392), (106, 368)], (250, 226, 180))
    c.loop([(108, 356), (206, 380), (192, 520), (96, 496)], 7.0, (74, 50, 36))
    c.poly([(124, 390), (140, 394), (132, 424), (116, 420)], (214, 184, 134), 160)
    # nail heads
    c.ell_fast(112, 366, 5, 5, (150, 122, 84))
    c.ell_fast(196, 388, 5, 5, (150, 122, 84))


# ---------------------------------------------------------------- oven
def draw_oven(c):
    # glow halo on floor and wall (measured before: wall beside the mouth sat
    # at the same luminance as the far wall, so the halo needs real amplitude)
    c.glow(182, 706, 330, 280, (255, 138, 48), 66, 2.2)
    c.glow(182, 744, 235, 150, GLOWY, 92, 2.0)
    c.glow(160, 782, 92, 92, (255, 232, 170), 96, 1.7)
    # chimney
    c.poly([(206, 176), (256, 176), (256, 470), (206, 470)], IRON)
    c.poly([(206, 176), (218, 176), (218, 470), (206, 470)], (74, 64, 64))
    c.rrect(196, 166, 268, 188, 4, (72, 60, 60))
    c.rrect(196, 166, 268, 172, 3, (96, 82, 80))
    # brick body
    c.rrect(22, 470, 300, 912, 8, BRICK_D)
    c.rrect(30, 478, 292, 906, 6, BRICK)
    # brick courses
    for i, y in enumerate(range(486, 900, 30)):
        c.rrect(30, y, 292, y + 2.6, 1, BRICK_D, 130)
        off = 0 if i % 2 else 34
        for x in range(30 + off, 292, 68):
            c.rrect(x, y, x + 2.4, y + 30, 1, BRICK_D, 110)
    # brick highlight dabs
    for (x, y) in ((56, 520), (150, 560), (232, 510), (76, 620), (250, 660), (110, 700)):
        c.ell_fast(x, y, 15, 7, BRICK_HI, 90)
    # oven mouth arch
    om = arch(74, 596, 248, 858, 700)
    c.poly(arch(60, 580, 262, 862, 686), (66, 40, 34))
    c.poly(om, (48, 28, 26))
    # fire interior: four nested arches climbing to near-white hot core
    inner = arch(86, 610, 236, 848, 712)
    c.poly(inner, (238, 104, 40))
    c.poly(arch(94, 626, 228, 848, 726), (255, 158, 56))
    c.poly(arch(104, 660, 218, 848, 748), (255, 204, 104))
    c.poly(arch(118, 700, 204, 848, 766), (255, 234, 166))
    c.poly(arch(128, 744, 194, 848, 790), (255, 246, 208))
    # glowing floor slab of the oven
    c.poly([(96, 846), (226, 846), (232, 858), (90, 858)], (255, 210, 130), 200)
    # tray with loaves/croissants
    c.rrect(104, 792, 216, 806, 4, (86, 74, 66))
    c.rrect(104, 786, 216, 796, 4, (132, 118, 104))
    for i, bx in enumerate((118, 146, 174, 200)):
        c.ell_fast(bx, 780, 13, 10, DOUGH)
        c.ell_fast(bx - 3, 776, 7, 5, (232, 178, 108))
    for (bx, by) in ((104, 706), (206, 700), (150, 668)):
        c.ell_fast(bx, by, 15, 11, (196, 120, 60), 65)
    # heat curls
    c.line(bez3((150, 690), (168, 660), (132, 636), (152, 606), 18), 4.0, (255, 226, 160), 150)
    c.line(bez3((186, 700), (204, 672), (170, 650), (188, 622), 18), 3.4, (255, 226, 160), 130)
    # arch lip brick edging
    c.loop(arch(74, 596, 248, 858, 700), 8.0, (78, 44, 38))
    c.loop(arch(80, 604, 242, 858, 706), 3.0, (124, 68, 56), 150)
    # bloom spilling out of the mouth over the brick lip and the wall beside it
    c.glow(160, 750, 152, 132, (255, 208, 130), 104, 1.9)
    c.glow(160, 796, 84, 74, (255, 240, 196), 78, 1.6)
    # stovetop / hob at top
    c.rrect(16, 438, 306, 476, 8, (58, 50, 52))
    c.rrect(16, 438, 306, 448, 6, (86, 76, 78))
    c.ell_fast(160, 452, 46, 10, (44, 38, 40))
    c.ell_fast(160, 451, 30, 6, (26, 22, 24))
    # left hob kettle
    c.ell_fast(70, 430, 34, 26, (72, 66, 68))
    c.rrect(56, 402, 84, 428, 6, (86, 80, 84))
    c.cap(88, 418, 112, 406, 5, (72, 66, 68))
    c.ell_fast(70, 402, 14, 5, (54, 48, 50))
    # shelf above oven
    c.rrect(10, 396, 322, 412, 4, FRAME)
    c.rrect(10, 396, 322, 402, 3, FRAME_HI)
    c.cap(34, 396, 34, 470, 3.0, (52, 34, 28), 120)
    # jars
    for (jx, jw, jh, col) in ((40, 40, 56, (214, 178, 122)), (92, 34, 44, (186, 90, 74)),
                              (136, 30, 38, (140, 170, 120))):
        jy = 396 - jh
        c.rrect(jx, jy, jx + jw, 396, 4, col)
        c.rrect(jx + 3, jy + 4, jx + jw - 3, 392, 3, mix(col, WHITE, 0.22))
        c.rrect(jx - 3, jy - 9, jx + jw + 3, jy + 1, 3, (108, 80, 56))
        c.rrect(jx - 3, jy - 9, jx + jw + 3, jy - 5, 2, (140, 106, 74))
        c.cap(jx + 5, jy + 12, jx + 5, 386, 3, WHITE, 60)
    # potted poinsettia
    c.poly([(196, 396), (196, 348), (244, 348), (244, 396)], (168, 92, 62))
    c.rrect(192, 340, 248, 356, 4, (148, 78, 52))
    for a in (-1.5, -0.6, 0.3, 1.2, 2.6):
        c.ell_fast(220 + 26 * math.cos(a), 322 + 20 * math.sin(a), 20, 11, RED, 255, ang=a)
    for a in (-1.2, 0.1, 1.4, 2.8, 3.9):
        c.ell_fast(220 + 20 * math.cos(a), 328 + 15 * math.sin(a), 13, 8, RED_L, 255, ang=a)
    for a in (-1.9, 0.6, 2.2, 3.6):
        c.ell_fast(220 + 24 * math.cos(a), 340 + 14 * math.sin(a), 12, 6.5, GREEN, 255, ang=a)
    for (bx, by) in ((214, 318), (226, 324), (219, 332)):
        c.ell_fast(bx, by, 3.4, 3.4, GOLD)
    # hanging hook ornament
    c.cap(96, 300, 96, 388, 1.6, (60, 48, 40), 150)
    c.ell_fast(96, 392, 9, 9, GOLD_D)
    c.ell_fast(93, 389, 4, 4, GOLD)

# ---------------------------------------------------------------- counter
def draw_counter(c):
    # warm floor light pool from the oven
    c.glow(200, 956, 260, 60, ORANGE, 34, 2.0)
    # counter top
    c.poly([(-10, 770), (1034, 770), (1034, 866), (-10, 866)], (122, 82, 58))
    c.poly([(-10, 770), (1034, 770), (1034, 800), (-10, 800)], (160, 108, 74))
    c.poly([(-10, 800), (1034, 800), (1034, 812), (-10, 812)], (144, 96, 66), 160)
    # wood grain
    for i in range(9):
        y = 776 + i * 10
        c.cap(-10, y, 1034, y + 3, 1.6, (108, 70, 50), 70)
    # top edge lip
    c.rrect(-10, 764, 1034, 776, 3, (176, 122, 86))
    # red counter front
    c.poly([(-10, 866), (1034, 866), (1034, 1016), (-10, 1016)], RED_D)
    c.poly([(-10, 866), (1034, 866), (1034, 884), (-10, 884)], RED)
    # vertical panelling
    for x in range(30, 1034, 132):
        c.rrect(x, 890, x + 96, 1006, 6, (158, 34, 40))
        c.rrect_out(x, 890, x + 96, 1006, 6, 5, (126, 24, 30))
        c.rrect(x + 6, 894, x + 90, 902, 3, (186, 52, 50), 120)
    # garland swag across the front
    sag = [(x, 872 + 40 * math.sin((x - 40) / 150.0 * math.pi)) for x in range(-20, 1060, 20)]
    for i in range(len(sag) - 1):
        c.cap(sag[i][0], sag[i][1], sag[i + 1][0], sag[i + 1][1], 13, GREEN_D)
    for i in range(0, len(sag), 2):
        x, y = sag[i]
        c.ell_fast(x + 8, y + 12, 14, 9, GREEN, 255, ang=-0.7)
        c.ell_fast(x - 8, y + 12, 14, 9, GREEN_L, 255, ang=0.7)
    for i in range(3, len(sag), 9):
        x, y = sag[i]
        c.ell_fast(x, y + 30, 9, 11, GOLD)
        c.ell_fast(x - 3, y + 26, 4, 4, mix(GOLD, WHITE, 0.5))
        c.cap(x, y + 12, x, y + 22, 1.6, (200, 150, 60))
    for i in range(6, len(sag), 13):
        x, y = sag[i]
        c.ell_fast(x, y + 34, 6, 6, RED)
    # stool legs hidden behind counter: shadow only
    c.ell_fast(470, 872, 150, 22, (30, 18, 18), 90)


def draw_lamp(c):
    c.cap(520, 0, 520, 132, 3.0, (34, 30, 30))
    c.glow(520, 214, 250, 250, (255, 208, 138), 46, 2.3)
    c.poly([(456, 132), (584, 132), (610, 226), (430, 226)], (60, 72, 66))
    c.poly([(466, 138), (574, 138), (596, 218), (444, 218)], (78, 96, 86), 210)
    c.poly([(452, 150), (492, 150), (470, 214), (446, 214)], (44, 56, 52), 160)
    c.rrect(424, 216, 616, 236, 6, (46, 40, 40))
    c.rrect(424, 216, 616, 226, 5, (86, 76, 72))
    # bulb
    c.ell_fast(520, 236, 26, 20, (255, 234, 176))
    c.ell_fast(520, 240, 15, 12, (255, 248, 216))
    c.glow(520, 260, 120, 90, (255, 216, 150), 52, 2.0)
    c.cap(520, 226, 520, 258, 1.6, (60, 50, 40), 120)


def draw_shadow_ell(c, cx, cy, rx, ry, a=110):
    c.ell_fast(cx, cy, rx, ry, (24, 14, 16), a)


# ---------------------------------------------------------------- cake
def draw_cake(c):
    # stand shadow
    draw_shadow_ell(c, 800, 806, 168, 24, 120)
    # cake stand
    c.poly([(736, 700), (866, 700), (856, 782), (746, 782)], (168, 122, 72))
    c.ell_fast(801, 700, 66, 14, (196, 152, 96))
    c.ell_fast(801, 702, 66, 13, (150, 108, 62))
    c.ell_fast(801, 700, 60, 11, (206, 164, 108))
    c.rrect(776, 700, 828, 790, 5, (152, 110, 66))
    c.ell_fast(801, 790, 30, 9, (128, 92, 56))
    c.ell_fast(801, 788, 26, 7, (176, 130, 80))
    c.rrect(736, 686, 868, 700, 5, (186, 140, 88))
    c.rrect(736, 686, 868, 692, 4, (212, 166, 108))
    # cake body (golden brown)
    c.ell_fast(801, 646, 126, 44, (150, 96, 44))
    c.rrect(675, 646, 927, 690, 6, (172, 112, 50))
    # crumb texture bands
    c.ell_fast(801, 690, 126, 30, (156, 98, 46))
    for i in range(5):
        yy = 650 + i * 8
        c.cap(690 + i * 4, yy, 912 - i * 4, yy, 2.2, (196, 138, 68), 80)
    # icing drip top
    c.ell_fast(801, 632, 128, 46, WHITE)
    c.ell_fast(801, 626, 122, 42, (255, 255, 252))
    drips = [(-112, 62, 22), (-86, 76, 18), (-58, 58, 26), (-30, 84, 16), (-2, 62, 30),
             (28, 80, 18), (56, 60, 24), (86, 74, 20), (112, 56, 22)]
    for dx, drop, w in drips:
        x = 801 + dx
        top = 618 + abs(dx) * 0.16
        c.cap(x, top, x, top + drop, w * 0.5, WHITE)
        c.ell_fast(x, top + drop, w * 0.5, w * 0.45, WHITE)
        c.ell_fast(x - w * 0.13, top + drop - 2, w * 0.16, w * 0.2, (252, 254, 255), 200)
    # icing pool highlight
    c.ell_fast(770, 606, 56, 14, (255, 255, 255), 170)
    # berries and holly on top
    for (bx, by, br) in ((742, 594, 14), (770, 586, 15), (798, 592, 13), (826, 588, 15), (854, 598, 13)):
        c.ell_fast(bx, by, br, br, RED)
        c.ell_fast(bx - br * 0.3, by - br * 0.35, br * 0.36, br * 0.36, RED_L)
        c.ell_fast(bx + br * 0.25, by + br * 0.3, br * 0.3, br * 0.28, RED_D, 150)
    for (a, lx, ly) in ((-0.5, 716, 600), (0.6, 878, 602), (2.6, 760, 574), (3.6, 830, 572)):
        c.ell_fast(lx, ly, 24, 11, GREEN, 255, ang=a)
        c.ell_fast(lx, ly, 24, 11, GREEN_L, 90, ang=a)
    # icing strand & fresh swirl (drawn after piping bag in cat stage)
    return (801, 604)


# ---------------------------------------------------------------- cat helper stubs
def cat_stage_marks(c):
    pass

# ---------------------------------------------------------------- cat
def poly_ol(c, pts, col, sc=1.0, ol=5.0, dark=INK):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    k = 1.0 + ol / (max(1.0, sc) * 90.0)
    c.poly([(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in pts], dark)
    c.poly(pts, col)


def oe(c, cx, cy, rx, ry, col, ang=0.0, ol=5.0):
    c.ell_fast(cx, cy, rx + ol, ry + ol, INK, 255, ang)
    c.ell_fast(cx, cy, rx, ry, col, 255, ang)


def cat_lower(c):
    # stool seat peeking behind the counter
    c.ell_fast(478, 762, 128, 26, (96, 62, 40))
    c.ell_fast(478, 756, 128, 24, (126, 84, 54))

    # tail: rising on the left, cream tip
    tp = [(396, 806), (340, 742), (312, 656), (330, 580), (378, 546)]
    for i in range(len(tp) - 1):
        w = 30 - i * 4
        c.cap(tp[i][0], tp[i][1], tp[i + 1][0], tp[i + 1][1], w * 0.5 + 4, INK)
    for i in range(len(tp) - 1):
        w = 30 - i * 4
        c.cap(tp[i][0], tp[i][1], tp[i + 1][0], tp[i + 1][1], w * 0.5, ORANGE)
    # tail stripes
    for (sx, sy, sa) in ((338, 716, 1.2), (318, 664, 0.35), (322, 612, -0.35), (346, 566, -0.9)):
        c.cap(sx - 13 * math.cos(sa), sy - 13 * math.sin(sa),
              sx + 13 * math.cos(sa), sy + 13 * math.sin(sa), 5.0, STRIPE)
    c.ell_fast(384, 540, 20, 18, CREAM)
    c.ell_fast(376, 534, 9, 8, mix(CREAM, WHITE, 0.6))

    # body
    body = [(404, 566), (436, 528), (516, 522), (556, 566), (574, 640),
            (588, 720), (584, 792), (506, 810), (418, 806), (396, 742), (380, 660)]
    poly_ol(c, body, RED, sc=200, ol=6)
    # sweater shading
    c.poly([(404, 566), (436, 528), (452, 540), (420, 586), (400, 660), (392, 690),
            (380, 660)], mix(RED, INK, 0.22), 150)
    c.poly([(556, 566), (574, 640), (588, 720), (584, 792), (556, 792), (556, 690),
            (534, 590)], mix(RED, INK, 0.16), 120)
    # knit rib texture
    for i in range(7):
        x = 404 + i * 8
        c.cap(x, 590 + i * 2, x - 4, 700 + i * 10, 2.2, RED_D, 90)
    # apron
    ap = [(432, 592), (516, 592), (540, 620), (546, 760), (546, 806), (404, 806), (408, 748), (416, 620)]
    poly_ol(c, ap, CREAM, sc=150, ol=6)
    c.poly([(452, 604), (470, 604), (474, 790), (446, 790)], CREAM_D, 90)
    c.poly([(514, 604), (528, 604), (532, 790), (516, 790)], CREAM_D, 70)
    # apron red trim
    c.cap(432, 596, 516, 596, 4.0, RED)
    for i in range(len(ap) - 1):
        c.cap(ap[i][0], ap[i][1], ap[i + 1][0], ap[i + 1][1], 3.4, RED, 230)
    # apron pocket
    c.rrect(444, 690, 512, 748, 8, (240, 226, 200))
    c.rrect_out(444, 690, 512, 748, 8, 4.0, RED, 210)
    c.cap(446, 692, 510, 692, 2.6, (250, 240, 216), 160)
    # pocket hem
    c.cap(456, 700, 500, 700, 2.0, CREAM_D, 170)
    # holly sprig pinned on apron
    c.cap(508, 660, 520, 646, 1.8, GREEN_D)
    c.ell_fast(522, 640, 15, 8, GREEN, 255, ang=-0.6)
    c.ell_fast(532, 652, 14, 7.5, GREEN_L, 255, ang=0.5)
    c.ell_fast(504, 646, 13, 7, GREEN, 255, ang=1.4)
    for (bx, by) in ((514, 656), (526, 660), (516, 668)):
        c.ell_fast(bx, by, 4.6, 4.6, RED)
        c.ell_fast(bx - 1.4, by - 1.4, 1.8, 1.8, RED_L)
    # flour dust on apron
    for (fx, fy, fr) in ((452, 726, 7), (478, 716, 5), (492, 736, 4.5), (438, 706, 4),
                          (470, 762, 6), (506, 716, 3.6), (424, 780, 5)):
        c.ell_fast(fx, fy, fr, fr * 0.7, WHITE, 120)


def cat_upper(c):
    # ---- ears (pricked alert)
    poly_ol(c, [(350, 356), (386, 262), (436, 344)], ORANGE, sc=90, ol=7)
    poly_ol(c, [(594, 360), (558, 258), (512, 344)], ORANGE, sc=90, ol=7)
    c.poly([(368, 340), (388, 288), (418, 336)], PINK_D)
    c.poly([(576, 344), (556, 284), (526, 336)], PINK_D)
    c.poly([(374, 330), (390, 300), (410, 328)], PINK)
    c.poly([(570, 334), (556, 296), (534, 328)], PINK)
    # ear tufts
    for (tx, ty, a) in ((360, 286, -2.4), (386, 264, -1.9), (582, 282, -0.7), (556, 260, -1.2)):
        c.cap(tx, ty, tx + 16 * math.cos(a), ty + 16 * math.sin(a), 3.0, CREAM, 200)

    # ---- head
    oe(c, 472, 402, 126, 112, ORANGE, 0, 7)
    # head shading (upper left lit from oven side? oven is left -> left lit warm)
    c.ell_fast(430, 366, 74, 58, ORANGE_L, 70)
    c.ell_fast(540, 452, 66, 52, ORANGE_D, 60)
    # cheek fluff
    for a in range(-40, 60, 14):
        rad = math.radians(130 + a * 0.4)
        c.ell_fast(472 + 122 * math.cos(rad), 402 + 108 * math.sin(rad) * 0.9, 18, 12, ORANGE, 255,
                   ang=rad)
    # forehead tabby stripes
    for (sx, sy, ex, ey) in ((444, 372, 448, 316), (474, 366, 474, 308), (502, 372, 500, 316)):
        c.cap(sx, sy, ex, ey, 9.0, STRIPE)
        c.cap(sx + 3, sy - 6, ex + 3, ey + 4, 4.0, ORANGE_L, 90)
    # temple stripes
    for (sx, sy, ex, ey) in ((386, 402, 344, 392), (390, 424, 348, 428)):
        c.cap(sx, sy, ex, ey, 8.0, STRIPE)
    for (sx, sy, ex, ey) in ((556, 404, 596, 396), (552, 426, 594, 432)):
        c.cap(sx, sy, ex, ey, 8.0, STRIPE)

    # ---- eyes: wide green, staring at viewer
    for ex in (424, 522):
        ey = 400
        c.ell_fast(ex, ey, 34, 37, INK)
        c.ell_fast(ex, ey, 30, 33, (252, 250, 240))
        c.ell_fast(ex, ey + 1, 25, 29, EYE)
        c.ell_fast(ex, ey + 6, 24, 22, EYE_D, 130)
        c.ell_fast(ex, ey + 1, 11, 19, (26, 30, 34))
        c.ell_fast(ex - 9, ey - 10, 8, 9, (255, 255, 255), 235)
        c.ell_fast(ex + 8, ey + 11, 4.5, 4.5, (255, 255, 255), 140)
        # lids
        c.cap(ex - 30, ey - 22, ex + 30, ey - 20, 5.0, ORANGE, 255)
        c.cap(ex - 30, ey - 22, ex + 28, ey - 24, 3.0, STRIPE, 170)
    # brow tufts of fur
    for (bx, by,ang2) in ((408, 356, -0.4), (444, 348, 0.1), (500, 348, -0.1), (536, 356, 0.4)):
        c.cap(bx, by, bx + 20 * math.sin(ang2), by - 16, 4.0, CREAM, 110)

    # ---- muzzle
    c.ell_fast(424, 466, 44, 34, CREAM)
    c.ell_fast(520, 468, 44, 34, CREAM)
    c.ell_fast(472, 462, 62, 42, CREAM)
    c.ell_fast(472, 452, 54, 26, mix(CREAM, WHITE, 0.55))
    # chin
    c.ell_fast(472, 500, 40, 18, CREAM)
    # nose
    c.poly([(458, 440), (486, 440), (472, 456)], PINK_D)
    c.poly([(461, 441), (483, 441), (472, 451)], PINK)
    c.ell_fast(466, 444, 4, 3, (255, 226, 226), 200)
    # mouth
    c.cap(472, 456, 472, 466, 2.2, PINK_D, 200)
    c.cap(472, 466, 456, 476, 2.2, PINK_D, 200)
    c.cap(472, 466, 488, 476, 2.2, PINK_D, 200)
    c.cap(452, 484, 472, 486, 2.0, (188, 142, 130), 120)
    c.cap(492, 484, 472, 486, 2.0, (188, 142, 130), 120)
    # whiskers
    for (sx, sy, ex, ey) in ((430, 470, 350, 448), (428, 482, 344, 486), (430, 492, 352, 516)):
        c.cap(sx, sy, ex, ey, 2.4, (250, 244, 232), 220)
    for (sx, sy, ex, ey) in ((514, 468, 600, 446), (516, 480, 608, 482), (514, 490, 598, 514)):
        c.cap(sx, sy, ex, ey, 2.4, (250, 244, 232), 220)

    # ---- toque (tilted)
    c.poly([(382, 300), (566, 292), (574, 342), (390, 350)], INK)
    c.poly([(386, 304), (562, 296), (569, 338), (393, 346)], WHITE)
    c.poly([(386, 304), (562, 296), (563, 308), (387, 316)], WHITE_D, 150)
    for (px, py, pr) in ((416, 286, 42), (472, 264, 50), (528, 282, 44), (472, 224, 40), (444, 240, 34),
                         (506, 240, 34)):
        c.ell_fast(px, py, pr + 5, pr + 5, INK)
    for (px, py, pr) in ((416, 286, 42), (472, 264, 50), (528, 282, 44), (472, 224, 40), (444, 240, 34),
                         (506, 240, 34)):
        c.ell_fast(px, py, pr, pr, WHITE)
    c.ell_fast(438, 252, 26, 20, (255, 255, 255), 190)
    c.ell_fast(470, 216, 16, 12, (255, 255, 255), 160)
    c.ell_fast(520, 268, 18, 14, WHITE_D, 130)
    c.ell_fast(452, 300, 22, 12, WHITE_D, 110)
    # toque fold marks
    for (ax, ay, bx, by) in ((404, 300, 424, 268), (470, 292, 470, 258), (530, 300, 512, 272)):
        c.cap(ax, ay, bx, by, 2.6, WHITE_D, 150)

    # ---- left arm: shhh paw over muzzle
    c.cap(392, 586, 356, 522, 30, INK)
    c.cap(356, 522, 412, 486, 30, INK)
    c.cap(412, 486, 452, 474, 30, INK)
    c.cap(392, 586, 356, 522, 26, RED)
    c.cap(356, 522, 412, 486, 25, RED)
    c.cap(412, 486, 452, 474, 24, ORANGE)
    c.poly([(356, 496), (368, 552), (352, 556), (340, 502)], mix(RED, INK, 0.28), 140)
    for (sx, sy, ex, ey) in ((404, 484, 424, 470), (414, 500, 436, 488)):
        c.cap(sx, sy, ex, ey, 5.0, STRIPE)
    # cuff
    c.cap(400, 496, 424, 482, 9.0, CREAM_D)
    # paw over muzzle: cream meat and cream fur touch, so the gesture only
    # reads if the paw is carried by a dark contact shadow plus a heavier
    # ink rim. Shadow first, then rim, then lit meat.
    c.ell_fast(462, 480, 52, 44, mix(CREAM, INK, 0.42), 120, 0.10)
    c.cap(456, 452, 452, 404, 19, INK)
    c.ell_fast(458, 472, 46, 41, INK, 255, 0.08)
    c.ell_fast(458, 472, 38, 33, CREAM, 255, 0.08)
    c.ell_fast(453, 463, 27, 21, mix(CREAM, WHITE, 0.55), 255, 0.08)
    # upright index finger pressed to the muzzle: long, straight, clearly
    # separate from the cheek so the shhh silhouette survives at 128 px
    c.cap(456, 452, 452, 404, 11.5, CREAM)
    c.ell_fast(452, 402, 11.5, 12.5, CREAM)
    c.ell_fast(449, 398, 6.0, 6.5, mix(CREAM, WHITE, 0.6))
    # curled digits fanning off the paw
    for (bx, by, ex2, ey2) in ((434, 462, 418, 470), (440, 480, 424, 492),
                               (458, 492, 452, 506), (474, 486, 482, 500)):
        c.cap(bx, by, ex2, ey2, 9.5, mix(CREAM, INK, 0.10))
    for (bx, by, ex2, ey2) in ((434, 462, 418, 470), (440, 480, 424, 492),
                               (458, 492, 452, 506), (474, 486, 482, 500)):
        c.cap(bx, by, ex2, ey2, 6.0, (246, 228, 202))
    c.ell_fast(456, 486, 21, 8, (240, 220, 194), 150)
    # knuckle creases read as a paw, not a blush
    for (kx, ky) in ((438, 476), (450, 484), (466, 486)):
        c.cap(kx, ky, kx + 8, ky + 5, 1.8, (206, 174, 146), 170)

    # ---- right arm holding piping bag
    c.cap(560, 578, 618, 570, 30, INK)
    c.cap(618, 570, 664, 540, 30, INK)
    c.cap(560, 578, 618, 570, 26, RED)
    c.cap(618, 570, 664, 540, 25, RED)
    c.poly([(604, 552), (614, 578), (594, 582), (588, 556)], mix(RED, INK, 0.26), 130)
    c.cap(652, 548, 676, 528, 9.0, CREAM_D)
    # ---- piping bag
    c.poly([(668, 456), (712, 416), (790, 588), (716, 566)], INK)
    c.poly([(672, 458), (710, 424), (783, 584), (716, 566)], (246, 238, 220))
    c.poly([(672, 458), (690, 442), (756, 566), (716, 566)], (255, 250, 236), 200)
    c.ell_fast(690, 440, 40, 24, INK, 255, -0.6)
    c.ell_fast(690, 440, 34, 19, (236, 226, 206), 255, -0.6)
    c.ell_fast(690, 440, 20, 11, (250, 242, 224), 255, -0.6)
    # twist band
    c.poly([(694, 424), (716, 414), (742, 466), (720, 480)], RED, 255)
    c.poly([(700, 430), (712, 424), (730, 462), (718, 468)], RED_L, 200)
    # nozzle
    c.cap(778, 574, 762, 556, 8.0, INK)
    c.cap(778, 574, 762, 556, 5.0, (186, 190, 198))
    # gripping paw over bag
    c.ell_fast(706, 542, 38, 34, INK)
    c.ell_fast(706, 542, 33, 29, CREAM)
    for (bx, by) in ((686, 534), (704, 528), (722, 534), (692, 552), (710, 550)):
        c.ell_fast(bx, by, 11, 9, (244, 226, 200))
    c.ell_fast(700, 528, 14, 10, (255, 248, 232), 150)
    # ---- icing strand + swirl on the cake
    strand = bez3((766, 562), (786, 576), (816, 578), (806, 596), 16)
    c.line(strand, 7.0, INK, 60)
    c.line(strand, 4.6, (255, 255, 255), 240)
    c.ell_fast(806, 598, 11, 8, WHITE)
    c.cap(798, 594, 814, 592, 3.0, (255, 255, 255), 200)
    # ---- flour dust on nose + ear + whiskers
    for (fx, fy, fr) in ((472, 494, 9), (452, 508, 5), (490, 502, 5.5), (462, 434, 6)):
        c.ell_fast(fx, fy, fr, fr * 0.75, (255, 255, 255), 95)
    for (fx, fy, fr) in ((524, 276, 9), (546, 292, 6), (512, 294, 5), (568, 306, 5)):
        c.ell_fast(fx, fy, fr, fr * 0.8, (255, 255, 255), 120)
    c.ell_fast(428, 316, 12, 7, (255, 255, 255), 90)

# ---------------------------------------------------------------- props
def draw_pawprint(c, x, y, s, ang, alpha=215):
    ca, sa = math.cos(ang), math.sin(ang)
    def T(dx, dy):
        return (x + dx * ca - dy * sa, y + dx * sa + dy * ca)
    tx, ty = T(0, 6 * s)
    c.ell_fast(tx, ty, 13 * s, 10 * s, WHITE, alpha, ang)
    for (dx, dy) in ((-19, -8), (-7, -17), (8, -17), (20, -8)):
        px, py = T(dx * s, dy * s)
        c.ell_fast(px, py, 6.4 * s, 7.4 * s, WHITE, alpha, ang)


def draw_gingerbread(c, x, y, s=1.0, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    def T(dx, dy):
        return (x + (dx * ca - dy * sa) * s, y + (dx * sa + dy * ca) * s)
    # shadow
    c.ell_fast(x + 4, y + 30 * s, 40 * s, 10 * s, (40, 24, 20), 90)
    # body
    c.ell_fast(x, y + 12 * s, 30 * s, 24 * s, INK, 255, ang)
    c.ell_fast(x, y + 12 * s, 26 * s, 20 * s, BROWN, 255, ang)
    # head
    hx, hy = T(0, -20)
    c.ell_fast(hx, hy, 19 * s, 17 * s, INK, 255, ang)
    c.ell_fast(hx, hy, 15 * s, 13 * s, BROWN, 255, ang)
    # arms
    for side in (-1, 1):
        ax0, ay0 = T(side * 22, -2)
        ax1, ay1 = T(side * 44, 4)
        c.cap(ax0, ay0, ax1, ay1, 7.5 * s + 4, INK)
    for side in (-1, 1):
        ax0, ay0 = T(side * 22, -2)
        ax1, ay1 = T(side * 44, 4)
        c.cap(ax0, ay0, ax1, ay1, 7.5 * s, BROWN)
    # legs
    for side in (-1, 1):
        lx0, ly0 = T(side * 10, 26)
        lx1, ly1 = T(side * 16, 48)
        c.cap(lx0, ly0, lx1, ly1, 8.0 * s + 4, INK)
    for side in (-1, 1):
        lx0, ly0 = T(side * 10, 26)
        lx1, ly1 = T(side * 16, 48)
        c.cap(lx0, ly0, lx1, ly1, 8.0 * s, BROWN)
    # icing dots
    for (dx, dy) in ((-5, -24), (5, -24)):
        px, py = T(dx, dy)
        c.ell_fast(px, py, 3.2 * s, 3.2 * s, WHITE, 235)
    for (dx, dy) in ((0, -12), (0, 6), (-12, 14), (12, 14)):
        px, py = T(dx, dy)
        c.ell_fast(px, py, 4.2 * s, 4.2 * s, WHITE, 215)
    for side in (-1, 1):
        px, py = T(side * 44, 4)
        c.ell_fast(px, py, 4.0 * s, 4.0 * s, WHITE, 200)
        px, py = T(side * 16, 48)
        c.ell_fast(px, py, 3.6 * s, 3.6 * s, WHITE, 190)
    # highlight
    c.ell_fast(x - 8 * s, y - 24 * s, 7 * s, 4.5 * s, mix(BROWN, WHITE, 0.35), 120, ang)


def draw_props(c):
    # ---- flour dusting patches on the counter
    for (fx, fy, rx, ry, a) in ((606, 792, 70, 16, 78), (410, 800, 60, 14, 66), (320, 784, 40, 12, 60),
                                (930, 796, 46, 12, 62), (700, 812, 52, 10, 54)):
        c.ell_fast(fx, fy, rx, ry, WHITE, a)
        c.ell_fast(fx - rx * 0.2, fy - 2, rx * 0.5, ry * 0.45, WHITE, a)
    for (fx, fy, fr) in ((560, 778, 3.4), (596, 816, 2.6), (640, 772, 3.0), (486, 776, 2.8),
                          (452, 818, 3.2), (368, 772, 3.0), (912, 822, 2.6), (852, 774, 2.8),
                          (676, 830, 2.4), (540, 836, 2.6)):
        c.ell_fast(fx, fy, fr, fr * 0.8, WHITE, 190)

    # ---- flour pawprints: floor trail leading to the cat
    trail = [(60, 986, 1.15, -0.35), (132, 962, 1.05, 0.2), (206, 984, 1.1, -0.15),
             (278, 958, 1.0, 0.25), (346, 930, 0.95, -0.1), (412, 944, 0.9, 0.15)]
    for (px, py, s, a) in trail:
        draw_pawprint(c, px, py, s * 0.85, a, 205)
    # pawprints across counter top, leading to the cat
    ctrail = [(312, 826, 0.62, 0.2), (366, 800, 0.56, -0.15), (612, 828, 0.58, -0.2),
              (654, 806, 0.56, 0.15)]
    for (px, py, s, a) in ctrail:
        draw_pawprint(c, px, py, s, a, 210)

    # ---- rolling pin
    c.cap(560, 764, 700, 752, 20, INK, 220)
    c.cap(560, 764, 700, 752, 16, (196, 150, 100))
    c.cap(566, 758, 694, 747, 5.0, (232, 192, 138), 200)
    c.cap(532, 767, 562, 764, 9.0, INK)
    c.cap(532, 767, 562, 764, 6.0, (150, 104, 64))
    c.cap(698, 752, 728, 750, 9.0, INK)
    c.cap(698, 752, 728, 750, 6.0, (150, 104, 64))
    c.ell_fast(536, 766, 6, 6, (176, 128, 82))
    c.ell_fast(724, 750, 6, 6, (176, 128, 82))

    # ---- small bowl of red berries
    draw_shadow_ell(c, 318, 822, 52, 12, 110)
    c.poly([(272, 790), (364, 790), (352, 822), (284, 822)], INK)
    c.poly([(278, 792), (358, 792), (348, 818), (288, 818)], (214, 222, 228))
    c.poly([(278, 792), (358, 792), (356, 800), (280, 800)], (242, 248, 250), 190)
    c.ell_fast(318, 790, 46, 12, (58, 96, 106))
    c.ell_fast(318, 792, 40, 9, (86, 128, 138))
    for (bx, by, br) in ((300, 786, 11), (318, 780, 12), (336, 786, 11), (310, 790, 10),
                          (328, 792, 10), (318, 772, 10)):
        c.ell_fast(bx, by, br + 2.5, br + 2.5, (110, 26, 32), 200)
    for (bx, by, br) in ((300, 786, 11), (318, 780, 12), (336, 786, 11), (310, 790, 10),
                          (328, 792, 10), (318, 772, 10)):
        c.ell_fast(bx, by, br, br, RED)
        c.ell_fast(bx - br * 0.3, by - br * 0.35, br * 0.34, br * 0.34, RED_L)
    c.cap(274, 792, 362, 792, 4.5, (250, 252, 254), 220)

    # ---- gingerbread men
    draw_gingerbread(c, 584, 768, 0.72, -0.18)
    draw_gingerbread(c, 990, 800, 0.66, 0.12)
    # flour spill near gingerbread
    c.ell_fast(624, 818, 22, 6, WHITE, 120)


def draw_steam(c):
    # steam curls from cake
    for (pts, a) in (
        (bez3((742, 570), (724, 534), (760, 512), (738, 478), 20), 95),
        (bez3((870, 566), (890, 532), (858, 508), (880, 474), 20), 85),
        (bez3((806, 560), (790, 524), (822, 500), (806, 466), 20), 70),
    ):
        c.line(pts, 9.0, (255, 250, 238), a)
    # heat curls near oven mouth top
    c.line(bez3((298, 640), (322, 612), (288, 586), (314, 556), 18), 5.0, (255, 224, 170), 110)
    c.line(bez3((306, 694), (330, 668), (298, 644), (322, 616), 16), 4.0, (255, 224, 170), 90)


def draw_vignette(c):
    # corners pulled down for focus, but kept shallow: the earlier pass at
    # alpha 70 flattened the oven bloom and the floor light pool
    c.glow(512, 512, 800, 800, (10, 20, 22), 46, 4.6)
    # global warm wash from lamp/oven region, very light
    c.glow(520, 250, 440, 400, (255, 198, 120), 26, 2.2)


# ---------------------------------------------------------------- png
def write_png(path, rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))
    import zlib as _z
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
           chunk(b'IDAT', _z.compress(bytes(raw), 9)) + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    import time, zlib as _z
    globals()['zlib'] = _z
    t0 = time.time()
    c = Canvas()
    draw_walls(c)
    draw_window(c)
    draw_wreath(c)
    draw_door_sign(c)
    draw_fairy_lights(c)
    draw_oven(c)
    draw_lamp(c)
    draw_counter(c)
    draw_cake(c)
    cat_lower(c)
    cat_upper(c)
    draw_props(c)
    draw_steam(c)
    draw_vignette(c)
    rgb = c.finish()
    out = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, 'entry.png')
    n = write_png(path, rgb, W, H)
    print('wrote', path, n, 'bytes in %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()




