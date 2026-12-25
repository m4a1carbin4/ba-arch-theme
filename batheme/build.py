"""Renders every theme from config.json + uploaded images into build/, plus PIL previews."""
import functools, io, json, os, shutil, subprocess, threading
from datetime import datetime
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from scipy import ndimage
from . import config as c

LOCK = threading.RLock()
CELLS = 24
THEMES = c.ROOT / "themes"
PF2_RANGE = "0x20-0x7e,0xa0-0xff,0x2010-0x2027,0x2190-0x2193,0x2500-0x257f,0x3131-0x318e,0xac00-0xd7a3"


@functools.lru_cache(None)
def font_file(weight):
    out = subprocess.run(["fc-match", "-f", "%{file}\n%{index}\n%{family}", f"Noto Sans CJK KR:style={weight}"],
                         capture_output=True, text=True).stdout.split("\n")
    if len(out) < 3 or "Noto Sans CJK" not in out[2]:
        raise c.ConfigError("Noto Sans CJK 폰트가 필요합니다: sudo pacman -S noto-fonts-cjk")
    return out[0], int(out[1]) & 0xFFFF


@functools.lru_cache(64)
def font(size, weight="Bold"):
    path, index = font_file(weight)
    return ImageFont.truetype(path, max(6, round(size)), index=index)


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


@functools.lru_cache(12)
def _read(path, mtime): return Image.open(path).convert("RGBA")


PLACE = {"sprite": (900, 480), "logo": (480, 110), "avatar": (400, 400)}


def load(slot):
    p = c.slot_path(slot)
    if p.exists(): return _read(str(p), p.stat().st_mtime_ns)
    w, h = PLACE.get(slot, (1920, 1080))           # stand-in shown until the user uploads artwork
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0) if slot in ("sprite", "logo") else (58, 74, 116, 255))
    d = ImageDraw.Draw(im); f = font(h / 14 if h > 200 else 30)
    if slot in ("sprite", "logo"): d.rounded_rectangle((2, 2, w - 3, h - 3), 20, outline=(255, 255, 255, 200), width=4)
    d.text((w / 2, h / 2), c.SLOT[slot]["label"] + " - UPLOAD", font=f, fill=(255, 255, 255, 220), anchor="mm")
    return im


def cover(im, w, h, fx=50, fy=50):
    k = max(w / im.width, h / im.height)
    nw, nh = max(w, round(im.width * k)), max(h, round(im.height * k))
    im = im.resize((nw, nh), Image.LANCZOS) if im.size != (nw, nh) else im.copy()
    x, y = round((nw - w) * fx / 100), round((nh - h) * fy / 100)
    return im.crop((x, y, x + w, y + h))


def fit(im, w, h):
    k = min(1, w / im.width, h / im.height)
    return im if k == 1 else im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def flat(im, color=(255, 255, 255)):
    o = Image.new("RGBA", im.size, color + (255,)); o.alpha_composite(im); return o


# ---------------------------------------------------------------- GRUB
def grub_geometry(g):
    W, H = map(int, g["resolution"].split("x"))
    k = min(W / 1920, H / 1080)
    # The design canvas is 1920x1080, centred on other aspect ratios; keep the panel on it.
    w, h = g["panel_w"], g["panel_h"]
    x, y = min(g["panel_x"], 1920 - w), min(g["panel_y"], 1080 - h)
    ox, oy = (W - 1920 * k) / 2, (H - 1080 * k) / 2
    return W, H, k, round(ox + x * k), round(oy + y * k), round(w * k), round(h * k)


