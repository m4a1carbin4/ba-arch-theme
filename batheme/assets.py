"""Artwork intake: single images, or the official goods ZIPs (only known members are read)."""
import io, os, zipfile
from PIL import Image
from . import config as c

Image.MAX_IMAGE_PIXELS = 60_000_000
MAX_IMAGE = 64 * 1024 * 1024
# How the bundled presets differ from an arbitrary upload
ON_GOODS = {"logo": ("logo_mode", "emblem"), "sprite": ("sprite_cuts", "25,69")}
ON_CUSTOM = {"logo": ("logo_mode", "as-is"), "sprite": ("sprite_cuts", "")}


def store(slot, data, goods=False):
    path = c.slot_path(slot)
    if len(data) > MAX_IMAGE: raise c.ConfigError("이미지는 64MB 이하만 가능합니다")
    try:
        im = Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP", "BMP"])
        im.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise c.ConfigError("이미지 해상도가 너무 큽니다")
    except Exception:
        raise c.ConfigError("PNG, JPEG, WEBP, BMP 이미지만 가능합니다")
    if min(im.size) < 16: raise c.ConfigError("이미지가 너무 작습니다")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    im.convert("RGBA").save(tmp, "PNG", compress_level=1)   # re-encoded: drops metadata
    os.replace(tmp, path)
    rule = (ON_GOODS if goods else ON_CUSTOM).get(slot)
    if rule: c.save(c.merge(c.load(), {"boot": {rule[0]: rule[1]}}))
    return im.size


def import_goods(zip_path):
    """Fill every slot whose preset image is inside this official pack."""
    try: z = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError): raise c.ConfigError("ZIP 파일을 열 수 없습니다")
    done = []
    with z:
        names = set(z.namelist())
        for s in c.SLOTS:
            if s["member"] in names and z.getinfo(s["member"]).file_size <= MAX_IMAGE:
                store(s["id"], z.read(s["member"]), goods=True); done.append(s["id"])
    if not done: raise c.ConfigError("이 ZIP에는 프리셋 이미지가 없습니다 (필요한 팩: Happy 100th Day, 0.5주년, 1주년)")
    return done
