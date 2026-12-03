import os
import struct
import zlib
import math

# cutest-kitten-picture-showdown round 3: a richly drawn cute kitten, 1024x1024 PNG.
PALETTE = {
    'cream': (255, 248, 230),
    'peach': (255, 218, 185),
    'pink': (255, 182, 193),
    'light_pink': (255, 192, 203),
    'lavender': (230, 230, 250),
    'mint': (204, 255, 204),
    'sky': (176, 224, 230),
    'coral': (255, 127, 80),
    'gold': (255, 215, 0),
    'brown': (139, 69, 19),
    'dark_brown': (101, 67, 33),
    'white': (255, 255, 255),
    'black': (0, 0, 0),
}

def lerp(a, b, t):
    """Linear interpolation between a and b."""
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))

class FB:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)
        self.buf = bytearray(w * h * 3)
    
    def _idx(self, x, y):
        return (y * self.w + x) * 3
    
    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.buf[i:i+3] = c
    
    def hline(self, x0, x1, y, c):
        if y < 0 or y >= self.h:
            return
        if x0 > x1:
            x0, x1 = x1, x0
        x0 = max(x0, 0)
        x1 = min(x1, self.w - 1)
        i = self._idx(x0, y)
        for _ in range(x0, x1 + 1):
            self.buf[i:i+3] = c
            i += 3
    
    def rect(self, x0, y0, x1, y1, c):
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        for y in range(max(y0, 0), min(y1, self.h - 1) + 1):
            self.hline(x0, x1, y, c)
    
    def line(self, x0, y0, x1, y1, c, w=1):
        """Bresenham line with square brush of size w."""
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            # draw square brush
            hw = w // 2
            for dy_ in range(-hw, hw + 1):
                for dx_ in range(-hw, hw + 1):
                    self.set(x0 + dx_, y0 + dy_, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy
    
    def circle(self, cx, cy, r, c):
        """Filled circle via scanlines."""
        for y in range(-r, r + 1):
            x_max = int(math.sqrt(r * r - y * y))
            self.hline(cx - x_max, cx + x_max, cy + y, c)
    
    def ellipse(self, cx, cy, rx, ry, c):
        """Filled ellipse via scanlines."""
        if rx == 0 or ry == 0:
            return
        for y in range(-ry, ry + 1):
            # x = rx * sqrt(1 - (y/ry)^2)
            x_max = int(rx * math.sqrt(1 - (y / ry) ** 2))
            self.hline(cx - x_max, cx + x_max, cy + y, c)
    
    def poly(self, points, c):
        """Filled polygon using even-odd scanline rule."""
        if len(points) < 3:
            return
        # find min/max y
        min_y = max(min(p[1] for p in points), 0)
        max_y = min(max(p[1] for p in points), self.h - 1)
        for y in range(min_y, max_y + 1):
            intersections = []
            n = len(points)
            for i in range(n):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % n]
                if y1 == y2:
                    continue
                # check if scanline intersects edge
                if (y1 <= y < y2) or (y2 <= y < y1):
                    # compute x intersection
                    t = (y - y1) / (y2 - y1)
                    x = x1 + t * (x2 - x1)
                    intersections.append(x)
            intersections.sort()
            for i in range(0, len(intersections), 2):
                if i + 1 >= len(intersections):
                    break
                x_start = int(math.ceil(intersections[i]))
                x_end = int(math.floor(intersections[i + 1]))
                self.hline(x_start, x_end, y, c)
    
    def arc(self, cx, cy, r, a0, a1, c, w=1):
        """Draw arc from angle a0 to a1 (radians) with brush width w."""
        # sample points along arc
        steps = max(int(r * abs(a1 - a0) * 2), 16)
        for i in range(steps + 1):
            t = i / steps
            ang = a0 + t * (a1 - a0)
            x = int(cx + r * math.cos(ang))
            y = int(cy + r * math.sin(ang))
            hw = w // 2
            for dy_ in range(-hw, hw + 1):
                for dx_ in range(-hw, hw + 1):
                    self.set(x + dx_, y + dy_, c)
    
    def vgrad(self, y0, y1, c0, c1):
        """Vertical gradient fill for whole canvas."""
        if y0 > y1:
            y0, y1 = y1, y0
        for y in range(self.h):
            t = (y - y0) / (y1 - y0) if y1 != y0 else 0
            t = max(0.0, min(1.0, t))
            col = lerp(c0, c1, t)
            self.hline(0, self.w - 1, y, col)
    
    def soft_disc(self, cx, cy, r, c0, c1):
        """Concentric ellipses lerping from c0 at centre to c1 at edge."""
        steps = max(r // 2, 1)
        for i in range(steps + 1):
            t = i / steps
            rad = int(r * t)
            if rad == 0:
                self.set(cx, cy, c0)
                continue
            col = lerp(c0, c1, t)
            # draw ellipse with same radius for x and y (circle)
            self.ellipse(cx, cy, rad, rad, col)

def save_png(fb, path):
    """Write framebuffer as 8-bit RGB PNG."""
    w, h = fb.w, fb.h
    # PNG signature
    out = bytearray(b'\x89PNG\r\n\x1a\n')
    # IHDR chunk
    ihdr_data = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    ihdr_crc = zlib.crc32(b'IHDR' + ihdr_data) & 0xffffffff
    out += struct.pack('>I', len(ihdr_data))
    out += b'IHDR'
    out += ihdr_data
    out += struct.pack('>I', ihdr_crc)
    # IDAT chunk: compress scanlines with filter byte 0
    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter type 0
        row_start = y * w * 3
        raw.extend(fb.buf[row_start:row_start + w * 3])
    compressed = zlib.compress(raw, level=6)
    idat_crc = zlib.crc32(b'IDAT' + compressed) & 0xffffffff
    out += struct.pack('>I', len(compressed))
    out += b'IDAT'
    out += compressed
    out += struct.pack('>I', idat_crc)
    # IEND chunk
    iend_crc = zlib.crc32(b'IEND') & 0xffffffff
    out += struct.pack('>I', 0)
    out += b'IEND'
    out += struct.pack('>I', iend_crc)
    with open(path, 'wb') as f:
        f.write(out)

def _rgb(c):
    return (c[0], c[1], c[2])

def _alpha(c):
    return c[3] if len(c) > 3 else 255

def vgrad(fb, x0, y0, x1, y1, c0, c1):
    fb.vgrad(y0, y1, _rgb(c0), _rgb(c1))

def hline(fb, x0, y, x1, c):
    a = _alpha(c)
    rgb = _rgb(c)
    if y < 0 or y >= fb.h:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= fb.w:
        x1 = fb.w - 1
    if x0 > x1:
        return
    if a >= 255:
        fb.hline(x0, x1, y, rgb)
    else:
        for x in range(x0, x1 + 1):
            i = (y * fb.w + x) * 3
            r0 = fb.buf[i]
            g0 = fb.buf[i+1]
            b0 = fb.buf[i+2]
            r = (r0 * (255 - a) + rgb[0] * a) // 255
            g = (g0 * (255 - a) + rgb[1] * a) // 255
            b = (b0 * (255 - a) + rgb[2] * a) // 255
            fb.buf[i] = r
            fb.buf[i+1] = g
            fb.buf[i+2] = b

def rect(fb, x0, y0, x1, y1, c):
    fb.rect(x0, y0, x1, y1, _rgb(c))

def line(fb, x0, y0, x1, y1, c, w=1, **kw):
    fb.line(x0, y0, x1, y1, _rgb(c), kw.get('thickness', w))

def poly(fb, points, c, **kw):
    fb.poly(points, _rgb(c))

def circle(fb, cx, cy, r, c, **kw):
    fb.circle(cx, cy, r, _rgb(c))

def ellipse(fb, cx, cy, rx, ry, c, **kw):
    fb.ellipse(cx, cy, rx, ry, _rgb(c))

def arc(fb, cx, cy, r, a0, a1, c, w=1, **kw):
    fb.arc(cx, cy, r, a0, a1, _rgb(c), kw.get('thickness', w))

def soft_disc(fb, cx, cy, r, c, feather=None):
    rgb = _rgb(c)
    base_alpha = _alpha(c)
    feather_px = feather or 0
    x_min = max(0, int(cx - r - feather_px))
    x_max = min(fb.w - 1, int(cx + r + feather_px))
    y_min = max(0, int(cy - r - feather_px))
    y_max = min(fb.h - 1, int(cy + r + feather_px))
    for y in range(y_min, y_max + 1):
        dy = y - cy
        dy_sq = dy * dy
        for x in range(x_min, x_max + 1):
            dx = x - cx
            dist_sq = dx * dx + dy_sq
            dist = dist_sq ** 0.5
            if dist <= r:
                alpha = base_alpha * (1 - dist / r)
            elif feather_px > 0 and dist <= r + feather_px:
                alpha = base_alpha * (1 - (dist - r) / feather_px)
            else:
                continue
            if alpha <= 0:
                continue
            alpha = int(alpha)
            if alpha > 255:
                alpha = 255
            idx = (y * fb.w + x) * 3
            r0 = fb.buf[idx]
            g0 = fb.buf[idx+1]
            b0 = fb.buf[idx+2]
            r_new = (r0 * (255 - alpha) + rgb[0] * alpha) // 255
            g_new = (g0 * (255 - alpha) + rgb[1] * alpha) // 255
            b_new = (b0 * (255 - alpha) + rgb[2] * alpha) // 255
            fb.buf[idx] = r_new
            fb.buf[idx+1] = g_new
            fb.buf[idx+2] = b_new

def draw_background(fb):
    # Cream gradient top to bottom
    vgrad(fb, 0, 0, 1024, 1024, (255,244,222), (255,214,160))

def draw_prop(fb):
    # Cardboard box front face (warm tan)
    box_left = 212
    box_right = 812
    box_top = 550
    box_bottom = 1024
    box_color = (210, 180, 140)  # warm tan
    rect(fb, box_left, box_top, box_right, box_bottom, box_color)
    # Top flaps (open) - two triangles on left and right of top edge
    flap_color = (190, 160, 120)  # slightly darker tan
    # Left flap
    poly(fb, [(box_left, box_top), (box_left-40, box_top-80), (box_left+80, box_top)], flap_color)
    # Right flap
    poly(fb, [(box_right, box_top), (box_right+40, box_top-80), (box_right-80, box_top)], flap_color)
    # Paper heart taped on box front
    heart_color = (255, 180, 180)  # pink
    cx = (box_left + box_right) // 2
    cy = box_top + 200
    circle(fb, cx-14, cy-8, 14, heart_color)
    circle(fb, cx+14, cy-8, 14, heart_color)
    poly(fb, [(cx-28, cy-4), (cx+28, cy-4), (cx, cy+30)], heart_color)

def draw_cat(fb):
    # Kitten head
    head_cx = 512
    head_cy = 380
    head_r = 200
    head_color = (255, 250, 240)  # warm white
    # Soft disc for subtle glow
    soft_disc(fb, head_cx, head_cy, head_r, head_color, feather=30)
    # Ears
    ear_color = (242, 222, 196)
    inner_color = (255, 190, 190)
    # Left ear upright
    poly(fb, [(head_cx-120, head_cy-150), (head_cx-80, head_cy-300), (head_cx-40, head_cy-150)], ear_color)
    # Left ear inner
    poly(fb, [(head_cx-100, head_cy-150), (head_cx-80, head_cy-260), (head_cx-60, head_cy-150)], inner_color)
    # Right ear flopped sideways (pointing right)
    poly(fb, [(head_cx+120, head_cy-150), (head_cx+300, head_cy-100), (head_cx+120, head_cy-50)], ear_color)
    # Right ear inner
    poly(fb, [(head_cx+140, head_cy-130), (head_cx+260, head_cy-100), (head_cx+140, head_cy-70)], inner_color)
    # Eyes
    eye_offset_x = 70
    eye_y = head_cy - 30
    eye_white = (255,255,255)
    iris_color = (200, 150, 50)  # amber
    pupil_color = (30,30,30)
    highlight_color = (255,255,255)
    for dx in (-eye_offset_x, eye_offset_x):
        ex = head_cx + dx
        # Eye white (large)
        circle(fb, ex, eye_y, 55, eye_white)
        # Iris ring
        circle(fb, ex, eye_y, 40, iris_color)
        # Pupil
        circle(fb, ex, eye_y, 20, pupil_color)
        # Two highlights
        circle(fb, ex-12, eye_y-10, 6, highlight_color)
        circle(fb, ex+10, eye_y+8, 4, highlight_color)
    # Nose: tiny pink triangle
    nose_color = (255, 180, 180)
    poly(fb, [(head_cx, head_cy+20), (head_cx-5, head_cy+35), (head_cx+5, head_cy+35)], nose_color)
    # Mouth: small 'w'
    mouth_color = (180, 100, 100)
    # Draw two small arcs? Simpler: three short lines forming w
    line(fb, head_cx-8, head_cy+45, head_cx-3, head_cy+55, mouth_color, w=2)
    line(fb, head_cx-3, head_cy+55, head_cx+2, head_cy+45, mouth_color, w=2)
    line(fb, head_cx+2, head_cy+45, head_cx+7, head_cy+55, mouth_color, w=2)
    line(fb, head_cx+7, head_cy+55, head_cx+12, head_cy+45, mouth_color, w=2)
    # Forehead fur stripes (3-4 short lines slightly darker cream)
    fur_color = (230, 220, 200)
    for i in range(4):
        x = head_cx - 30 + i*20
        y = head_cy - 130
        line(fb, x, y, x, y-15, fur_color, w=2)
    # Front paws gripping box rim (box_top = 550)
    paw_y = 550
    paw_color = head_color
    toe_color = (255, 180, 180)
    # Left paw
    paw_cx = head_cx - 100
    ellipse(fb, paw_cx, paw_y, 40, 25, paw_color)
    # Toe beans (3)
    for tx in (-15, 0, 15):
        circle(fb, paw_cx+tx, paw_y-5, 6, toe_color)
    # Right paw
    paw_cx2 = head_cx + 100
    ellipse(fb, paw_cx2, paw_y, 40, 25, paw_color)
    for tx in (-15, 0, 15):
        circle(fb, paw_cx2+tx, paw_y-5, 6, toe_color)

def draw_scene(fb):
    draw_background(fb)
    draw_prop(fb)
    draw_cat(fb)
def main():
    fb = FB(1024, 1024)
    draw_scene(fb)
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, 'entry.png')
    save_png(fb, path)

if __name__ == '__main__':
    main()
