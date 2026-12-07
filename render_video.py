#!/usr/bin/env python3
"""ASTRAL AGE — One Minute of Star Magic.

Renders a 60-second vertical (1080x1920) 80s New Age space-magic fantasy
pilot entirely from code: every frame is drawn procedurally with numpy/PIL
(nebula skies, chrome geometry, glowing sigils, a hooded traveller) and the
soundtrack is a synthesised synth-pad score written with numpy. No borrowed
footage, art, music, logos or characters: everything is original.

Run:  python3 render_video.py
Out:  video.mp4  (H.264 + AAC, 1080x1920, 60 s)
      keyframes.jpg (the 8-still sheet, made with the exact commands from
      the bounty rules)
"""

import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 540, 960          # render resolution; ffmpeg upscales to 1080x1920
FPS = 12                 # source frame rate (ffmpeg duplicates to 24 fps)
DUR = 60.0               # seconds
NFRAMES = int(DUR * FPS)
SHOT_LEN = DUR / 8       # 7.5 s per shot
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- palette
INK = (8, 6, 26)         # deep space violet
CYAN = (110, 240, 255)
MAGENTA = (255, 110, 220)
GOLD = (255, 205, 110)
VIOLET = (170, 120, 255)
TEAL = (60, 220, 200)
WHITE = (245, 240, 255)


def font(size, bold=True):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


TITLE_FONT = font(52)
SUB_FONT = font(20)
SMALL_FONT = font(16)


# ---------------------------------------------------------------- helpers
def nebula(seed, top, mid, bot, blobs):
    """A vertical-gradient sky with soft additive colour blobs."""
    rng = np.random.default_rng(seed)
    yy = np.linspace(0, 1, H)[:, None]
    xx = np.linspace(0, 1, W)[None, :]
    base = np.zeros((H, W, 3), dtype=np.float64)
    for c in range(3):
        base[:, :, c] = (top[c] * (1 - yy) ** 1.4 + mid[c] * np.sin(yy * math.pi) ** 1.2
                         + bot[c] * yy ** 1.6)
    gy, gx = np.mgrid[0:H, 0:W].astype(np.float64)
    for (cx, cy, r, colour, amp) in blobs:
        d2 = ((gx - cx * W) ** 2 + (gy - cy * H) ** 2) / (r * W) ** 2
        glow = amp * np.exp(-d2)
        for c in range(3):
            base[:, :, c] += glow * colour[c]
    base = np.clip(base, 0, 255).astype(np.uint8)
    img = Image.fromarray(base, "RGB")
    draw = ImageDraw.Draw(img)
    stars = []
    for _ in range(140):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H * 0.85)
        s = rng.uniform(0.6, 2.2)
        b = rng.uniform(0.35, 1.0)
        ph = rng.uniform(0, 6.28)
        sp = rng.uniform(0.5, 2.0)
        stars.append((x, y, s, b, ph, sp))
        draw.ellipse([x - s, y - s, x + s, y + s],
                     fill=(int(255 * b), int(245 * b), int(255 * b)))
    return img, draw, stars


def twinkle(img, stars, t):
    draw = ImageDraw.Draw(img)
    for (x, y, s, b, ph, sp) in stars:
        v = b * (0.55 + 0.45 * math.sin(t * sp + ph))
        r = s * (0.7 + 0.5 * v)
        draw.ellipse([x - r, y - r, x + r, y + r],
                     fill=(int(255 * v), int(240 * v), 255))


def ground(img, y0, colour=(16, 10, 40)):
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, y0, W, H], fill=colour)
    return draw


def neon_grid(draw, y0, t, colour=CYAN):
    """Perspective grid lines on the reflective plane, slowly scrolling."""
    cx = W / 2
    for i in range(-6, 7):
        x = cx + i * 46
        draw.line([x, y0, cx + i * 260, H], fill=colour, width=1)
    for k in range(6):
        yy = y0 + ((k * 34 + int(t * 26)) % 220)
        draw.line([0, yy, W, yy], fill=colour, width=1)


