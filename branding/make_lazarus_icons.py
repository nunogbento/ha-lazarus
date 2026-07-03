#!/usr/bin/env python3
"""Generate the Lazarus 'Pulse' icon set (old device + heartbeat) — pure Python, no deps.
Supersampled (SSx) then box-averaged for smooth anti-aliased edges + alpha."""
import struct, zlib, os, math

DIR = os.path.dirname(os.path.abspath(__file__))
WWW = os.path.normpath(os.path.join(DIR, "..", "custom_components", "lazarus", "www"))

BG      = (28, 28, 30)     # #1c1c1e charcoal tile
SCREEN  = (35, 35, 37)     # device fill
AMBER   = (255, 159, 10)   # #ff9f0a device outline
PULSE   = (255, 179, 64)   # #ffb340 heartbeat

def write_png(path, w, h, rgba):
    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw += bytes(rgba[y*w + x])
    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
           + chunk(b'IEND', b''))
    open(path, 'wb').write(png)

def inside_rrect(px, py, x, y, w, h, r):
    if r <= 0:
        return x <= px <= x+w and y <= py <= y+h
    if not (x <= px <= x+w and y <= py <= y+h):
        return False
    if x+r <= px <= x+w-r:  # middle vertical band
        return True
    if y+r <= py <= y+h-r:  # middle horizontal band
        return True
    cx = x+r if px < x+r else x+w-r
    cy = y+r if py < y+r else y+h-r
    return (px-cx)**2 + (py-cy)**2 <= r*r

def dist2_seg(px, py, ax, ay, bx, by):
    dx, dy = bx-ax, by-ay
    L2 = dx*dx + dy*dy
    t = 0.0 if L2 == 0 else ((px-ax)*dx + (py-ay)*dy) / L2
    t = max(0.0, min(1.0, t))
    qx, qy = ax+t*dx, ay+t*dy
    return (px-qx)**2 + (py-qy)**2

def render(size, ss, rounded):
    S = size*ss
    s = float(S)
    # geometry (fractions of full image)
    tile_r   = 0.2237*s if rounded else 0
    dw, dh   = 0.30*s, 0.52*s
    dx, dy   = (s-dw)/2.0, (s-dh)/2.0 - 0.01*s
    dr       = 0.075*s
    sw       = 0.036*s              # device stroke width
    idx, idy = dx+sw, dy+sw
    idw, idh = dw-2*sw, dh-2*sw
    idr      = max(dr-sw, 0)
    # heartbeat polyline inside the screen
    cx, cy   = s/2.0, dy+dh/2.0
    pw       = 0.028*s             # pulse half-width
    pts = [(dx+sw*1.4, cy), (cx-0.075*s, cy), (cx-0.035*s, cy-0.11*s),
           (cx+0.012*s, cy+0.13*s), (cx+0.05*s, cy), (dx+dw-sw*1.4, cy)]
    segs = [(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1]) for i in range(len(pts)-1)]
    pw2 = pw*pw

    hi = [(0,0,0,0)]*(S*S)
    for py in range(S):
        yy = py+0.5
        row = py*S
        for px in range(S):
            xx = px+0.5
            if rounded and not inside_rrect(xx, yy, 0, 0, s, s, tile_r):
                continue  # transparent outside tile
            col = BG
            if inside_rrect(xx, yy, dx, dy, dw, dh, dr):
                col = SCREEN if inside_rrect(xx, yy, idx, idy, idw, idh, idr) else AMBER
            # heartbeat (drawn on top, only meaningful over the screen)
            if any(dist2_seg(xx, yy, *g) <= pw2 for g in segs):
                col = PULSE
            hi[row+px] = (col[0], col[1], col[2], 255)

    # box-downscale ss*ss -> 1, averaging RGBA
    out = [(0,0,0,0)]*(size*size)
    inv = 1.0/(ss*ss)
    for oy in range(size):
        for ox in range(size):
            r=g=b=a=0
            for j in range(ss):
                base=(oy*ss+j)*S + ox*ss
                for i in range(ss):
                    p=hi[base+i]; r+=p[0]; g+=p[1]; b+=p[2]; a+=p[3]
            out[oy*size+ox]=(round(r*inv), round(g*inv), round(b*inv), round(a*inv))
    return out

# repo icon (rounded, transparent corners)
write_png(os.path.join(DIR, "icon.png"), 512, 512, render(512, 3, True))
print("icon.png 512 ✓")
# iOS apple-touch-icons (full-bleed square; iOS masks corners)
for sz in (180, 152, 120):
    write_png(os.path.join(WWW, "icon-%d.png" % sz), sz, sz, render(sz, 4, False))
    print("icon-%d.png ✓" % sz)
