"""Settings schema, validation and storage. The web UI is generated from SCHEMA."""
import json, os, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER_ASSETS = ROOT / "assets/user"
CONFIG = ROOT / "config.json"
BUILD = ROOT / "build"
GOODS_URL = "https://forum.nexon.com/bluearchive/board_view?board=1044&thread=1881343"

T = lambda key, default, label, n=60: dict(key=key, type="text", default=default, label=label, max=n)
C = lambda key, default, label: dict(key=key, type="color", default=default, label=label)
N = lambda key, default, label, lo, hi, step=1: dict(key=key, type="number", default=default, label=label, min=lo, max=hi, step=step)
B = lambda key, default, label: dict(key=key, type="bool", default=default, label=label)
S = lambda key, default, label, options: dict(key=key, type="choice", default=default, label=label, options=options)
F = lambda prefix="": [N(prefix + "focus_x", 50, "이미지 초점 X (%)", 0, 100), N(prefix + "focus_y", 50, "이미지 초점 Y (%)", 0, 100)]

SCHEMA = [
    dict(id="grub", title="GRUB", preview=["grub"], fields=[
        S("resolution", "1920x1080", "화면 해상도", ["1366x768", "1600x900", "1920x1080", "1920x1200", "2560x1440", "2560x1600", "3840x2160"]),
        T("title", "S.C.H.A.L.E", "제목", 28),
        T("subtitle", "Zzz... Sensei... please choose a system to boot...", "부제", 64),
        T("hint", "↑↓ Select     Enter Boot     E Edit     C Console", "하단 안내", 80),
        N("panel_x", 1010, "패널 X", 0, 1300), N("panel_y", 150, "패널 Y", 0, 500),
        N("panel_w", 840, "패널 너비", 560, 1800), N("panel_h", 650, "패널 높이", 460, 1000),
        N("panel_opacity", 62, "패널 불투명도 (%)", 0, 100),
        C("accent", "#12a5f0", "강조색 (선택 항목)"), C("timeout_color", "#ff8cb4", "카운트다운 색"),
        C("title_color", "#22426e", "제목 색"), C("text_color", "#2f4f7a", "메뉴 글자색"),
        N("timeout", 5, "자동 부팅 대기 (초)", 1, 60),
        B("hide_bootnext", True, "USB/PXE/DVD BootNext 항목 숨기기"), *F()]),
    dict(id="boot", title="부팅 / 종료", preview=["boot", "shutdown"], fields=[
        N("brightness", 90, "배경 밝기 (%)", 10, 130), N("shade", 55, "아래쪽 어둡게 (%)", 0, 100),
        N("logo_scale", 80, "로고 크기 (%)", 10, 200), N("logo_y", 110, "로고 Y", 0, 900),
        S("logo_mode", "emblem", "로고 배경 처리", ["emblem", "as-is"]),
        N("sprite_scale", 85, "캐릭터 크기 (%)", 10, 200), N("sprite_y", 415, "캐릭터 Y", 0, 900),
        dict(key="sprite_cuts", type="cuts", default="25,69", label="캐릭터 분할 위치 (%, 쉼표 구분, 비우면 통째로)"),
        N("hop", 26, "점프 높이", 0, 120),
        T("loading", "NOW LOADING", "로딩 문구", 40), T("bye", "Good work today, Sensei!", "종료 문구", 48),
        C("bar_from", "#ff5c96", "로딩바 시작색"), C("bar_to", "#46e1c8", "로딩바 끝색"), *F()]),
    dict(id="sddm", title="로그인 (SDDM)", preview=["sddm", "login"], fields=[
        T("start_text", "PRESS ANY KEY TO START", "시작 문구", 40), T("button", "GAME START", "로그인 버튼", 24),
        T("busy", "LOADING...", "로그인 중 문구", 24), T("password", "Password", "비밀번호 안내", 30),
        T("wrong", "Wrong password. CONTINUE?", "실패 문구", 40), T("ok", "Login successful!", "성공 문구", 40),
        T("caps", "Caps Lock is on", "Caps Lock 알림", 40), T("session", "Session", "세션 라벨", 20),
        T("sleep", "Sleep", "절전 버튼", 12), T("restart", "Restart", "재시작 버튼", 12), T("shutdown", "Shut Down", "종료 버튼", 12),
        S("date_locale", "en_US", "날짜 언어", ["en_US", "ko_KR", "ja_JP"]),
        C("accent", "#ff5c96", "강조색 1"), C("accent2", "#2fd3bd", "강조색 2"), C("header", "#1d2547", "카드 머리 색"),
        N("clock_y", 45, "시계 Y", 0, 800), N("blur", 55, "로그인 시 흐림 (%)", 0, 100), *F()]),
    dict(id="desktop", title="데스크톱", preview=["wallpaper", "lock"], fields=[
        B("wallpaper", True, "바탕화면 적용"), B("lock", True, "잠금화면 적용"),
        B("avatar", True, "유저 아이콘 적용"), B("ksplash", True, "로그인 직후 스플래시 적용"),
        C("avatar_top", "#78cdff", "아이콘 배경 위"), C("avatar_bottom", "#d7f0ff", "아이콘 배경 아래")]),
]

