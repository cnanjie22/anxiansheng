# -*- coding: utf-8 -*-
"""
通用「校企联合」小红书视觉引擎
=================================================================
换项目只改 Theme 里的颜色和机构名，模板逻辑不用动。

四个模板（都对标高校类目账号的高互动结构，但用自有配色与文案）：
  T1  竖排大字侧栏   —— 品牌识别锤，最适合"我们要被记住"
  T2  全幅实景+阶梯课表 —— 课程体系/班型，最适合"把课摊开给你看"
  T3  皮革底+拼贴实景 —— 理念/差异化，最适合"我们凭什么是我们"
  T4  大字压图+三宫格 —— 成果/成本，最适合"给你看证据"

配色变量见 Theme。
"""
import os, pathlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

W, H = 1242, 1656          # 3:4 竖版 = 小红书标准


class Theme:
    """一个主题 = 一套配色 + 机构信息。"""
    def __init__(self,
                 school="", school_en="", college="", partner="",
                 kicker="", footer_cn="", footer_en="",
                 ink="#2B1A12", brown="#6B3A26", brown_d="#4A2517",
                 gold="#C9964A", gold_l="#E5C07B",
                 cream="#F5EDE0", cream_d="#E4D5BE",
                 accent="#8C2B1E", accent2="#3F5B3A",
                 badge_letter="H", badge_mark="paw"):
        self.school, self.school_en = school, school_en
        self.college, self.partner = college, partner
        self.kicker, self.footer_cn, self.footer_en = kicker, footer_cn, footer_en
        self.INK, self.BROWN, self.BROWN_D = ink, brown, brown_d
        self.GOLD, self.GOLD_L = gold, gold_l
        self.CREAM, self.CREAM_D = cream, cream_d
        self.RED, self.GREEN = accent, accent2
        self.badge_letter, self.badge_mark = badge_letter, badge_mark


# ---- 字体 ----
F_BLACK = r"C:\Windows\Fonts\simhei.ttf"
F_HEI   = r"C:\Windows\Fonts\msyhbd.ttc"
F_REG   = r"C:\Windows\Fonts\msyh.ttc"
F_KAI   = r"C:\Windows\Fonts\simkai.ttf"
F_SERIF = r"C:\Windows\Fonts\simsun.ttc"

_fc = {}
def F(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]

def fb(s): return F(F_BLACK, s)
def fh(s): return F(F_HEI, s)
def fr(s): return F(F_REG, s)
def fk(s): return F(F_KAI, s)
def fs(s): return F(F_SERIF, s)


def tw(d, t, f):
    b = d.textbbox((0, 0), t, font=f); return b[2]-b[0]

def wrap(d, text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        if tw(d, cur+ch, font) <= max_w: cur += ch
        else:
            if cur: lines.append(cur)
            cur = ch
    if cur: lines.append(cur)
    return lines

def block(d, xy, text, font, fill, max_w, lh=None, align="left", max_lines=None):
    x, y = xy
    lh = lh or int(font.size*1.45)
    lines = wrap(d, text, font, max_w)
    if max_lines: lines = lines[:max_lines]
    for ln in lines:
        if align == "center":   d.text((x+(max_w-tw(d,ln,font))/2, y), ln, font=font, fill=fill)
        elif align == "right":  d.text((x+max_w-tw(d,ln,font), y), ln, font=font, fill=fill)
        else:                  d.text((x, y), ln, font=font, fill=fill)
        y += lh
    return y

def rgba(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2],16), int(h[2:4],16), int(h[4:6],16), a)

