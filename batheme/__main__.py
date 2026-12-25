import argparse, subprocess, sys
from . import config as c

ROOT_PARTS = ("grub", "boot", "sddm")


def parts(s):
    r = [x for x in c.COMPONENTS if x in s.split(",")]
    if not r or len(r) != len(set(s.split(","))): raise c.ConfigError("components: " + ",".join(c.COMPONENTS))
    return r


def root_cmd(comps): return ["pkexec", "/usr/bin/python3", "-I", str(c.ROOT / "system/apply.py"), "apply", "--build", str(c.BUILD), "--components", ",".join(comps)]


def main():
    p = argparse.ArgumentParser(prog="ba-theme", description="Blue Archive boot/login theme builder for Arch + KDE"); s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("ui", help="웹 설정 화면 열기 (로컬 전용)"); x.add_argument("--port", type=int, default=8765); x.add_argument("--no-browser", action="store_true")
    x = s.add_parser("import", help="직접 받은 디지털 굿즈 ZIP 가져오기"); x.add_argument("zip", nargs="+")
    x = s.add_parser("image", help="이미지 한 장을 슬롯에 넣기"); x.add_argument("slot", choices=list(c.SLOT)); x.add_argument("file")
    s.add_parser("status", help="이미지 준비 상태")
    for n, h in (("build", "build/ 에 테마 생성"), ("apply", "빌드 후 시스템에 적용 (암호 창)")):
        x = s.add_parser(n, help=h); x.add_argument("--components", default=",".join(c.COMPONENTS)); 
        if n == "build": x.add_argument("--placeholders", action="store_true", help="이미지가 없어도 자리표시로 빌드")
        else: x.add_argument("--dry-run", action="store_true", help="바뀔 설정 파일만 보기")
    s.add_parser("uninstall", help="설치 전 상태로 복원"); s.add_parser("test-sddm", help="빌드된 로그인 화면을 창으로 미리보기")
    a = p.parse_args()
    if a.cmd == "ui": from . import server; server.serve(a.port, not a.no_browser)
    elif a.cmd == "import":
        from . import assets
        for z in a.zip:
            try: print(z, "->", ", ".join(assets.import_goods(z)))
            except c.ConfigError as e: print(z, "-> 건너뜀:", e)
    elif a.cmd == "image": from . import assets; print(assets.store(a.slot, open(a.file, "rb").read()))
    elif a.cmd == "status":
        for x in c.SLOTS: print("OK  " if c.slot_path(x["id"]).exists() else "없음", f"{x['id']:10} {x['label']}  [{x['pack']}] {x['member']}")
        print("공식 다운로드:", c.GOODS_URL)
    elif a.cmd == "build": from . import build; print(build.build(components=parts(a.components), allow_missing=a.placeholders))
    elif a.cmd == "apply":
        from . import build, desktop
        comps = parts(a.components); build.build(components=comps); r = [x for x in comps if x in ROOT_PARTS]
        if a.dry_run: sys.exit(subprocess.run(root_cmd(r)[1:] + ["--dry-run"]).returncode if r else 0)
        if r and subprocess.run(root_cmd(r)).returncode: sys.exit(1)
        if "desktop" in comps: desktop.apply()
    elif a.cmd == "uninstall":
        from . import desktop
        r = subprocess.run(["pkexec", "/usr/bin/python3", "-I", str(c.ROOT / "system/apply.py"), "uninstall"]).returncode
        if r: sys.exit(r)
        desktop.reset(); print("바탕화면과 유저 아이콘은 시스템 설정에서 바꿔 주세요")
    elif a.cmd == "test-sddm": subprocess.run(["sddm-greeter-qt6", "--test-mode", "--theme", str(c.BUILD / "sddm/ba-gamedev")])


try: main()
except (c.ConfigError, RuntimeError, OSError) as e: print("오류:", e, file=sys.stderr); sys.exit(1)