P2 = "03.PC&Tablet&Mobile&Smart Watch/02.PC&Tablet/PC_2560x1440/PC_2560x1440_%s.jpg"
SLOTS = [
    dict(id="grub_bg", label="GRUB 배경", use=["grub"], hint="아로나 솔로 컷, 16:9 권장", pack="0.5주년", member=P2 % "18"),
    dict(id="boot_bg", label="부팅 배경", use=["boot"], hint="게임개발부 부실, 16:9 권장", pack="0.5주년", member=P2 % "03"),
    dict(id="sprite", label="부팅 캐릭터", use=["boot"], hint="투명 PNG 권장", pack="1주년", member="3.Loading Stickers/Loading_2-3.png"),
    dict(id="logo", label="로고", use=["boot", "sddm"], hint="부팅 화면과 로그인 카드에 사용", pack="Happy 100th Day",
         member="01.Digital Notes & Stickers/Stickers/02_CLUB EMBLEM/02_CLUB EMBLEM_STICKERS_PNG/08.png"),
    dict(id="sddm_bg", label="로그인 배경", use=["sddm"], hint="16:9 권장", pack="0.5주년", member=P2 % "19"),
    dict(id="avatar", label="유저 아이콘", use=["sddm", "desktop"], hint="정사각형 권장", pack="0.5주년", member="02.Stickers/PROFILE/13.png"),
    dict(id="wallpaper", label="바탕화면", use=["desktop"], hint="16:9 권장", pack="Happy 100th Day", member="03.PC&Tablet Wallpapers/PC/13.jpg"),
    dict(id="lock", label="잠금화면", use=["desktop"], hint="16:9 권장", pack="1주년", member="11.PC/13.png"),
]
SLOT = {s["id"]: s for s in SLOTS}
COMPONENTS = ["grub", "boot", "sddm", "desktop"]


class ConfigError(ValueError):
    pass


def check(f, v):
    k, t = f["key"], f["type"]
    if t == "bool":
        if not isinstance(v, bool): raise ConfigError(f"{k}: true/false 값이어야 합니다")
        return v
    if t == "number":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not f["min"] <= v <= f["max"]:
            raise ConfigError(f"{k}: {f['min']}~{f['max']} 사이 숫자여야 합니다")
        return int(round(v))
    if not isinstance(v, str): raise ConfigError(f"{k}: 문자열이어야 합니다")
    if t == "color":
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", v): raise ConfigError(f"{k}: #rrggbb 형식이어야 합니다")
        return v.lower()
    if t == "choice":
        if v not in f["options"]: raise ConfigError(f"{k}: 선택할 수 없는 값입니다")
        return v
    if t == "cuts":
        if not v.strip(): return ""
        try: xs = sorted({int(x) for x in v.split(",")})
        except ValueError: raise ConfigError(f"{k}: 예) 25,69")
        if len(xs) > 7 or xs[0] < 1 or xs[-1] > 99: raise ConfigError(f"{k}: 1~99 사이 값 최대 7개")
        return ",".join(map(str, xs))
    if len(v) > f["max"] or any(unicodedata.category(c)[0] == "C" for c in v):
        raise ConfigError(f"{k}: 최대 {f['max']}자, 제어 문자는 쓸 수 없습니다")
    return v


def defaults():
    return {s["id"]: {f["key"]: f["default"] for f in s["fields"]} for s in SCHEMA}


def merge(base, patch):
    """Validated copy of base with patch applied; unknown keys are errors."""
    if not isinstance(patch, dict): raise ConfigError("설정 형식이 잘못되었습니다")
    out = {k: dict(v) for k, v in base.items()}
    spec = {s["id"]: {f["key"]: f for f in s["fields"]} for s in SCHEMA}
    for sec, vals in patch.items():
        if sec not in spec or not isinstance(vals, dict): raise ConfigError(f"알 수 없는 항목: {sec}")
        for k, v in vals.items():
            if k not in spec[sec]: raise ConfigError(f"알 수 없는 항목: {sec}.{k}")
            out[sec][k] = check(spec[sec][k], v)
    return out


def load():
    return merge(defaults(), json.loads(CONFIG.read_text())) if CONFIG.exists() else defaults()


def save(cfg):
    cfg = merge(defaults(), cfg)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, CONFIG)
    return cfg


def slot_path(slot):
    if slot not in SLOT: raise ConfigError("알 수 없는 이미지 슬롯")
    return USER_ASSETS / f"{slot}.png"


def missing(components):
    return [s for s in SLOTS if set(s["use"]) & set(components) and not slot_path(s["id"]).exists()]


def assign(cfg, pairs):
    """Apply "section.key=value" strings, converting each value to the field's type."""
    spec = {f"{s['id']}.{f['key']}": f for s in SCHEMA for f in s["fields"]}
    patch = {}
    for p in pairs:
        name, eq, v = p.partition("=")
        if not eq or name not in spec: raise ConfigError(f"알 수 없는 항목: {name} (목록: ./ba-theme fields)")
        t = spec[name]["type"]
        if t == "number":
            try: v = float(v)
            except ValueError: raise ConfigError(f"{name}: 숫자여야 합니다")
        elif t == "bool":
            if v not in ("true", "false"): raise ConfigError(f"{name}: true 또는 false")
            v = v == "true"
        sec, key = name.split("."); patch.setdefault(sec, {})[key] = v
    return merge(cfg, patch)
