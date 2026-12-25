#!/usr/bin/python3 -I
"""Root half of ba-arch-theme. Standard library only; run through pkexec/sudo.

  apply.py apply --build DIR --components grub,boot,sddm [--dry-run]
  apply.py uninstall
Every touched file is snapshotted first and put back if any step fails.
"""
import argparse, difflib, filecmp, json, os, pwd, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

BACKUP = Path("/var/backups/ba-theme")            # state from before the very first install
GRUB_DEF, CMDLINE, MKCONF = Path("/etc/default/grub"), Path("/etc/kernel/cmdline"), Path("/etc/mkinitcpio.conf")
PRESETS, PLYCONF = Path("/etc/mkinitcpio.d"), Path("/etc/plymouth/plymouthd.conf")
GRUB_DIR, GRUB_CFG, CUSTOM = Path("/boot/grub/themes/ba-arona"), Path("/boot/grub/grub.cfg"), Path("/boot/grub/custom.cfg")
PLY_DIR, SDDM_DIR = Path("/usr/share/plymouth/themes/ba-gamedev"), Path("/usr/share/sddm/themes/ba-gamedev")
SPLASH, SDDM_CONF, FACES = Path("/usr/share/ba-theme/splash-gamedev.bmp"), Path("/etc/sddm.conf.d/10-ba-gamedev.conf"), Path("/usr/share/sddm/faces")
QUIET = "quiet splash loglevel=3 rd.udev.log_level=3 vt.global_cursor_default=0".split()
MARK = ("# >>> ba-arch-theme", "# <<< ba-arch-theme")


class Fail(Exception): pass


# ---- pure text edits (unit tested) -------------------------------------
def set_key(text, key, value):
    line = f"{key}={value}"; pat = re.compile(rf"^{key}=.*$", re.M)
    if pat.search(text): return pat.sub(lambda m: line, text)
    com = re.compile(rf"^#\s*{key}=.*$", re.M)
    return com.sub(lambda m: line, text, count=1) if com.search(text) else text.rstrip("\n") + f"\n{line}\n"

def del_key(text, key): return re.sub(rf"^{key}=.*\n?", "", text, flags=re.M)

def add_hook(text):
    m = re.search(r"^HOOKS=\(([^)]*)\)", text, re.M)
    if not m: raise Fail("mkinitcpio.conf 에서 HOOKS=(...) 를 찾지 못했습니다")
    h = m[1].split()
    if "plymouth" in h: return text
    base = next((x for x in ("systemd", "udev") if x in h), None)
    if not base: raise Fail("HOOKS 에 udev 또는 systemd 가 없습니다")
    h.insert(h.index(base) + 1, "plymouth"); return text[:m.start()] + f"HOOKS=({' '.join(h)})" + text[m.end():]

def add_cmdline(text):
    lines = text.rstrip("\n").split("\n"); words = " ".join(l for l in lines if not l.lstrip().startswith("#")).split(); add = []
    for q in QUIET:
        k = q.split("=")[0]
        if q not in words and not ("=" in q and any(w.startswith(k + "=") for w in words)): add.append(q)
    if add: lines[-1] = (lines[-1].rstrip() + " " + " ".join(add)).strip()
    return "\n".join(lines) + "\n"

def active_ukis(text):
    m = re.search(r"^PRESETS=\(([^)]*)\)", text, re.M); names = re.findall(r"[\w-]+", m[1]) if m else []
    out = {}
    for n in names:
        u = re.search(rf"^{n}_uki=[\"']?([^\"'\n]+)", text, re.M)
        if u: out[n] = u[1]
    return out

def set_splash(text, name, path):
    m = re.search(rf"^{name}_options=([\"'])(.*)\1", text, re.M)
    if not m: return text.rstrip("\n") + f'\n{name}_options="--splash {path}"\n'
    opt = re.sub(r"--splash[ =]\S+", f"--splash {path}", m[2]) if "--splash" in m[2] else f"{m[2]} --splash {path}".strip()
    return text[:m.start()] + f'{name}_options="{opt}"' + text[m.end():]

def strip_block(text):
    text = re.sub(rf"{re.escape(MARK[0])}.*?{re.escape(MARK[1])}\n?", "", text, flags=re.S)
    # entry written before this tool used markers
    return re.sub(r"menuentry '[^'\n]*'[^{\n]*\{\n(?:(?!\}).*\n)*?[^\n]*arch-linux-pretheme\.efi\n\}\n?", "", text)