def grub_background(g):
    W, H, k, x, y, w, h = grub_geometry(g); r = round(28 * k); box = (x, y, x + w, y + h)
    p = lambda v: round(v * k)
    bg = flat(cover(load("grub_bg"), W, H, g["focus_x"], g["focus_y"]))
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rounded_rectangle(box, r, fill=255)
    glass = Image.blend(bg.filter(ImageFilter.GaussianBlur(18 * k)), Image.new("RGBA", (W, H), (255,) * 4), g["panel_opacity"] / 100)
    sh = Image.new("L", (W, H), 0); ImageDraw.Draw(sh).rounded_rectangle((x, y + p(10), x + w, y + h + p(10)), r, fill=110)
    bg = Image.composite(Image.new("RGBA", (W, H), (20, 60, 120, 255)), bg, sh.filter(ImageFilter.GaussianBlur(22 * k)).point(lambda v: v * 0.6))
    bg = Image.composite(glass, bg, m); d = ImageDraw.Draw(bg)
    d.rounded_rectangle(box, r, outline=(255, 255, 255), width=max(1, p(3)))
    d.rounded_rectangle((x + p(40), y + p(40), x + p(48), y + p(118)), p(4), fill=rgb(g["accent"]))
    d.text((x + p(70), y + p(32)), g["title"], font=font(40 * k, "Black"), fill=rgb(g["title_color"]))
    d.text((x + p(70), y + p(86)), g["subtitle"], font=font(24 * k, "Medium"), fill=rgb(g["text_color"]))
    d.line((x + p(40), y + p(146), x + w - p(40), y + p(146)), fill=(150, 200, 235), width=max(1, p(2)))
    d.text((x + p(40), y + h - p(48)), g["hint"], font=font(18 * k, "Medium"), fill=rgb(g["text_color"]))
    return bg.convert("RGB")


def grub_menu_box(g):
    """(menu x, y, w, h, bar x, y, w) in pixels of the target resolution."""
    W, H, k, x, y, w, h = grub_geometry(g); p = lambda v: round(v * k)
    return x + p(27), y + p(174), w - p(54), h - p(174) - p(141), x + p(40), y + h - p(126), w - p(80)


def spec(px, total):
    """GRUB only understands whole percentages, so express pixels as N%+offset."""
    pct = int(px * 100 // total); off = round(px - total * pct / 100)
    return f"{pct}%+{off}" if off else f"{pct}%"


def nine_slice(folder, name, size, cut, radius, color):
    im = Image.new("RGBA", (size * 4,) * 2, (0,) * 4)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), radius * 4, fill=rgb(color) + (255,))
    im = im.resize((size, size), Image.LANCZOS); e = [0, cut, size - cut, size]
    for y, row in enumerate((("nw", "n", "ne"), ("w", "c", "e"), ("sw", "s", "se"))):
        for x, k in enumerate(row): im.crop((e[x], e[y], e[x + 1], e[y + 1])).save(folder / f"{name}_{k}.png")


def build_grub(cfg, out):
    g = cfg["grub"]; d = out / "grub/ba-arona"; d.mkdir(parents=True)
    grub_background(g).save(d / "background.png")
    nine_slice(d, "select", 48, 16, 14, g["accent"])
    nine_slice(d, "bar", 18, 6, 6, "#c8e1f2"); nine_slice(d, "barhl", 18, 6, 6, g["timeout_color"])
    W, H, k, *_ = grub_geometry(g); mx, my, mw, mh, bx, by, bw = grub_menu_box(g)
    f24, f18 = max(12, round(24 * k)), max(10, round(18 * k))
    jobs = []
    for weight, size in (("Medium", f24), ("Bold", f24), ("Medium", f18)):
        path, index = font_file(weight)
        jobs.append(subprocess.Popen(["grub-mkfont", "-i", str(index), "-n", f"BA {weight}", "-s", str(size), "-r", PF2_RANGE,
                                      "-o", str(d / f"ba_{weight}_{size}.pf2"), path], stderr=subprocess.PIPE, text=True))
    for j in jobs:
        err = j.communicate()[1]
        if j.returncode: raise RuntimeError("grub-mkfont: " + err)
    t = (THEMES / "grub/theme.txt.in").read_text()
    for key, v in {"F24": f24, "F18": f18, "TEXT": g["text_color"], "MENU_X": spec(mx, W), "MENU_Y": spec(my, H), "MENU_W": spec(mw, W), "MENU_H": spec(mh, H),
                   "ITEM_H": round(30 * k), "ITEM_PAD": round(18 * k), "ITEM_GAP": max(34, round(36 * k)), "BAR_X": spec(bx, W), "BAR_Y": spec(by, H), "BAR_W": spec(bw, W)}.items():
        t = t.replace(f"@{key}@", str(v))
    (d / "theme.txt").write_text(t)


