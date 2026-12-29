#!/usr/bin/env python3
"""스타 승률표 · 승부의 신 PWA 아이콘 생성기.

Brood War 전술 스코어보드 느낌: 어두운 강철 배경 + 금빛 방패 + 트로피 + 시안 별.
사용법: python3 tools/make_icons.py  (starcraft-pwa/ 안에서 실행)
생성 파일: icon-192.png, icon-512.png, icon-maskable-512.png
"""
import math
import os
from PIL import Image, ImageDraw, ImageFilter, ImageChops

S = 1024  # 작업 캔버스
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..'))

BG_TOP = (20, 35, 58)
BG_BOT = (7, 12, 18)
GOLD_TOP = (255, 240, 184)
GOLD_MID = (255, 201, 69)
GOLD_BOT = (185, 118, 20)
STEEL_TOP = (46, 70, 100)
STEEL_BOT = (17, 27, 40)
CYAN = (84, 170, 255)
STAR = (234, 248, 255)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def vgrad(size, top, bottom):
    w, h = size
    strip = Image.new('RGB', (1, h))
    for y in range(h):
        strip.putpixel((0, y), lerp(top, bottom, y / max(1, h - 1)))
    return strip.resize((w, h))


def poly_mask(points, size=S):
    m = Image.new('L', (size, size), 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    return m


def star_points(cx, cy, r_out, r_in, n=5, rot=-90):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180 / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def build(scale=1.0, rounded=True):
    """scale=1.0 일반 아이콘, scale≈0.78 마스커블용(안전 영역)."""
    canvas = Image.new('RGBA', (S, S), (0, 0, 0, 0))

    # --- 배경 ---
    bg = vgrad((S, S), BG_TOP, BG_BOT).convert('RGBA')
    # 상단 은은한 시안 글로우
    glow_top = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_top)
    gd.ellipse([S * 0.08, -S * 0.42, S * 0.92, S * 0.46], fill=(60, 120, 190, 90))
    glow_top = glow_top.filter(ImageFilter.GaussianBlur(70))
    bg = Image.alpha_composite(bg, glow_top)
    # 레이더 격자
    grid = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    gr = ImageDraw.Draw(grid)
    step = 64
    for i in range(0, S + 1, step):
        gr.line([(i, 0), (i, S)], fill=(94, 152, 212, 20), width=2)
        gr.line([(0, i), (S, i)], fill=(94, 152, 212, 20), width=2)
    bg = Image.alpha_composite(bg, grid)

    canvas = bg

    # --- 디자인 레이어 (스케일 적용) ---
    layer = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    cx = S / 2
    cy = S / 2

    def T(x, y):
        """중앙 기준 scale 변환."""
        return (cx + (x - S / 2) * scale, cy + (y - S / 2) * scale)

    def s(v):
        return v * scale

    # 방패 외곽 좌표
    shield = [
        T(cx - 300, 196),
        T(cx - 190, 150),
        T(cx, 178),
        T(cx + 190, 150),
        T(cx + 300, 196),
        T(cx + 300, 560),
        T(cx + 250, 690),
        T(cx + 140, 800),
        T(cx, 884),
        T(cx - 140, 800),
        T(cx - 250, 690),
        T(cx - 300, 560),
    ]

    # 1) 방패 골드 글로우
    glow = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    gdr = ImageDraw.Draw(glow)
    gdr.line(shield + [shield[0]], fill=(255, 196, 70, 150), width=int(s(46)), joint='curve')
    glow = glow.filter(ImageFilter.GaussianBlur(int(s(42))))
    layer = Image.alpha_composite(layer, glow)

    # 2) 방패 채우기 (강철 그라데이션)
    smask = poly_mask(shield)
    steel = vgrad((S, S), STEEL_TOP, STEEL_BOT).convert('RGBA')
    layer.paste(steel, (0, 0), smask)

    # 방패 안쪽 하이라이트 (위쪽 밝은 면)
    hi = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(hi).polygon(
        [T(cx - 270, 214), T(cx, 244), T(cx + 270, 214), T(cx + 270, 330), T(cx - 270, 330)],
        fill=(120, 170, 220, 34),
    )
    hi.putalpha(ImageChops.multiply(hi.split()[3], smask))
    layer = Image.alpha_composite(layer, hi)

    # 3) 방패 테두리 (골드)
    dr = ImageDraw.Draw(layer)
    dr.line(shield + [shield[0]], fill=(255, 209, 92, 255), width=int(s(16)), joint='curve')
    # 안쪽 얇은 시안 라인
    inner = [T(cx + (x - cx) * 0.86, cy + (y - cy) * 0.86) for (x, y) in shield]
    dr.line(inner + [inner[0]], fill=(84, 170, 255, 150), width=max(2, int(s(5))), joint='curve')

    # 4) 트로피 (골드)
    trophy_mask = Image.new('L', (S, S), 0)
    td = ImageDraw.Draw(trophy_mask)

    bowl = [
        T(cx - 118, 318),
        T(cx + 118, 318),
        T(cx + 112, 388),
        T(cx + 92, 452),
        T(cx + 58, 500),
        T(cx + 30, 520),
        T(cx - 30, 520),
        T(cx - 58, 500),
        T(cx - 92, 452),
        T(cx - 112, 388),
    ]
    td.polygon(bowl, fill=255)
    # 손잡이
    w = int(s(24))
    td.arc([T(cx - 205, 344)[0], T(cx - 205, 344)[1], T(cx - 96, 470)[0], T(cx - 96, 470)[1]], 90, 270, fill=255, width=w)
    td.arc([T(cx + 96, 344)[0], T(cx + 96, 344)[1], T(cx + 205, 470)[0], T(cx + 205, 470)[1]], -90, 90, fill=255, width=w)
    # 줄기
    td.rectangle([T(cx - 18, 516)[0], T(cx - 18, 516)[1], T(cx + 18, 592)[0], T(cx + 18, 592)[1]], fill=255)
    td.ellipse([T(cx - 38, 566)[0], T(cx - 38, 566)[1], T(cx + 38, 604)[0], T(cx + 38, 604)[1]], fill=255)
    # 받침
    td.polygon([T(cx - 76, 606), T(cx + 76, 606), T(cx + 118, 672), T(cx - 118, 672)], fill=255)
    td.rounded_rectangle([T(cx - 142, 668)[0], T(cx - 142, 668)[1], T(cx + 142, 710)[0], T(cx + 142, 710)[1]], radius=int(s(14)), fill=255)

    # 트로피 그림자
    shadow = trophy_mask.filter(ImageFilter.GaussianBlur(int(s(18))))
    shadow_layer = Image.new('RGBA', (S, S), (0, 0, 0, 120))
    shadow_layer.putalpha(ImageChops.multiply(shadow, smask).point(lambda v: int(v * 0.55)))
    layer = Image.alpha_composite(layer, ImageChops.offset(shadow_layer, 0, int(s(14))))

    gold = vgrad((S, S), GOLD_TOP, GOLD_BOT).convert('RGBA')
    # 중간 톤 보정 (가운데 밝게)
    mid_band = Image.new('RGBA', (S, S), (255, 205, 80, 0))
    mid_band.putalpha(trophy_mask.point(lambda v: int(v * 0.35)))
    layer.paste(gold, (0, 0), trophy_mask)
    layer = Image.alpha_composite(layer, mid_band)

    # 트로피 하이라이트 (왼쪽 밝은 반사)
    hl_mask = Image.new('L', (S, S), 0)
    hd = ImageDraw.Draw(hl_mask)
    hd.polygon([T(cx - 100, 334), T(cx - 66, 334), T(cx - 68, 440), T(cx - 86, 440)], fill=120)
    hd.polygon([T(cx - 140, 676), T(cx + 140, 676), T(cx + 140, 686), T(cx - 140, 686)], fill=90)
    hl_mask = ImageChops.multiply(hl_mask, trophy_mask)
    hl_layer = Image.new('RGBA', (S, S), (255, 250, 225, 255))
    hl_layer.putalpha(hl_mask)
    layer = Image.alpha_composite(layer, hl_layer)

    # 5) 트로피 위 별 (시안 화이트)
    star_pts = star_points(cx, 410, s(52), s(22))
    star_mask = poly_mask(star_pts)
    star_glow = Image.new('RGBA', (S, S), (140, 210, 255, 0))
    star_glow.putalpha(star_mask.filter(ImageFilter.GaussianBlur(int(s(18)))).point(lambda v: min(255, int(v * 1.4))))
    layer = Image.alpha_composite(layer, star_glow)
    star_layer = Image.new('RGBA', (S, S), STAR + (255,))
    layer.paste(star_layer, (0, 0), star_mask)

    # 6) HUD 모서리 브래킷 (시안)
    hud = ImageDraw.Draw(layer)
    bw = int(s(8))
    L = s(74)
    pad = s(96)
    col = (84, 170, 255, 170)
    for ox, oy, dx, dy in [(pad, pad, 1, 1), (S - pad, pad, -1, 1), (pad, S - pad, 1, -1), (S - pad, S - pad, -1, -1)]:
        hud.line([(ox, oy), (ox + dx * L, oy)], fill=col, width=bw)
        hud.line([(ox, oy), (ox, oy + dy * L)], fill=col, width=bw)

    canvas = Image.alpha_composite(canvas, layer)

    # 둥근 모서리 (일반 아이콘만)
    if rounded:
        rad = 190
        rmask = Image.new('L', (S, S), 0)
        ImageDraw.Draw(rmask).rounded_rectangle([0, 0, S - 1, S - 1], radius=rad, fill=255)
        out = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        out.paste(canvas, (0, 0), rmask)
        canvas = out
    return canvas


def main():
    normal = build(scale=1.0, rounded=True)
    normal.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT, 'icon-512.png'))
    normal.resize((192, 192), Image.LANCZOS).save(os.path.join(OUT, 'icon-192.png'))

    maskable = build(scale=0.80, rounded=False)
    maskable.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT, 'icon-maskable-512.png'))
    print('icons written to', OUT)


if __name__ == '__main__':
    main()
