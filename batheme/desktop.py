"""User-level half: wallpaper, lock screen, avatar, login splash (KDE Plasma). No root needed."""
import shutil, subprocess
from pathlib import Path
from . import config as c

HOME = Path.home()
WALL, LNF = HOME / ".local/share/wallpapers/BlueArchive", HOME / ".local/share/plasma/look-and-feel/ba-gamedev"


def run(*a):
    p = subprocess.run(list(map(str, a)), capture_output=True, text=True); print("::", " ".join(map(str, a)), flush=True)
    if p.returncode: raise RuntimeError(f"{a[0]}: {(p.stderr or p.stdout).strip()}")


def apply(cfg=None):
    d, o = c.BUILD / "desktop", (cfg or c.load())["desktop"]
    if not d.is_dir(): raise c.ConfigError("desktop 빌드가 없습니다")
    if (o["wallpaper"] or o["lock"] or o["ksplash"]) and not shutil.which("plasma-apply-wallpaperimage"): raise c.ConfigError("KDE Plasma 에서만 지원합니다")
    WALL.mkdir(parents=True, exist_ok=True)
    def place(slot):  # content-addressed name, so Plasma notices a changed picture
        import hashlib
        src = d / f"{slot}.png"; dst = WALL / f"{slot}-{hashlib.sha256(src.read_bytes()).hexdigest()[:10]}.png"
        shutil.copyfile(src, dst); return dst
    if o["wallpaper"]: run("plasma-apply-wallpaperimage", place("wallpaper"))
    if o["lock"]:
        k = ("kwriteconfig6", "--file", "kscreenlockerrc", "--group", "Greeter")
        run(*k, "--key", "WallpaperPlugin", "org.kde.image")
        run(*k, "--group", "Wallpaper", "--group", "org.kde.image", "--group", "General", "--key", "Image", f"file://{place('lock')}")
    if o["avatar"]:
        face = HOME / ".face"; shutil.copyfile(d / "avatar.png", face)
        if not (HOME / ".face.icon").exists(): (HOME / ".face.icon").symlink_to(".face")
        import os
        run("busctl", "call", "org.freedesktop.Accounts", f"/org/freedesktop/Accounts/User{os.getuid()}", "org.freedesktop.Accounts.User", "SetIconFile", "s", face)
    if o["ksplash"]:
        shutil.rmtree(LNF, ignore_errors=True); shutil.copytree(d / "ksplash", LNF)
        run("kwriteconfig6", "--file", "ksplashrc", "--group", "KSplash", "--key", "Theme", "ba-gamedev")
    print(":: 데스크톱 적용 완료", flush=True)


def reset():
    """Back to Plasma defaults for the settings this tool owns."""
    run("kwriteconfig6", "--file", "ksplashrc", "--group", "KSplash", "--key", "Theme", "--delete")
    run("kwriteconfig6", "--file", "kscreenlockerrc", "--group", "Greeter", "--group", "Wallpaper", "--group", "org.kde.image", "--group", "General", "--key", "Image", "--delete")
    shutil.rmtree(LNF, ignore_errors=True)