def preview_grub(cfg):
    g = cfg["grub"]; im = grub_background(g); d = ImageDraw.Draw(im); k = grub_geometry(g)[2]; p = lambda v: round(v * k)
    mx, my, mw, mh, bx, by, bw = grub_menu_box(g)
    for i, s in enumerate(("Arch Linux", "UEFI Firmware Settings", "Arch Linux (Backup: before theme)")):
        y = my + i * p(66)
        if y + p(62) > my + mh + p(20): break
        if i == 0: d.rounded_rectangle((mx + p(12), y, mx + mw - p(12), y + p(62)), p(14), fill=rgb(g["accent"]))
        d.text((mx + p(34), y + p(31)), s, font=font(24 * k, "Medium" if i else "Bold"), fill=rgb(g["text_color"]) if i else (255, 255, 255), anchor="lm")
    d.rounded_rectangle((bx, by, bx + bw, by + p(46)), p(6), fill=(200, 225, 242)); d.rounded_rectangle((bx, by, bx + bw // 4, by + p(46)), p(6), fill=rgb(g["timeout_color"]))
    d.text((bx + bw / 2, by + p(23)), f"{g['timeout']}s", font=font(18 * k, "Medium"), fill=rgb(g["text_color"]), anchor="mm")
    return im


# ---------------------------------------------------------------- boot splash
def boot_background(b):
    im = flat(cover(load("boot_bg"), 1920, 1080, b["focus_x"], b["focus_y"])).convert("RGB")
    a = np.asarray(ImageEnhance.Brightness(im).enhance(b["brightness"] / 100)).astype(float)
    y = np.linspace(0, 1, 1080)[:, None, None]
    return Image.fromarray((a * (1 - b["shade"] / 100 * np.clip((y - .45) / .55, 0, 1))).astype("uint8"))


def logo(b):
    im = load("logo")
    if b["logo_mode"] == "emblem" and c.slot_path("logo").exists():
        # The official club emblem sits on a black box: drop the box, keep the cat's own black features.
        a = np.array(im); ys, xs = np.where(a[..., 3] > 0)
        if len(ys):
            a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(float)
            al = a[..., :3].max(2); al[a[..., 3] < 250] = 0; w = al.shape[1]
            face = np.zeros(al.shape, bool); face[:, :int(w * .3)] = ndimage.binary_fill_holes(al[:, :int(w * .3)] > 100)
            al2 = np.where(face, 255, al)
            col = np.where(((al2 > 0) & ~face)[..., None], np.clip(a[..., :3] * 255 / np.maximum(al2, 1)[..., None], 0, 255), a[..., :3])
            im = Image.fromarray(np.dstack([col, al2]).astype("uint8"), "RGBA")
    return fit(im.crop(im.getbbox() or (0, 0, im.width, im.height)), 600, 240)


def sprites(b):
    im = fit(load("sprite"), 1100, 620)
    if not b["sprite_cuts"]: return [im]
    cuts = [int(x) / 100 * im.width for x in b["sprite_cuts"].split(",")]
    a = np.array(im); lab, n = ndimage.label(a[..., 3] > 40)
    if not n: return [im]
    # whole connected shapes move together; specks follow the nearest shape
    band = np.zeros(n + 1, int)
    for i, s in enumerate(ndimage.find_objects(lab), 1): band[i] = sum((s[1].start + s[1].stop) / 2 > x for x in cuts)
    idx = ndimage.distance_transform_edt(lab == 0, return_distances=False, return_indices=True)
    part = band[lab[idx[0], idx[1]]]; out = []
    for v in np.unique(band[1:]):
        o = a.copy(); o[..., 3] = np.where(part == v, o[..., 3], 0); out.append(Image.fromarray(o))
    return out


def cell_colors(b):
    A, B = rgb(b["bar_from"]), rgb(b["bar_to"])
    return [tuple(int(A[j] * (1 - i / (CELLS - 1)) + B[j] * i / (CELLS - 1)) for j in range(3)) for i in range(CELLS)]


def cell(col):
    im = Image.new("RGBA", (22, 22), col + (255,)); ImageDraw.Draw(im).rectangle((3, 3, 18, 6), fill=tuple(min(255, v + 70) for v in col)); return im


def label(s, f):
    b = f.getbbox(s or " "); im = Image.new("RGBA", (int(b[2]) + 8, int(b[3]) + 8), (0,) * 4); d = ImageDraw.Draw(im)
    d.text((6, 6), s, font=f, fill=(0, 0, 0, 170)); d.text((4, 4), s, font=f, fill="white"); return im


def build_boot(cfg, out):
    b = cfg["boot"]; d = out / "plymouth/ba-gamedev"; d.mkdir(parents=True)
    boot_background(b).save(d / "bg.png"); lg = logo(b); lg.save(d / "logo.png"); parts = sprites(b)
    for i, im in enumerate(parts): im.save(d / f"chibi{i}.png")
    cell((38, 48, 78)).save(d / "cell_off.png")
    for i, col in enumerate(cell_colors(b)): cell(col).save(d / f"cell{i}.png")
    for i in range(4): label(b["loading"] + "." * i, font(26, "Black")).save(d / f"load{i}.png")
    label(b["bye"], font(30)).save(d / "bye.png")
    head = "".join(f"{k} = {v};\n" for k, v in dict(PARTS=len(parts), LOGO_SCALE=b["logo_scale"] / 100, LOGO_Y=b["logo_y"], SPRITE_SCALE=b["sprite_scale"] / 100, SPRITE_Y=b["sprite_y"], HOP=b["hop"]).items())
    (d / "ba-gamedev.script").write_text(head + (THEMES / "plymouth/ba-gamedev.script").read_text())
    shutil.copy(THEMES / "plymouth/ba-gamedev.plymouth", d)
    s = Image.new("RGB", (lg.width + 40, lg.height + 40)); s.paste(lg, (20, 20), lg); s.save(out / "splash-gamedev.bmp")


def preview_boot(cfg, bye=False, frames=14, size=(960, 540)):
    b = cfg["boot"]; k = size[0] / 1920; base = boot_background(b).resize(size, Image.LANCZOS).convert("RGBA"); sc = lambda im, f: im.resize((max(1, int(im.width * f * k)), max(1, int(im.height * f * k))), Image.LANCZOS)
    def put(dst, im, x, y): dst.paste(im, (round(x), round(y)), im)
    lg = sc(logo(b), b["logo_scale"] / 100); put(base, lg, (size[0] - lg.width) / 2, b["logo_y"] * k)
    parts = [sc(p, b["sprite_scale"] / 100) for p in sprites(b)]; cols = cell_colors(b); bx = (1920 - 28 * CELLS) / 2; out = []
    for n in range(frames):
        im = base.copy()
        for i, p in enumerate(parts):
            h = max(0, np.sin(2 * np.pi * n / frames - i * .9)); put(im, p, (size[0] - p.width) / 2, (b["sprite_y"] - h * b["hop"]) * k)
        if bye: t = sc(label(b["bye"], font(30)), 1); put(im, t, (size[0] - t.width) / 2, 934 * k)
        else:
            for i in range(CELLS): put(im, sc(cell(cols[i] if i < CELLS * (n + 1) / frames else (38, 48, 78)), 1), (bx + 28 * i) * k, 900 * k)
            put(im, sc(label(b["loading"] + "." * (n * 4 // frames), font(26, "Black")), 1), bx * k, 934 * k)
        out.append(im.convert("RGB"))
    return out


# ---------------------------------------------------------------- SDDM
def avatar(cfg):
    a, z = (np.array(rgb(cfg["desktop"][x])) for x in ("avatar_top", "avatar_bottom")); t = np.linspace(0, 1, 400)[:, None, None]
    bg = Image.fromarray(((1 - t) * a + t * z).repeat(400, 1).astype("uint8")).convert("RGBA"); bg.alpha_composite(cover(load("avatar"), 400, 400))
    return bg.convert("RGB").resize((256, 256), Image.LANCZOS)


def settings_js(data):  # JSON with \\u escapes is always a valid, injection-free JS literal
    return ".pragma library\nvar cfg = " + json.dumps(data, indent=2) + ";\n"


def build_sddm(cfg, out):
    s = cfg["sddm"]; d = out / "sddm/ba-gamedev"; shutil.copytree(THEMES / "sddm", d)
    flat(cover(load("sddm_bg"), 1920, 1080, s["focus_x"], s["focus_y"])).convert("RGB").save(d / "background.jpg", quality=93, subsampling=0)
    logo(cfg["boot"]).save(d / "logo.png"); avatar(cfg).save(d / "avatar.png"); avatar(cfg).save(out / "avatar.png")
    (d / "settings.js").write_text(settings_js(s))


def preview_sddm(cfg, login=False):
    s = cfg["sddm"]; im = flat(cover(load("sddm_bg"), 1920, 1080, s["focus_x"], s["focus_y"])); A, B = rgb(s["accent"]), rgb(s["accent2"])
    if not login:
        d = ImageDraw.Draw(im); now = datetime.now()
        d.text((960, s["clock_y"] + 88), now.strftime("%H:%M"), font=font(120, "Black"), fill="white", anchor="mm")
        date = {"en_US": f"{now:%A}, {now:%B} {now.day}", "ko_KR": f"{now.month}월 {now.day}일 {'월화수목금토일'[now.weekday()]}요일", "ja_JP": f"{now.month}月{now.day}日 {'月火水木金土日'[now.weekday()]}曜日"}[s["date_locale"]]
        d.text((960, s["clock_y"] + 198), date, font=font(30), fill="white", anchor="mm")
        w = d.textlength(s["start_text"], font=font(27, "Black")) / 2 + 40
        d.rounded_rectangle((960 - w, 919, 960 + w, 985), 8, fill=(20, 26, 56), outline=B, width=3); d.text((960, 952), s["start_text"], font=font(26, "Black"), fill="white", anchor="mm")
    else:
        im = im.filter(ImageFilter.GaussianBlur(s["blur"] / 100 * 12)); im = Image.blend(im, Image.new("RGBA", im.size, (20, 26, 56, 255)), .35); d = ImageDraw.Draw(im)
        d.rounded_rectangle((680, 220, 1240, 860), 26, fill=(248, 249, 252)); d.rounded_rectangle((680, 220, 1240, 312), 26, fill=rgb(s["header"])); d.rectangle((680, 286, 1240, 307), fill=rgb(s["header"]))
        d.rectangle((680, 307, 960, 312), fill=A); d.rectangle((960, 307, 1240, 312), fill=B)
        lg = logo(cfg["boot"]); lg = lg.resize((max(1, round(lg.width * 56 / lg.height)), 56), Image.LANCZOS); im.paste(lg, (960 - lg.width // 2, 238), lg)
        av = avatar(cfg).resize((148, 148), Image.LANCZOS); m = Image.new("L", (592, 592)); ImageDraw.Draw(m).ellipse((0, 0, 591, 591), fill=255); im.paste(av, (886, 346), m.resize((148, 148), Image.LANCZOS))
        d.ellipse((880, 340, 1040, 500), outline=B, width=5); ink = (43, 58, 92); d.text((960, 536), os.environ.get("USER", "user"), font=font(30), fill=ink, anchor="mm")
        d.rounded_rectangle((740, 572, 1180, 634), 12, fill=(234, 241, 251), outline=B, width=3); d.text((762, 603), s["password"], font=font(21, "Regular"), fill=(143, 163, 196), anchor="lm")
        d.rounded_rectangle((740, 648, 1180, 710), 12, fill=A); d.text((960, 679), s["button"], font=font(24, "Black"), fill="white", anchor="mm")
        d.text((960, 740), s["wrong"], font=font(19), fill=(224, 56, 111), anchor="mm"); d.text((960, 822), s["session"] + ": Plasma (Wayland)", font=font(18, "Medium"), fill=(108, 127, 163), anchor="mm")
    for i, t in enumerate((s["sleep"], s["restart"], s["shutdown"])):
        x = 1484 + i * 138; d.rounded_rectangle((x, 998, x + 124, 1046), 10, fill=(38, 46, 82)); d.text((x + 62, 1022), t, font=font(18), fill="white", anchor="mm")
    return im.convert("RGB")


# ---------------------------------------------------------------- desktop
def build_desktop(cfg, out):
    d = out / "desktop"; d.mkdir(); b = cfg["boot"]
    for slot in ("wallpaper", "lock"): flat(load(slot)).convert("RGB").save(d / f"{slot}.png", compress_level=3)
    avatar(cfg).save(d / "avatar.png")
    sp = d / "ksplash/contents/splash"; (sp / "images").mkdir(parents=True); shutil.copy(THEMES / "ksplash/metadata.json", d / "ksplash"); shutil.copy(THEMES / "ksplash/Splash.qml", sp)
    boot_background(b).save(sp / "images/bg.png"); lg = logo(b); lg.save(sp / "images/logo.png"); parts = sprites(b)
    for i, p in enumerate(parts): p.save(sp / f"images/chibi{i}.png")
    (sp / "settings.js").write_text(settings_js(dict(parts=len(parts), logo_w=int(lg.width * b["logo_scale"] / 100), logo_y=b["logo_y"], sprite_w=int(parts[0].width * b["sprite_scale"] / 100),
        sprite_y=b["sprite_y"], hop=b["hop"], loading=b["loading"], bar=["#%02x%02x%02x" % x for x in cell_colors(b)])))


def build(cfg=None, components=c.COMPONENTS, allow_missing=False):
    cfg = cfg or c.load(); need = c.missing(components)
    if need and not allow_missing:
        raise c.ConfigError("이미지를 먼저 업로드해 주세요: " + ", ".join(s["label"] for s in need))
    tmp = c.BUILD.with_name("build.tmp")
    with LOCK:
        shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(mode=0o755)
        for name in components: globals()["build_" + name](cfg, tmp)
        (tmp / "options.json").write_text(json.dumps(dict(resolution=cfg["grub"]["resolution"], timeout=cfg["grub"]["timeout"], hide_bootnext=cfg["grub"]["hide_bootnext"])))
        shutil.rmtree(c.BUILD, ignore_errors=True); tmp.rename(c.BUILD)
    return c.BUILD


def preview(name, cfg=None):
    """Returns (bytes, mime)."""
    cfg = cfg or c.load(); buf = io.BytesIO()
    with LOCK:
        if name in ("boot", "shutdown"):
            fr = preview_boot(cfg, bye=name == "shutdown"); fr[0].save(buf, "WEBP", save_all=True, append_images=fr[1:], duration=70, loop=0, quality=80, method=0)
            return buf.getvalue(), "image/webp"
        if name == "grub": im = preview_grub(cfg)
        elif name in ("sddm", "login"): im = preview_sddm(cfg, name == "login")
        elif name in ("wallpaper", "lock"): im = flat(cover(load(name), 1920, 1080)).convert("RGB")
        else: raise c.ConfigError("알 수 없는 미리보기")
    im.thumbnail((1280, 1280)); im.save(buf, "JPEG", quality=88); return buf.getvalue(), "image/jpeg"