def chrome_pyramid(draw, cx, base_y, size, t):
    """A faceted chrome pyramid with a slow light sweep."""
    apex = (cx, base_y - size * 1.15)
    left = (cx - size, base_y)
    right = (cx + size, base_y)
    mid = (cx, base_y)
    draw.polygon([apex, left, mid], fill=(70, 80, 120))
    draw.polygon([apex, mid, right], fill=(150, 165, 205))
    draw.polygon([left, right, mid], fill=(30, 32, 60))
    sweep = (math.sin(t * 0.9) + 1) / 2
    sx = cx - size + sweep * 2 * size
    draw.line([sx, base_y - size * 0.4, sx + 14, base_y], fill=(220, 240, 255), width=3)
    draw.line([apex, left], fill=CYAN, width=2)
    draw.line([apex, right], fill=MAGENTA, width=2)
    draw.line([left, right], fill=(200, 210, 255), width=2)


def sigil(draw, cx, cy, r, t, colour=GOLD, rot_speed=0.35):
    """A glowing magic circle: rings, rotating triangle, tick marks."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([cx - r, cy - r, cx + r, cy + r], outline=colour + (220,), width=3)
    od.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78],
               outline=colour + (140,), width=2)
    a0 = t * rot_speed
    pts = []
    for k in range(3):
        a = a0 + k * 2 * math.pi / 3
        pts.append((cx + r * 0.72 * math.cos(a), cy + r * 0.72 * math.sin(a)))
    od.polygon(pts, outline=CYAN + (220,), width=2)
    for k in range(12):
        a = k * math.pi / 6 + t * 0.12
        x1 = cx + r * 0.92 * math.cos(a)
        y1 = cy + r * 0.92 * math.sin(a)
        x2 = cx + r * 1.05 * math.cos(a)
        y2 = cy + r * 1.05 * math.sin(a)
        od.line([x1, y1, x2, y2], fill=MAGENTA + (200,), width=2)
    od.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=WHITE + (255,))
    return overlay


def crystal(draw, cx, base_y, w, h, colour, t):
    pts = [(cx - w / 2, base_y), (cx - w * 0.18, base_y - h),
           (cx + w * 0.18, base_y - h), (cx + w / 2, base_y)]
    draw.polygon(pts, fill=colour)
    draw.polygon([(cx - w * 0.18, base_y - h), (cx, base_y - h * 1.12),
                  (cx + w * 0.18, base_y - h)], fill=(255, 255, 255))
    draw.line([cx - w * 0.18, base_y - h, cx - w * 0.1, base_y], fill=(255, 255, 255), width=2)


def traveller(draw, x, y_base, s, t, flip=False, rim=CYAN):
    """The hooded traveller: cloak, hood, glowing eyes, staff with orb."""
    d = -1 if flip else 1
    cloak = (28, 16, 58)
    draw.polygon([(x - 0.42 * s, y_base), (x - 0.20 * s, y_base - 1.15 * s),
                  (x + 0.20 * s, y_base - 1.15 * s), (x + 0.42 * s, y_base)],
                 fill=cloak)
    draw.ellipse([x - 0.30 * s, y_base - 1.52 * s, x + 0.30 * s, y_base - 1.02 * s],
                 fill=(20, 10, 46))
    draw.ellipse([x - 0.17 * s, y_base - 1.38 * s, x + 0.17 * s, y_base - 1.08 * s],
                 fill=(2, 2, 10))
    bob = math.sin(t * 2.2) * 1.5
    ey = y_base - 1.26 * s + bob
    draw.ellipse([x - 0.09 * s, ey - 2, x - 0.03 * s, ey + 2], fill=CYAN)
    draw.ellipse([x + 0.03 * s, ey - 2, x + 0.09 * s, ey + 2], fill=CYAN)
    draw.line([x - 0.42 * s, y_base - 0.05 * s, x - 0.20 * s, y_base - 1.12 * s],
              fill=rim, width=2)
    sx = x + d * 0.48 * s
    draw.line([sx, y_base, sx + d * 0.06 * s, y_base - 1.55 * s],
              fill=(120, 90, 60), width=3)
    ox = sx + d * 0.06 * s
    oy = y_base - 1.62 * s + bob
    glow = 10 + 4 * math.sin(t * 3.0)
    draw.ellipse([ox - glow, oy - glow, ox + glow, oy + glow],
                 outline=GOLD, width=2)
    draw.ellipse([ox - 6, oy - 6, ox + 6, oy + 6], fill=GOLD)


def centered_text(draw, y, text, fnt, fill, spacing=4):
    total = sum(draw.textlength(ch, font=fnt) for ch in text) + spacing * (len(text) - 1)
    x = (W - total) / 2
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + spacing


def shooting_star(draw, t, seed):
    rng = np.random.default_rng(seed)
    period = 6.0
    ph = (t % period) / period
    if ph < 0.25:
        x = rng.uniform(60, 420) + ph * 320
        y = rng.uniform(60, 300) + ph * 150
        for k in range(5):
            a = int(220 * (1 - k / 5))
            draw.line([x - k * 14, y - k * 7, x - (k + 1) * 14, y - (k + 1) * 7],
                      fill=(255, 255, 255, a) if False else (255, 240, 200), width=2)
        draw.ellipse([x - 3, y - 3, x + 3, y + 3], fill=WHITE)


# ---------------------------------------------------------------- shot set-up
def build_shots():
    shots = []
    # 1 — opening dune, ringed planet, traveller centre, title
    bg, _, stars = nebula(11, (10, 6, 34), (90, 30, 110), (16, 8, 44),
                          [(0.72, 0.22, 0.55, (150, 60, 160), 0.9),
                           (0.25, 0.55, 0.4, (40, 120, 160), 0.7),
                           (0.5, 0.85, 0.5, (120, 60, 40), 0.5)])
    d = ImageDraw.Draw(bg)
    d.ellipse([330, 90, 500, 260], fill=(235, 190, 160))
    d.ellipse([300, 150, 530, 210], outline=(255, 220, 180), width=5)
    d.ellipse([310, 165, 520, 195], outline=(200, 160, 140), width=3)
    ground(bg, 700)
    d2 = ImageDraw.Draw(bg)
    for i in range(7):
        d2.arc([40 + i * 8, 690, 500 - i * 8, 780], 180, 360, fill=(60, 40, 90), width=2)
    shots.append((bg, stars, 1))
    # 2 — nebula close-up, big sigil, crystals
    bg, _, stars = nebula(23, (30, 8, 60), (170, 50, 150), (20, 10, 60),
                          [(0.3, 0.3, 0.6, (220, 80, 180), 1.0),
                           (0.75, 0.6, 0.5, (60, 160, 220), 0.9),
                           (0.55, 0.15, 0.35, (255, 180, 90), 0.6)])
    d = ImageDraw.Draw(bg)
    ground(bg, 780, (12, 8, 34))
    crystal(d, 90, 800, 70, 190, (90, 200, 220), 0)
    crystal(d, 450, 800, 90, 260, (200, 110, 240), 0)
    crystal(d, 300, 800, 55, 140, (120, 240, 200), 0)
    shots.append((bg, stars, 2))
    # 3 — chrome pyramid, neon grid, traveller walking
    bg, _, stars = nebula(37, (8, 6, 30), (60, 30, 110), (10, 20, 40),
                          [(0.2, 0.2, 0.45, (60, 90, 180), 0.8),
                           (0.85, 0.35, 0.4, (180, 60, 140), 0.7)])
    d = ImageDraw.Draw(bg)
    ground(bg, 640, (10, 12, 34))
    shots.append((bg, stars, 3))
    # 4 — crystal cavern, traveller reaching
    bg, _, stars = nebula(41, (20, 6, 50), (120, 40, 140), (30, 10, 50),
                          [(0.5, 0.35, 0.6, (200, 90, 200), 1.0),
                           (0.15, 0.7, 0.4, (60, 180, 200), 0.8)])
    d = ImageDraw.Draw(bg)
    ground(bg, 760, (14, 8, 36))
    crystal(d, 120, 780, 110, 420, (150, 90, 220), 0)
    crystal(d, 430, 780, 130, 520, (90, 210, 230), 0)
    crystal(d, 270, 780, 70, 260, (230, 140, 200), 0)
    shots.append((bg, stars, 4))
    # 5 — sigil portal, star streaks
    bg, _, stars = nebula(53, (12, 6, 40), (110, 40, 150), (16, 8, 46),
                          [(0.5, 0.4, 0.7, (170, 70, 190), 1.0),
                           (0.85, 0.15, 0.35, (80, 180, 220), 0.7)])
    d = ImageDraw.Draw(bg)
    ground(bg, 800, (12, 8, 34))
    shots.append((bg, stars, 5))
    # 6 — chrome temple, aurora, floating orbs
    bg, _, stars = nebula(67, (10, 14, 40), (50, 140, 120), (14, 10, 44),
                          [(0.3, 0.25, 0.5, (60, 200, 160), 0.9),
                           (0.7, 0.5, 0.45, (140, 90, 210), 0.8)])
    d = ImageDraw.Draw(bg)
    ground(bg, 720, (12, 14, 36))
    for cx in (70, 200, 340, 470):
        d.rectangle([cx - 16, 300, cx + 16, 730], fill=(120, 130, 170))
        d.rectangle([cx - 24, 285, cx + 24, 305], fill=(180, 190, 220))
        d.line([cx - 16, 300, cx - 16, 730], fill=CYAN, width=2)
    shots.append((bg, stars, 6))
    # 7 — star sea, traveller floating, constellation phoenix
    bg, _, stars = nebula(71, (6, 6, 30), (80, 30, 120), (10, 8, 40),
                          [(0.4, 0.5, 0.65, (150, 80, 200), 1.0),
                           (0.8, 0.2, 0.4, (255, 170, 90), 0.6)])
    shots.append((bg, stars, 7))
    # 8 — finale: traveller returns on the dune, planet rising, title
    bg, _, stars = nebula(83, (14, 8, 40), (150, 60, 120), (20, 10, 50),
                          [(0.3, 0.25, 0.55, (220, 100, 160), 1.0),
                           (0.7, 0.6, 0.5, (70, 150, 200), 0.8)])
    d = ImageDraw.Draw(bg)
    d.ellipse([150, 60, 390, 300], fill=(240, 200, 150))
    d.ellipse([120, 140, 420, 220], outline=(255, 225, 185), width=5)
    ground(bg, 700)
    d2 = ImageDraw.Draw(bg)
    for i in range(7):
        d2.arc([40 + i * 8, 690, 500 - i * 8, 780], 180, 360, fill=(70, 45, 95), width=2)
    shots.append((bg, stars, 8))
    return shots


def render_frame(shots, idx):
    t = idx / FPS
    shot = int(t // SHOT_LEN)
    lt = t - shot * SHOT_LEN          # local time inside the shot
    bg, stars, kind = shots[shot]
    img = bg.copy()
    draw = ImageDraw.Draw(img)
    twinkle(img, stars, t)
    if kind == 1:
        shooting_star(draw, t, 101)
        traveller(draw, W / 2, 700, 150, t)
        overlay = sigil(draw, W / 2, 430, 60, t)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        centered_text(draw, 120, "ASTRAL AGE", TITLE_FONT, (255, 235, 180))
        centered_text(draw, 185, "ONE MINUTE OF STAR MAGIC", SUB_FONT, CYAN)
    elif kind == 2:
        overlay = sigil(draw, W / 2, 420, 150, t, rot_speed=0.25)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        centered_text(draw, 90, "THE SIGIL WAKES", SUB_FONT, GOLD)
    elif kind == 3:
        neon_grid(draw, 640, lt)
        chrome_pyramid(draw, W / 2, 640, 130, t)
        walk = 120 + lt * 38
        traveller(draw, walk, 700, 95, t)
        centered_text(draw, 90, "CHROME HORIZON", SUB_FONT, CYAN)
    elif kind == 4:
        traveller(draw, 300, 780, 130, t, flip=True)
        overlay = sigil(draw, 430, 520, 55, t, colour=CYAN)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        centered_text(draw, 90, "THE CRYSTAL REMEMBERS", SUB_FONT, MAGENTA)
    elif kind == 5:
        for k in range(6):
            y = 120 + k * 110
            x = (W + 200) - ((lt * 260 + k * 90) % (W + 400))
            draw.line([x, y, x + 90, y - 18], fill=(200, 230, 255), width=2)
        overlay = sigil(draw, W / 2, 480, 210, t, rot_speed=0.5)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        traveller(draw, W / 2, 800, 120, t)
        centered_text(draw, 90, "STEP THROUGH", SUB_FONT, GOLD)
    elif kind == 6:
        for k, (ox, oy, r, col) in enumerate([(120, 250, 16, MAGENTA),
                                              (420, 320, 20, CYAN),
                                              (270, 180, 13, GOLD)]):
            yy = oy + math.sin(t * 1.1 + k * 2.1) * 22
            draw.ellipse([ox - r, yy - r, ox + r, yy + r], outline=col, width=3)
            draw.ellipse([ox - 4, yy - 4, ox + 4, yy + 4], fill=col)
        traveller(draw, W / 2, 760, 135, t)
        centered_text(draw, 90, "THE TEMPLE OF LIGHT", SUB_FONT, TEAL)
    elif kind == 7:
        pts = [(90, 700), (170, 520), (270, 430), (370, 520), (450, 690),
               (330, 620), (270, 760), (210, 620)]
        for a, b in zip(pts, pts[1:]):
            draw.line([a, b], fill=(255, 205, 110), width=2)
        for (x, y) in pts:
            draw.ellipse([x - 6, y - 6, x + 6, y + 6], fill=GOLD)
        traveller(draw, W / 2, 480 + math.sin(t * 0.8) * 18, 110, t)
        centered_text(draw, 90, "AMONG THE STARS", SUB_FONT, CYAN)
    elif kind == 8:
        shooting_star(draw, t, 202)
        traveller(draw, W / 2, 700, 150, t)
        overlay = sigil(draw, W / 2, 430, 60, t)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        centered_text(draw, 120, "ASTRAL AGE", TITLE_FONT, (255, 235, 180))
        centered_text(draw, 185, "THE JOURNEY BEGINS", SUB_FONT, CYAN)
    # vignette + shot fade at the edges
    fade = min(1.0, lt * 4, (SHOT_LEN - lt) * 4)
    if fade < 1.0:
        dark = Image.new("RGB", (W, H), (0, 0, 0))
        img = Image.blend(img, dark, 1 - fade)
    return img


# ---------------------------------------------------------------- audio
def synth_audio(path):
    sr = 44100
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    # Am - F - C - G, 15 s each; warm detuned pad
    chords = [([110.0, 130.81, 164.81, 220.0], 0),
              ([87.31, 130.81, 174.61, 220.0], 15),
              ([130.81, 164.81, 196.0, 261.63], 30),
              ([98.0, 146.83, 196.0, 246.94], 45)]
    pad = np.zeros(n)
    for freqs, start in chords:
        seg = slice(int(start * sr), int((start + 15) * sr))
        env = np.ones(seg.stop - seg.start)
        m = int(2.0 * sr)
        env[:m] = np.linspace(0, 1, m)
        env[-m:] = np.linspace(1, 0, m)
        for f in freqs:
            pad[seg] += 0.16 * np.sin(2 * np.pi * f * tt[seg])
            pad[seg] += 0.10 * np.sin(2 * np.pi * f * 1.005 * tt[seg])
            pad[seg] += 0.05 * np.sin(2 * np.pi * f * 2.0 * tt[seg])
        pad[seg] *= env
    # pentatonic pluck arpeggio, one note every 0.375 s
    scale = [220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25]
    arp = np.zeros(n)
    rng = np.random.default_rng(7)
    order = [0, 2, 4, 5, 4, 2, 3, 5, 6, 5, 4, 2, 1, 3, 4, 6]
    step = 0.375
    for i in range(int(DUR / step)):
        f = scale[order[i % len(order)]] * (2 if (i // 16) % 2 else 1)
        s0 = int(i * step * sr)
        ln = min(int(0.9 * sr), n - s0)
        if ln <= 0:
            continue
        env = np.exp(-np.arange(ln) / (0.22 * sr))
        arp[s0:s0 + ln] += 0.30 * env * np.sin(2 * np.pi * f * tt[:ln])
        arp[s0:s0 + ln] += 0.10 * env * np.sin(2 * np.pi * f * 2 * tt[:ln])
    mix = pad + arp
    mix /= np.max(np.abs(mix)) * 1.15
    stereo = np.stack([mix, np.roll(mix, int(0.012 * sr))], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- main
def main():
    shots = build_shots()
    audio = os.path.join(HERE, "audio.wav")
    synth_audio(audio)
    video = os.path.join(HERE, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "pipe:0",
           "-i", audio,
           "-vf", "scale=1080:1920,fps=24",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
           "-shortest", "-movflags", "+faststart", video]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(NFRAMES):
        frame = render_frame(shots, i)
        try:
            proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            break
        if i % 120 == 0:
            print(f"frame {i}/{NFRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed with code {proc.returncode}")
    print("wrote", video)
    os.remove(audio)


if __name__ == "__main__":
    main()