def rr(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def leather(im, box, base, seed=7):
    """仿皮革/纸纹质感——质感来源，比纯色块高级一个档"""
    w = int(box[2]-box[0]); h = int(box[3]-box[1])
    if w <= 0 or h <= 0: return
    import random
    tex = Image.new("L", (w//3 or 1, h//3 or 1))
    px = tex.load(); random.seed(seed)
    for y in range(tex.height):
        for x in range(tex.width):
            v = 128 + random.randint(-16, 16)
            if random.random() < 0.10: v += random.randint(-10, 10)
            px[x, y] = max(0, min(255, v))
    tex = tex.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.6))
    layer = Image.new("RGBA", (w, h), rgba(base, 255))
    dark = Image.new("RGBA", (w, h), (30, 14, 8, 255))
    mask = Image.eval(tex, lambda v: int(abs(v-128)*1.15)).point(lambda v: min(v, 70))
    layer = Image.composite(dark, layer, mask)
    fib = Image.new("RGBA", (w, h), (0, 0, 0, 0)); fd = ImageDraw.Draw(fib)
    for xx in range(0, w, random.choice([5, 6, 7, 9])):
        fd.line([(xx, 0), (xx + random.randint(-2, 2), h)], fill=(20, 8, 4, random.randint(2, 7)), width=1)
    layer = Image.alpha_composite(layer, fib.filter(ImageFilter.GaussianBlur(0.8)))
    blot = Image.new("RGBA", (w, h), (0, 0, 0, 0)); bd = ImageDraw.Draw(blot)
    for _ in range(46):
        bx_ = random.randint(0, w); by_ = random.randint(0, h); rad = random.randint(40, 170)
        tone = random.choice([(255, 235, 205, random.randint(5, 13)),
                              (0, 0, 0, random.randint(5, 14))])
        bd.ellipse([bx_-rad, by_-rad, bx_+rad, by_+rad], fill=tone)
    layer = Image.alpha_composite(layer, blot.filter(ImageFilter.GaussianBlur(26)))
    im.alpha_composite(layer, (int(box[0]), int(box[1])))
    dl2 = ImageDraw.Draw(im)
    for k in range(26):
        dl2.line([(box[2]-26+k, box[1]), (box[2]-26+k, box[3])],
                 fill=(30, 14, 8, int(90*(1-k/26))))


def vtext(d, x, y, text, font, fill, gap=8):
    """竖排文字——这类账号最核心的识别锤"""
    yy = y
    for ch in text:
        if ch == " ":
            yy += font.size*0.4; continue
        d.text((x, yy), ch, font=font, fill=fill)
        yy += font.size + gap
    return yy


def fit_cover(path, size):
    im = Image.open(path).convert("RGB")
    tw_, th_ = size
    r = max(tw_/im.width, th_/im.height)
    im = im.resize((int(im.width*r)+1, (int(im.height*r)+1)), Image.LANCZOS)
    left = (im.width-tw_)//2; top = (im.height-th_)//2
    return im.crop((left, top, left+tw_, top+th_))


def grade(im, warm=1.0, sat=1.0, bright=1.0, contrast=1.0):
    """统一色调，让所有素材落在同一套调子里"""
    im = ImageEnhance.Color(im).enhance(sat)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Contrast(im).enhance(contrast)
    if warm != 1.0:
        r, g, b = im.split()
        r = r.point(lambda v: min(255, int(v*warm)))
        b = b.point(lambda v: min(255, int(v*(2-warm))))
        im = Image.merge("RGB", (r, g, b))
    return im


def title_band(im, top, bot, alpha=175, solid_to=760, color=(16, 8, 4)):
    """★ 关键 ★
    标题带暗幕：矩形实心 + 上下羽化 + 右缘收口。
    解决「白字压在亮部实拍图上读不清」这个最常见翻车点，
    同时不把整张照片压灰（天空与主体依然通透）。
    """
    bh = bot - top
    if bh <= 0: return im
    band = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    for xx in range(W):
        a = alpha if xx <= solid_to else int(alpha * max(0.0, 1-(xx-solid_to)/(W-solid_to))**1.25)
        bd.line([(xx, 0), (xx, bh)], fill=color+(a,))
    mv_img = Image.new("L", (1, bh)); mv = mv_img.load()
    for yy in range(bh):
        t = yy/bh
        mv[0, yy] = int(255*min(1.0, min(t, 1-t)/0.22))
    mv_img = mv_img.resize((W, bh))
    band.putalpha(Image.composite(band.split()[3], Image.new("L", (W, bh), 0), mv_img))
    im.alpha_composite(band, (0, top))
    im.alpha_composite(band.filter(ImageFilter.GaussianBlur(24)), (0, top))
    return im


def brand_badge(d, x, y, r, theme, scale=1.0):
    """自制圆形徽章：首字母 + 爪印。
    ★ 绝不画校徽 ★ 校徽是注册商标，无授权使用有法律风险；
      自制图形占位，既保留"有个徽记"的视觉结构，又干净合法。"""
    d.ellipse([x, y, x+r*2, y+r*2], outline=theme.GOLD, width=max(2, int(4*scale)))
    d.text((x+r*0.62, y+r*0.16), theme.badge_letter, font=fb(int(r*1.15)), fill=theme.GOLD_L)
    px, py, s = x+r*1.42, y+r*1.30, r*0.62
    d.ellipse([px, py, px+s*0.34, py+s*0.34], fill=theme.GOLD_L)
    for ox, oy in [(0.02,-0.26),(0.24,-0.32),(0.48,-0.28),(0.68,-0.16)]:
        d.ellipse([px+s*ox, py+s*oy, px+s*(ox+0.16), py+s*(oy+0.22)], fill=theme.GOLD_L)


def footer_line(d, y, theme, text=None):
    t = text or theme.footer_en
    d.text((W//2 - tw(d, t, fr(20))//2, y), t, font=fr(20), fill=theme.GOLD_L)


def save(im, name, folder):
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, name)
    im.convert("RGB").save(p, quality=95)
    print("  saved", name)
    return p


# ============================================================
# T1 竖排大字侧栏
# ============================================================
def T1(photo, title_vert, sub_vert, items, out_name, theme, folder,
       badge=None, side_ratio=0.355):
    im = Image.new("RGBA", (W, H), rgba(theme.CREAM, 255))
    px = int(W*side_ratio)
    ph_img = fit_cover(photo, (W-px, H))
    ph_img = grade(ph_img, warm=1.05, sat=1.04, contrast=1.03)
    im.paste(ph_img, (px, 0))
    leather(im, (0, 0, px, H), theme.BROWN)
    d = ImageDraw.Draw(im)
    brand_badge(d, 58, 78, 34, theme, 0.85)
    d.text((146, 74), theme.school, font=fb(42), fill=theme.GOLD_L)
    d.text((146, 122), theme.college, font=fr(26), fill=theme.GOLD)
    d.text((58, 186), theme.school_en, font=fr(19), fill=theme.GOLD)
    vtext(d, 66, 262, title_vert, fb(74), theme.CREAM, gap=10)
    vtext(d, 176, 292, sub_vert, fr(34), theme.GOLD_L, gap=6)
    y = H - 312
    maxw = px - 132
    for it in items:
        fs_ = 27
        while fs_ > 16 and tw(d, it, fr(fs_)) > maxw:
            fs_ -= 1
        d.ellipse([66, y+9, 82, y+25], fill=theme.GOLD)
        d.text((98, y), it, font=fr(fs_), fill=theme.CREAM)
        y += 50
    d.text((66, H-118), theme.footer_en.split("  x  ")[0], font=fr(21), fill=theme.GOLD_L)
    d.text((66, H-84), theme.footer_en.split("  x  ")[1] if "  x  " in theme.footer_en else "",
           font=fr(21), fill=theme.GOLD_L)
    if badge:
        bx, by = px+54, H-176
        bw = tw(d, badge, fb(34)) + 56
        rr(d, [bx, by, bx+bw, by+74], 10, fill=rgba(theme.GOLD, 235))
        d.text((bx+28, by+19), badge, font=fb(34), fill=theme.INK)
    return save(im, out_name, folder)


# ============================================================
# T2 全幅实景 + 底部阶梯课表
# ============================================================
def T2(photo, kicker, title, subtitle, days, out_name, theme, folder, badge=None):
    im = Image.new("RGBA", (W, H), rgba(theme.CREAM, 255))
    top_h = int(H*0.60)
    ph_img = fit_cover(photo, (W, top_h))
    ph_img = grade(ph_img, warm=1.05, sat=1.08, contrast=1.04)
    im.paste(ph_img, (0, 0))

    # 底部渐变：实景下缘沉入米白区
    grad = Image.new("RGBA", (W, top_h), (0,0,0,0)); gd = ImageDraw.Draw(grad)
    for i in range(260):
        gd.line([(0, top_h-260+i), (W, top_h-260+i)],
                fill=(20,10,6,int(150*(i/260)**1.7)))
    im.alpha_composite(grad, (0,0))

    # ★ 标题带暗幕
    kicker_y = top_h - 448
    title_y  = kicker_y + 58
    sub_y    = title_y + 132
    title_band(im, kicker_y - 30, sub_y + 78, alpha=170, solid_to=840)

    d = ImageDraw.Draw(im)
    d.rounded_rectangle([40, 40, 620, 146], radius=12, fill=(26, 14, 8, 190))
    brand_badge(d, 62, 58, 30, theme, 0.8)
    d.text((140, 52), theme.school, font=fb(38), fill=theme.GOLD_L)
    d.text((140, 100), f"{theme.college} · {theme.kicker}", font=fr(24), fill=theme.CREAM)

    if kicker:
        d.text((72, kicker_y), kicker, font=fr(32), fill=theme.GOLD_L)
    d.rectangle([72, title_y+6, 84, title_y+112], fill=theme.GOLD)
    d.text((108, title_y), title, font=fb(96), fill="#FFFFFF")
    d.text((108, sub_y), subtitle, font=fr(38), fill=theme.CREAM)

    # ★ 阶梯：高度按块数自适应，保证最高块不顶进图片区
    by = top_h + 26
    bottom_y = H - 96
    avail = bottom_y - by
    n = len(days)
    seg = (W - 120) / n
    h0_ratio = {2:0.86, 3:0.72, 4:0.60}.get(n, 0.52)
    step    = {2:0.14, 3:0.14, 4:0.13}.get(n, 0.06)
    ramp = [theme.BROWN, "#5C3020", "#52301F", theme.BROWN_D]
    dtsize = 38 if n <= 4 else (32 if n == 5 else 28)
    txtsize = 23 if n <= 4 else (20 if n == 5 else 18)
    lh = 34 if n <= 4 else (29 if n == 5 else 26)
    pad = 22 if n <= 4 else 14
    for i, (dt, dtxt) in enumerate(days):
        x0 = 60 + i*seg
        h = min(int(avail*(h0_ratio + step*i)), avail)
        y0 = bottom_y - h
        color = theme.RED if i == n-1 else ramp[i % 4]
        rr(d, [x0+4, y0, x0+seg-4, bottom_y], 10, fill=color)
        rr(d, [x0+4, y0, x0+seg-4, y0+6], 3, fill=rgba(theme.GOLD, 210))
        dd = ImageDraw.Draw(im)
        dd.text((x0+pad, y0+20), dt, font=fb(dtsize), fill=theme.GOLD_L)
        block(dd, (x0+pad, y0+20+dtsize+16), dtxt, fr(txtsize), theme.CREAM,
              seg-2*pad-8, lh=lh, max_lines=5)

    d.rectangle([0, H-92, W, H], fill=theme.INK)
    footer_line(d, H-62, theme, text=theme.footer_cn)
    if badge:
        bw = tw(d, badge, fb(30)) + 56
        rr(d, [60, H-152, 60+bw, H-108], 8, fill=rgba(theme.GOLD, 240))
        d.text((88, H-145), badge, font=fb(30), fill=theme.INK)
    return save(im, out_name, folder)


# ============================================================
# T3 皮革底 + 拼贴实景（通用参数版）
# ============================================================
def T3(photo, title, sub, tags, out_name, theme, folder,
       qa_title=None, qa=None, diff_title="三点不一样", diffs=None,
       badge=None, photo_h=400, footer_top=None):
    im = Image.new("RGBA", (W, H), rgba(theme.BROWN, 255))
    leather(im, (0, 0, W, H), theme.BROWN, seed=11)
    d = ImageDraw.Draw(im)
    brand_badge(d, 66, 60, 30, theme, 0.8)
    d.text((140, 56), theme.school, font=fb(38), fill=theme.GOLD_L)
    d.text((140, 100), f"{theme.college}{theme.kicker}", font=fr(23), fill=theme.GOLD)

    tfs = 84
    while tw(d, title, fb(tfs)) > W-132 and tfs > 48:
        tfs -= 4
    d.text((66, 160), title, font=fb(tfs), fill=theme.CREAM)
    sy = 160 + tfs + 24
    d.text((66, sy), sub, font=fr(36), fill=theme.GOLD_L)
    d.rectangle([66, sy+62, 66+92, sy+68], fill=theme.GOLD)

    pw = W-132
    st = fit_cover(photo, (pw, photo_h))
    st = grade(st, warm=1.06, sat=1.08, contrast=1.05).convert("RGBA")
    edge = Image.new("RGBA", st.size, (0,0,0,0))
    ImageDraw.Draw(edge).rounded_rectangle([0,0,st.width,st.height], radius=12,
                                           outline=theme.CREAM, width=9)
    st.alpha_composite(edge)
    im.paste(st, (66, sy+96), st)

    y = sy + 96 + photo_h + 28
    cx = 66
    for t in tags:
        tw_ = tw(d, t, fb(29)) + 40
        if cx + tw_ > W-66: break
        rr(d, [cx, y, cx+tw_, y+60], 30, fill=rgba(theme.GOLD, 230))
        d.text((cx+20, y+13), t, font=fb(29), fill=theme.INK)
        cx += tw_ + 16

    # ★ 信息块：高度按行数精确计算，条目基线严格落在块内
    qa_title = qa_title or f"为什么选{theme.school}？"
    qa = qa or ["学什么 · 课程模块与交付物",
                "在哪上 · 场地与设备",
                "谁陪着 · 师资与创业指导"]
    ROW = 46; qa_title_h = 68
    blk_h = qa_title_h + len(qa)*ROW + 18
    by = y + 90
    rr(d, [66, by, W-66, by+blk_h], 14, fill=rgba(theme.CREAM_D, 212))
    d = ImageDraw.Draw(im)
    d.text((96, by+26), qa_title, font=fb(36), fill=theme.BROWN)
    for i, t in enumerate(qa):
        ry_ = by + qa_title_h + i*ROW
        d.ellipse([98, ry_+8, 114, ry_+24], fill=theme.BROWN)
        d.text((130, ry_-2), t, font=fr(28), fill=theme.INK)

    diffs = diffs or [
        ("01", "学校教原理", "理论、体系与边界"),
        ("02", "企业教落地", "成本、定价与运营"),
        ("03", "两边一起教", "课堂与实训同堂"),
    ]
    ry = by + blk_h + 34
    d.text((66, ry), diff_title, font=fb(38), fill=theme.GOLD_L)
    d.rectangle([66, ry+58, 158, ry+64], fill=theme.GOLD)
    py = ry + 96
    cwid = int((W-132)/3) - 18
    for i, (n, t, sub2) in enumerate(diffs):
        pxx = 66 + i*(cwid+18)
        rr(d, [pxx, py, pxx+cwid, py+58], 10, fill=rgba(theme.GOLD, 235))
        d.text((pxx+18, py+12), n, font=fb(26), fill=theme.INK)
        d.text((pxx+64, py+14), t, font=fb(26), fill=theme.INK)
        block(d, (pxx+2, py+74), sub2, fr(23), theme.CREAM, cwid-10, lh=34, max_lines=3)

    if badge:
        bw = tw(d, badge, fb(28)) + 52
        rr(d, [66, py+120, 66+bw, py+172], 8, fill=rgba(theme.GOLD, 240))
        d.text((92, py+130), badge, font=fb(28), fill=theme.INK)

    bb = H-186
    d.rectangle([0, bb, W, H], fill=theme.INK)
    d = ImageDraw.Draw(im)
    d.text((66, bb+26), theme.footer_cn, font=fh(29), fill=theme.CREAM)
    d.text((66, bb+74), footer_top or theme.footer_en, font=fr(26), fill=theme.GOLD_L)
    footer_line(d, H-56, theme, text=theme.footer_cn)
    return save(im, out_name, folder)


# ============================================================
# T4 大字压图 + 三宫格（通用参数版）
# ============================================================
def T4(photo, title, ribbon, cards, out_name, theme, folder,
       three=None, mods=None, footer_top=None, footer_main=None):
    im = Image.new("RGBA", (W, H), rgba(theme.BROWN_D, 255))
    bg_h = 700
    bg = fit_cover(photo, (W, bg_h))
    bg = grade(bg, warm=1.10, sat=1.06, contrast=1.04)
    im.paste(bg, (0, 0))
    grad = Image.new("RGBA", (W, bg_h), (0,0,0,0)); gd = ImageDraw.Draw(grad)
    for i in range(bg_h):
        gd.line([(0,i),(W,i)], fill=(25,12,8,int(175*(1-i/bg_h)**1.5)))
    im.alpha_composite(grad, (0,0))

    # ★ 标题带暗幕
    title_band(im, 150, 410, alpha=178, solid_to=800)

    d = ImageDraw.Draw(im)
    d.rounded_rectangle([40, 38, 640, 132], radius=12, fill=(26, 14, 8, 190))
    brand_badge(d, 60, 54, 28, theme, 0.75)
    d.text((128, 48), f"{theme.school}  x  {theme.partner}", font=fb(34), fill=theme.GOLD_L)
    d.text((128, 92), f"{theme.college}{theme.kicker}", font=fr(22), fill=theme.CREAM)
    d.text((60, 168), title, font=fb(104), fill="#FFFFFF")
    rw = tw(d, ribbon, fb(40)) + 90
    rr(d, [60, 318, 60+rw, 396], 8, fill=theme.GOLD)
    d.text((105, 336), ribbon, font=fb(40), fill=theme.INK)

    gy, ch = 440, 300
    for i, (img, cap) in enumerate(cards):
        cx = 60 + i*int((W-120)/3)
        cw = (W-120)/3 - 16
        if img and pathlib.Path(img).exists():
            ci = fit_cover(img, (int(cw), ch))
            im.paste(grade(ci, warm=1.06, sat=1.06), (int(cx), gy))
            d = ImageDraw.Draw(im)
        else:
            rr(d, [cx, gy, cx+cw, gy+ch], 10, fill=rgba(theme.CREAM_D, 200))
        rr(d, [cx, gy+ch-6, cx+cw, gy+ch], 6, fill=theme.GOLD)
        d = ImageDraw.Draw(im)
        block(d, (cx+6, gy+ch+22), cap, fb(26), theme.CREAM, cw-12, lh=36, align="center")

    ny = gy + ch + 84
    three = three or [("理论", "高校师资授课"), ("实操", "校内实训全程动手"),
                      ("交付", "作品集 + 配方包 + 定价表")]
    rr(d, [60, ny, W-60, ny+150], 14, fill=rgba(theme.CREAM_D, 220))
    d = ImageDraw.Draw(im)
    for i, (h, t) in enumerate(three):
        hx = 60 + i*int((W-120)/3)
        d.text((hx+26, ny+24), h, font=fb(34), fill=theme.RED)
        d.text((hx+26, ny+72), t, font=fr(25), fill=theme.INK)
        if i < 2:
            d.line([(hx+int((W-120)/3)-14, ny+26), (hx+int((W-120)/3)-14, ny+124)],
                   fill=(150,120,90,140), width=2)

    if mods:
        ly = ny + 190
        d.text((60, ly), "6 天学什么", font=fb(38), fill=theme.GOLD_L)
        d.rectangle([60, ly+56, 152, ly+62], fill=theme.GOLD)
        my = ly + 86
        colw = (W-120-24)//2
        for i, (n, t, sub) in enumerate(mods):
            mx = 60 + (i % 2)*(colw+24)
            myy = my + (i//2)*104
            d.ellipse([mx, myy, mx+52, myy+52], fill=rgba(theme.GOLD, 235))
            d.text((mx+13, myy+8), n, font=fb(24), fill=theme.INK)
            d.text((mx+70, myy-2), t, font=fb(30), fill=theme.CREAM)
            d.text((mx+70, myy+40), sub, font=fr(23), fill=theme.GOLD_L)

    d.rectangle([0, H-186, W, H], fill=theme.INK)
    d = ImageDraw.Draw(im)
    d.text((60, H-150), footer_main or theme.footer_cn, font=fh(28), fill=theme.CREAM)
    d.text((60, H-100), footer_top or theme.footer_en, font=fr(26), fill=theme.GOLD_L)
    # 底行：与上一行不同，避免同一句英文重复两遍
    footer_line(d, H-54, theme, text=theme.footer_cn)
    return save(im, out_name, folder)
