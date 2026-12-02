import os
import struct
import zlib
import math

# cutest-kitten-picture-showdown: a procedurally drawn cute kitten, 1024x1024 PNG.
BG_COLOR = (247, 243, 235)
TERRACOTTA = (196, 98, 75)
MUSTARD = (219, 158, 54)
SAGE = (124, 142, 110)
ROSE = (212, 131, 134)
CHARCOAL = (59, 53, 50)
CREAM = (255, 252, 245)

def lerp(a, b, t):
    return a + (b - a) * t

def lerp_color(c0, c1, t):
    return (
        int(lerp(c0[0], c1[0], t)),
        int(lerp(c0[1], c1[1], t)),
        int(lerp(c0[2], c1[2], t))
    )

def vgrad(fb, x0, y0, x1, y1, c0, c1):
    for y in range(y0, y1):
        t = (y - y0) / max(1, (y1 - y0 - 1))
        c = lerp_color(c0, c1, t)
        fb.hline(x0, x1 - 1, y, c)

class FB:
    def __init__(self, width=1024, height=1024):
        self.w = width
        self.h = height
        self.buf = bytearray(width * height * 3)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i] = c[0]
            self.buf[i+1] = c[1]
            self.buf[i+2] = c[2]

    def hline(self, x0, x1, y, c):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, min(self.w - 1, x0))
        x1 = max(0, min(self.w - 1, x1))
        if x0 > x1:
            x0, x1 = x1, x0
        row_offset = y * self.w * 3
        r, g, b = c
        for x in range(x0, x1 + 1):
            i = row_offset + x * 3
            self.buf[i] = r
            self.buf[i+1] = g
            self.buf[i+2] = b

    def rect(self, x0, y0, x1, y1, c):
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            self.hline(x0, x1, y, c)

    def line(self, x0, y0, x1, y1, c, w=1):
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        hw = w // 2

        while True:
            for wx in range(-hw, hw + 1):
                for wy in range(-hw, hw + 1):
                    self.set(x0 + wx, y0 + wy, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(cx, cy, r, c):
        pass  # placeholder, replaced by actual method below

    def circle(self, cx, cy, r, c):
        r2 = r * r
        y_min = max(0, cy - r)
        y_max = min(self.h - 1, cy + r)
        for y in range(y_min, y_max + 1):
            dy = y - cy
            dx_sq = r2 - dy * dy
            if dx_sq >= 0:
                dx = int(math.isqrt(dx_sq))
                self.hline(cx - dx, cx + dx, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        if rx <= 0 or ry <= 0:
            return
        y_min = max(0, cy - ry)
        y_max = min(self.h - 1, cy + ry)
        for y in range(y_min, y_max + 1):
            dy = y - cy
            val = 1.0 - (dy * dy) / (ry * ry)
            if val >= 0:
                dx = int(rx * math.sqrt(val))
                self.hline(cx - dx, cx + dx, y, c)

    def poly(self, points, c):
        if not points:
            return
        min_y = max(0, min(p[1] for p in points))
        max_y = min(self.h - 1, max(p[1] for p in points))
        n = len(points)

        for y in range(min_y, max_y + 1):
            nodes = []
            j = n - 1
            for i in range(n):
                xi, yi = points[i]
                xj, yj = points[j]
                if (yi < y and yj >= y) or (yj < y and yi >= y):
                    if yi != yj:
                        x = int(xi + (y - yi) / (yj - yi) * (xj - xi))
                        nodes.append(x)
                j = i
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.hline(nodes[i], nodes[i+1], y, c)

    def arc(self, cx, cy, r, a0, a1, c, w=1):
        steps = max(10, int(r * abs(a1 - a0)))
        prev_x, prev_y = None, None
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * (i / steps)
            x = int(cx + r * math.cos(t))
            y = int(cy + r * math.sin(t))
            if prev_x is not None:
                self.line(prev_x, prev_y, x, y, c, w)
            prev_x, prev_y = x, y

    def vgrad(self, y0, y1, c0, c1):
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            t = (y - y0) / max(1, (y1 - y0))
            c = lerp_color(c0, c1, t)
            self.hline(0, self.w - 1, y, c)

    def soft_disc(self, cx, cy, r, c0, c1):
        steps = max(1, r)
        for i in range(steps, 0, -1):
            t = i / steps
            c = lerp_color(c1, c0, t)
            self.ellipse(cx, cy, i, i, c)

def circle(fb, cx, cy, r, c, fill=True):
    fb.circle(cx, cy, r, c)

def ellipse(fb, cx, cy, rx, ry, c, fill=True, alpha=1):
    fb.ellipse(cx, cy, rx, ry, c)

def poly(fb, points, c, fill=True):
    fb.poly(points, c)

def arc(fb, cx, cy, rx, ry, a0, a1, c, w=1):
    fb.arc(cx, cy, rx, a0, a1, c, w)

def line(fb, x0, y0, x1, y1, c, w=1):
    fb.line(x0, y0, x1, y1, c, w)

def rect(fb, x0, y0, x1, y1, c, fill=True):
    fb.rect(x0, y0, x1, y1, c)

def hline(fb, x0, x1, y, c, w=1):
    for dy in range(w):
        fb.hline(x0, x1, y + dy, c)

def soft_disc(fb, cx, cy, r, c, alpha=1):
    for i in range(r, 0, -1):
        fb.ellipse(cx, cy, i, i, lerp_color(c, (255, 255, 255), 1 - i / r))

def save_png(fb, path):
    raw_data = bytearray()
    row_size = fb.w * 3
    for y in range(fb.h):
        raw_data.append(0)  # filter type 0
        start = y * row_size
        raw_data.extend(fb.buf[start:start + row_size])

    compressed = zlib.compress(raw_data, level=6)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", fb.w, fb.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    
    with open(path, "wb") as f:
        f.write(png)

def draw_background(fb):
    # Warm cream-to-peach vertical gradient
    vgrad(fb, 0, 0, 1024, 1024, (255, 248, 240), (255, 215, 185))
    
    # Soft golden sun glow in top right
    soft_disc(fb, 850, 150, 220, (255, 240, 200), 0.6)
    soft_disc(fb, 850, 150, 350, (255, 225, 170), 0.2)
    
    # Soft blurred background dots (bokeh)
    soft_disc(fb, 180, 250, 40, (255, 255, 240), 0.4)
    soft_disc(fb, 100, 400, 25, (255, 240, 210), 0.3)
    soft_disc(fb, 280, 150, 55, (255, 235, 200), 0.25)
    soft_disc(fb, 700, 320, 30, (255, 245, 220), 0.35)

    # Gentle floor shadow beneath the windowsill
    ellipse(fb, 512, 940, 420, 50, (230, 180, 150), 0.4)

def draw_prop(fb):
    # Windowsill structure at the bottom and sides
    rect(fb, 0, 850, 1024, 174, (245, 240, 230), fill=True)
    hline(fb, 0, 850, 1024, (210, 200, 190), 4)
    
    # Soft knitted sock draped over the windowsill edge
    # Sock main body (huge, cozy knit texture effect)
    ellipse(fb, 512, 600, 240, 310, (230, 90, 95), fill=True)
    ellipse(fb, 512, 630, 220, 280, (245, 110, 115), fill=True)
    
    # Sock heel and toe folds for depth
    ellipse(fb, 380, 720, 110, 90, (210, 75, 80), fill=True)
    ellipse(fb, 650, 750, 120, 80, (210, 75, 80), fill=True)

    # Knitted ribbing cuff folded over the sill
    rect(fb, 312, 380, 400, 120, (255, 255, 255), fill=True)
    ellipse(fb, 512, 380, 200, 45, (235, 235, 235), fill=True)
    ellipse(fb, 512, 500, 200, 45, (220, 220, 220), fill=True)
    
    # Knit stripe patterns on the sock
    arc(fb, 512, 600, 210, 270, 0.2, 3.14, (255, 255, 255), 12)
    arc(fb, 512, 650, 190, 250, 0.2, 3.14, (180, 50, 55), 10)

def draw_cat(fb):
    # BIG cute kitten peeking out of the sock cuff (centered around y=440)
    
    # Head base (round cream kitten head)
    circle(fb, 512, 420, 180, (255, 242, 225), fill=True)
    
    # Soft striped fur hints on forehead
    arc(fb, 512, 320, 50, 80, 0.8, 2.34, (235, 210, 185), 8)
    arc(fb, 480, 330, 40, 60, 1.0, 2.14, (235, 210, 185), 6)
    arc(fb, 544, 330, 40, 60, 1.0, 2.14, (235, 210, 185), 6)

    # Left Ear
    poly(fb, [(360, 320), (330, 180), (430, 260)], (255, 242, 225), fill=True)
    poly(fb, [(370, 305), (350, 205), (415, 260)], (255, 190, 195), fill=True)
    
    # Right Ear
    poly(fb, [(664, 320), (694, 180), (594, 260)], (255, 242, 225), fill=True)
    poly(fb, [(654, 305), (674, 205), (609, 260)], (255, 190, 195), fill=True)

    # Big round sparkling eyes
    # Left eye background
    circle(fb, 432, 400, 45, (60, 40, 30), fill=True)
    circle(fb, 420, 385, 16, (255, 255, 255), fill=True)
    circle(fb, 442, 420, 8, (255, 255, 255), fill=True)
    
    # Right eye background
    circle(fb, 592, 400, 45, (60, 40, 30), fill=True)
    circle(fb, 580, 385, 16, (255, 255, 255), fill=True)
    circle(fb, 602, 420, 8, (255, 255, 255), fill=True)

    # Pink blush cheeks
    soft_disc(fb, 375, 450, 35, (255, 175, 175), 0.5)
    soft_disc(fb, 649, 450, 35, (255, 175, 175), 0.5)

    # Tiny pink triangle nose
    poly(fb, [(512, 440), (496, 425), (528, 425)], (255, 150, 160), fill=True)
    
    # Small cute mouth 
    arc(fb, 500, 450, 15, 15, 0.0, 3.14, (90, 60, 50), 3)
    arc(fb, 524, 450, 15, 15, 0.0, 3.14, (90, 60, 50), 3)

    # Thin whiskers
    line(fb, 460, 440, 360, 430, (200, 180, 170), 2)
    line(fb, 460, 455, 350, 465, (200, 180, 170), 2)
    line(fb, 564, 440, 664, 430, (200, 180, 170), 2)
    line(fb, 564, 455, 674, 465, (200, 180, 170), 2)

    # One small paw poking out of the cuff
    ellipse(fb, 430, 520, 50, 35, (255, 242, 225), fill=True)
    # Toe beans hints
    circle(fb, 415, 525, 8, (255, 190, 195), fill=True)
    circle(fb, 430, 530, 8, (255, 190, 195), fill=True)
    circle(fb, 445, 525, 8, (255, 190, 195), fill=True)

def draw_scene(fb):
    draw_background(fb)
    draw_prop(fb)
    draw_cat(fb)

import os

def main():
    fb = FB(1024, 1024)
    draw_scene(fb)
    output_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, 'entry.png')
    save_png(fb, path)

if __name__ == '__main__':
    main()