# ---- helpers -----------------------------------------------------------
def say(*a): print("::", *a, flush=True)

def run(*cmd, quiet=False):
    p = subprocess.run(list(map(str, cmd)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if not quiet or p.returncode: print(p.stdout, end="", flush=True)
    if p.returncode: raise Fail(f"{cmd[0]} 실패 (exit {p.returncode})")
    return p.stdout

class Txn:
    """Remembers originals; rollback() restores them byte for byte."""
    def __init__(self, tmp): self.tmp, self.saved = Path(tmp), []
    def keep(self, p):
        p = Path(p)
        if any(s[0] == p for s in self.saved): return
        dst = None
        if p.exists():
            dst = self.tmp / f"keep{len(self.saved)}"
            shutil.copytree(p, dst) if p.is_dir() else shutil.copy2(p, dst)
        self.saved.append((p, dst))
    def write(self, p, data):
        self.keep(p); p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_name(p.name + ".ba-new")
        t.write_bytes(data if isinstance(data, bytes) else data.encode())
        if p.exists(): shutil.copymode(p, t)
        else: os.chmod(t, 0o644)
        os.replace(t, p)
    def tree(self, src, dst):
        self.keep(dst); shutil.rmtree(dst, ignore_errors=True); dst.mkdir(parents=True)
        for f in sorted(Path(src).rglob("*")):
            t = dst / f.relative_to(src)
            if f.is_dir(): t.mkdir(exist_ok=True)
            else: shutil.copyfile(f, t); os.chmod(t, 0o644)
        for d in [dst, *[x for x in dst.rglob("*") if x.is_dir()]]: os.chmod(d, 0o755)
    def remove(self, p):
        self.keep(p); shutil.rmtree(p) if Path(p).is_dir() else Path(p).unlink(missing_ok=True)
    def rollback(self):
        for p, old in reversed(self.saved):
            if p.is_dir(): shutil.rmtree(p)
            elif old is None: p.unlink(missing_ok=True)
            if old is not None: shutil.copytree(old, p) if old.is_dir() else shutil.copy2(old, p)
        os.sync()

def presets(): return sorted(PRESETS.glob("*.preset"))

def check_build(b):
    for f in b.rglob("*"):
        if f.is_symlink() or not (f.is_dir() or f.is_file()): raise Fail(f"빌드 폴더에 허용되지 않는 파일: {f}")

def ukis():
    r = [(p, n, Path(u)) for p in presets() for n, u in active_ukis(p.read_text()).items()]
    if not r: raise Fail("부팅 테마는 UKI 구성(mkinitcpio preset 의 *_uki)만 지원합니다. grub/sddm 은 따로 적용할 수 있습니다")
    if not CMDLINE.exists(): raise Fail(f"{CMDLINE} 이 없습니다")
    return r

def plan(comps, build, opt):
    """New contents for the text files, without touching anything."""
    new = {}
    if "grub" in comps:
        t = GRUB_DEF.read_text(); t = set_key(t, "GRUB_GFXMODE", opt["resolution"] + ",auto"); t = set_key(t, "GRUB_THEME", f'"{GRUB_DIR}/theme.txt"')
        t = set_key(t, "GRUB_TIMEOUT", str(opt["timeout"])); new[GRUB_DEF] = set_key(t, "GRUB_DISABLE_BOOTNEXT", "true") if opt["hide_bootnext"] else del_key(t, "GRUB_DISABLE_BOOTNEXT")
    if "boot" in comps:
        new[MKCONF] = add_hook(MKCONF.read_text()); new[CMDLINE] = add_cmdline(CMDLINE.read_text())
        for p, n, _ in ukis(): new[p] = set_splash(new.get(p) or p.read_text(), n, SPLASH)
        new[PLYCONF] = "[Daemon]\nTheme=ba-gamedev\nShowDelay=0\nDeviceTimeout=8\n"
    if "sddm" in comps: new[SDDM_CONF] = "[Theme]\nCurrent=ba-gamedev\nCursorTheme=breeze_cursors\n"
    return new

def read_options(build):
    o = json.loads((build / "options.json").read_text())
    if not re.fullmatch(r"\d{3,5}x\d{3,5}", o["resolution"]) or type(o["timeout"]) is not int or not 1 <= o["timeout"] <= 60 or type(o["hide_bootnext"]) is not bool: raise Fail("options.json 값이 잘못되었습니다")
    return o

def verify_uki(uki, tmp):
    say("부팅 이미지 검사:", uki); x = Path(tmp) / "x"; shutil.rmtree(x, ignore_errors=True); x.mkdir()
    p = subprocess.run(["lsinitcpio", "-x", str(uki)], cwd=x, capture_output=True, text=True)
    if p.returncode: raise Fail("lsinitcpio 실패: " + p.stderr)
    for f in PLY_DIR.iterdir():
        t = x / PLY_DIR.relative_to("/") / f.name
        if not t.exists() or not filecmp.cmp(f, t, shallow=False): raise Fail(f"부팅 이미지에 테마 파일이 없습니다: {f.name}")
    for lib in ("script.so", "renderers/drm.so"):
        if not (x / "usr/lib/plymouth" / lib).exists(): raise Fail(f"부팅 이미지에 {lib} 이 없습니다")
    s = Path(tmp) / "cmdline"; run("objcopy", "-O", "binary", "--only-section=.cmdline", uki, s, quiet=True)
    words = s.read_bytes().rstrip(b"\0").decode().split()
    want = " ".join(l for l in CMDLINE.read_text().splitlines() if not l.lstrip().startswith("#")).split()
    if words != want: raise Fail("부팅 이미지의 커널 옵션이 다릅니다")
    shutil.rmtree(x)

def regen_grub(txn, need=None):
    txn.keep(GRUB_CFG); t = GRUB_CFG.with_name("grub.cfg.ba-new")
    try:
        run("grub-mkconfig", "-o", t); run("grub-script-check", t)
        if need and need not in t.read_text(): raise Fail("grub.cfg 에 테마가 들어가지 않았습니다")
        os.replace(t, GRUB_CFG)
    finally: t.unlink(missing_ok=True)

def user():
    uid = os.environ.get("PKEXEC_UID") or os.environ.get("SUDO_UID")
    return pwd.getpwuid(int(uid)).pw_name if uid and uid != "0" else None

def apply(a):
    build = Path(a.build).resolve(); comps = a.components.split(",")
    if set(comps) - {"grub", "boot", "sddm"}: raise Fail("components: grub,boot,sddm")
    check_build(build); opt = read_options(build)
    need = {"grub": ["grub-mkconfig"], "boot": ["mkinitcpio", "lsinitcpio", "objcopy"], "sddm": ["sddm"]}
    for k in comps:
        for t in need[k]:
            if not shutil.which(t): raise Fail(f"{t} 이 설치되어 있지 않습니다")
        if not (build / {"grub": "grub/ba-arona/theme.txt", "boot": "plymouth/ba-gamedev/ba-gamedev.script", "sddm": "sddm/ba-gamedev/Main.qml"}[k]).is_file(): raise Fail(f"{k} 빌드가 없습니다. 먼저 build 를 실행하세요")
    new = plan(comps, build, opt)
    if a.dry_run:
        for p, t in new.items():
            old = p.read_text() if p.exists() else ""
            print("".join(difflib.unified_diff(old.splitlines(1), t.splitlines(1), str(p), str(p) + " (new)")) or f"= {p} (변경 없음)\n", end="")
        return
    if os.geteuid(): raise Fail("root 권한이 필요합니다")
    if "boot" in comps and not shutil.which("plymouthd"): run("pacman", "-S", "--needed", "--noconfirm", "plymouth")
    with tempfile.TemporaryDirectory(prefix="ba-theme.", dir="/var/tmp") as tmp:
        txn = Txn(tmp)
        try:
            BACKUP.mkdir(parents=True, exist_ok=True, mode=0o755)
            for p in [GRUB_DEF, CMDLINE, MKCONF, PLYCONF, *presets()]:    # first original wins
                if p.exists() and not (BACKUP / p.name).exists(): shutil.copy2(p, BACKUP / p.name)
            if "boot" in comps:
                images = [u for *_, u in ukis()]
                for u in images: txn.keep(u)
                pre = images[0].parent.parent / "backup/arch-linux-pretheme.efi"
                if not pre.exists() and images[0].exists():
                    if shutil.disk_usage(images[0].parent).free < images[0].stat().st_size * 2.5: raise Fail("/boot 여유 공간이 부족합니다")
                    say("현재 부팅 이미지 백업:", pre); pre.parent.mkdir(exist_ok=True); shutil.copyfile(images[0], pre)
                if pre.exists() and shutil.which("grub-mkconfig") and CUSTOM.parent.is_dir():
                    mnt, uuid = run("findmnt", "-no", "TARGET,UUID", "-T", pre, quiet=True).split()
                    entry = f"{MARK[0]}\nmenuentry 'Arch Linux (Backup: before theme)' --class arch {{\n  search --no-floppy --fs-uuid --set=root {uuid}\n  chainloader /{pre.relative_to(mnt)}\n}}\n{MARK[1]}\n"
                    old = CUSTOM.read_text() if CUSTOM.exists() else ""; txn.write(CUSTOM, strip_block(old) + entry); run("grub-script-check", CUSTOM)
            for p, t in new.items(): txn.write(p, t)
            if "grub" in comps: say("GRUB 테마 설치"); txn.tree(build / "grub/ba-arona", GRUB_DIR); regen_grub(txn, "ba-arona")
            if "sddm" in comps:
                say("SDDM 테마 설치"); txn.tree(build / "sddm/ba-gamedev", SDDM_DIR)
                if user(): txn.write(FACES / f"{user()}.face.icon", (build / "avatar.png").read_bytes())
            if "boot" in comps:
                say("부팅 테마 설치, 부팅 이미지 빌드"); txn.tree(build / "plymouth/ba-gamedev", PLY_DIR); txn.write(SPLASH, (build / "splash-gamedev.bmp").read_bytes())
                run("mkinitcpio", "-P")
                for u in images: verify_uki(u, tmp)
            os.sync()
        except BaseException:
            say("실패: 이전 상태로 되돌립니다"); txn.rollback(); say("복구 완료"); raise
    say("적용 완료:", ", ".join(comps))

def uninstall(a):
    if os.geteuid(): raise Fail("root 권한이 필요합니다")
    if not BACKUP.is_dir(): raise Fail(f"{BACKUP} 백업이 없습니다")
    targets = {p.name: p for p in [GRUB_DEF, CMDLINE, MKCONF, PLYCONF, *presets()]}
    with tempfile.TemporaryDirectory(prefix="ba-theme.", dir="/var/tmp") as tmp:
        txn = Txn(tmp)
        try:
            for p in presets():
                for u in active_ukis(p.read_text()).values(): txn.keep(u)
            boot = PLY_DIR.exists(); stamp = BACKUP / time.strftime("before-uninstall-%Y%m%d-%H%M%S"); stamp.mkdir()
            for n, p in targets.items():
                if p.exists(): shutil.copy2(p, stamp / n)
                if (BACKUP / n).exists(): txn.write(p, (BACKUP / n).read_bytes())
            for p in (SDDM_CONF, SDDM_DIR, PLY_DIR, SPLASH, GRUB_DIR): txn.remove(p)
            if user(): txn.remove(FACES / f"{user()}.face.icon")
            if boot: run("mkinitcpio", "-P")
            if CUSTOM.exists():
                rest = strip_block(CUSTOM.read_text()); txn.write(CUSTOM, rest) if rest.strip() else txn.remove(CUSTOM)
            if shutil.which("grub-mkconfig") and GRUB_CFG.exists(): regen_grub(txn)
            os.sync()
        except BaseException:
            say("실패: 이전 상태로 되돌립니다"); txn.rollback(); say("복구 완료"); raise
    say("제거 완료. 백업은", BACKUP, "에 남겨 두었습니다")

def main():
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("apply"); x.add_argument("--build", required=True); x.add_argument("--components", required=True); x.add_argument("--dry-run", action="store_true"); s.add_parser("uninstall")
    a = p.parse_args(); os.umask(0o022)
    try: {"apply": apply, "uninstall": uninstall}[a.cmd](a)
    except (Fail, OSError, ValueError, KeyError) as e: print("오류:", e, file=sys.stderr, flush=True); sys.exit(1)

if __name__ == "__main__": main()
