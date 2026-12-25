#!/usr/bin/env python3
"""Boots the built GRUB + Plymouth theme in QEMU and saves screenshots. Never touches /boot, needs no root.

  ./ba-theme build --components grub,boot && python3 tests/vm_boot.py
QEMU/OVMF packages are downloaded from your pacman mirrors, signature-checked and unpacked in .cache/vm (not installed).
"""
import json, os, shutil, socket, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parent.parent; C = R / ".cache/vm"; Q, T, SHOT = C / "root", C / "test", R / ".cache/vm-shots"
PKGS = "qemu-system-x86 edk2-ovmf qemu-hw-display-virtio-vga qemu-hw-display-virtio-gpu qemu-hw-display-virtio-gpu-pci".split()
sh = lambda *a, **k: subprocess.run(list(map(str, a)), check=True, **k)


def tools():
    if (C / ".ok").exists(): return
    shutil.rmtree(C, ignore_errors=True); (C / "pkgs").mkdir(parents=True); Q.mkdir()
    urls = [u for u in subprocess.run(["pacman", "-Sp", *PKGS], check=True, capture_output=True, text=True).stdout.split() if u.startswith("http")]
    get = lambda u: sh("curl", "-sSfL", "-o", C / "pkgs" / u.split("/")[-1], u)
    with ThreadPoolExecutor(6) as ex: list(ex.map(get, urls + [u + ".sig" for u in urls]))
    for u in urls:
        p = C / "pkgs" / u.split("/")[-1]
        v = subprocess.run(["pacman-key", "--verify", f"{p}.sig", p], capture_output=True, text=True)
        if v.returncode: sys.exit(f"서명 확인 실패: {p.name}\n{v.stderr[-600:]}")
        sh("bsdtar", "-xf", p, "-C", Q)
    shutil.rmtree(C / "pkgs"); (C / ".ok").touch()


def disk():
    shutil.rmtree(T, ignore_errors=True); esp = T / "esp"; hooks = T / "hooks/install"
    for d in ("EFI/BOOT", "EFI/Linux", "grub/themes", "grub/fonts"): (esp / d).mkdir(parents=True)
    hooks.mkdir(parents=True)
    (hooks / "batest").write_text(f'''#!/bin/bash
build(){{
 add_binary /usr/lib/plymouth/script.so
 local f; for f in "{R}"/build/plymouth/ba-gamedev/*; do add_file "$f" "/usr/share/plymouth/themes/ba-gamedev/${{f##*/}}"; done
 mkdir -p "$BUILDROOT/etc/plymouth"; rm -f "$BUILDROOT/etc/plymouth/plymouthd.conf"
 printf '[Daemon]\\nTheme=ba-gamedev\\nShowDelay=0\\nDeviceTimeout=8\\n' > "$BUILDROOT/etc/plymouth/plymouthd.conf"
}}
''')
    (T / "mk.conf").write_text('MODULES=(virtio_gpu virtio_pci)\nHOOKS=(base udev plymouth batest)\nCOMPRESSION="zstd"\n')
    # OVMF exposes a serial console, which would make Plymouth fall back to text mode
    (T / "cmdline").write_text("root=PARTUUID=00000000-dead rw rootdelay=60 quiet splash loglevel=3 rd.udev.log_level=3 vt.global_cursor_default=0 plymouth.ignore-serial-consoles\n")
    kv = os.uname().release
    sh("mkinitcpio", "-c", T / "mk.conf", "-D", T / "hooks", "-D", "/usr/lib/initcpio", "-k", kv, "--kernelimage", f"/usr/lib/modules/{kv}/vmlinuz", "--cmdline", T / "cmdline",
       "--splash", R / "build/splash-gamedev.bmp", "-U", esp / "EFI/Linux/arch-linux.efi", stdout=subprocess.DEVNULL)
    shutil.copytree("/usr/lib/grub/x86_64-efi", esp / "grub/x86_64-efi", ignore=shutil.ignore_patterns("*.image", "*.img")); shutil.copy("/usr/share/grub/unicode.pf2", esp / "grub/fonts"); shutil.copytree(R / "build/grub/ba-arona", esp / "grub/themes/ba-arona")
    o = json.loads((R / "build/options.json").read_text()); fonts = "\n".join(f"loadfont ($root)/grub/themes/ba-arona/{f.name}" for f in (R / "build/grub/ba-arona").glob("*.pf2"))
    (esp / "grub/grub.cfg").write_text(f"set default=0\nset timeout=8\nloadfont unicode\nset gfxmode={o['resolution']},auto\ninsmod efi_gop\ninsmod gfxterm\nterminal_input console\nterminal_output gfxterm\ninsmod gfxmenu\ninsmod png\n{fonts}\nset theme=($root)/grub/themes/ba-arona/theme.txt\nexport theme\nuki\nmenuentry 'UEFI Firmware Settings' {{ fwsetup }}\nmenuentry 'Arch Linux (Backup: before theme)' {{ true }}\n")
    (T / "embed.cfg").write_text("search --no-floppy --file --set=root /grub/grub.cfg\nset prefix=($root)/grub\n")
    sh("grub-script-check", esp / "grub/grub.cfg"); sh("grub-mkimage", "-O", "x86_64-efi", "-c", T / "embed.cfg", "-p", "/grub", "-o", esp / "EFI/BOOT/BOOTX64.EFI", *"fat part_msdos part_gpt search search_fs_file normal configfile".split())
    return o["resolution"].split("x")


def boot(res):
    shutil.rmtree(SHOT, ignore_errors=True); SHOT.mkdir(); fw = Q / "usr/share/edk2/x64"; shutil.copy(fw / "OVMF_VARS.4m.fd", T / "vars.fd"); sk = f"/tmp/ba-vm-{os.getpid()}.sock"
    q = subprocess.Popen([Q / "usr/bin/qemu-system-x86_64", "-L", Q / "usr/share/qemu", "-enable-kvm", "-cpu", "host", "-m", "1024", "-smp", "2", "-machine", "q35", "-display", "none", "-nic", "none",
        "-drive", f"if=pflash,format=raw,readonly=on,file={fw}/OVMF_CODE.4m.fd", "-drive", f"if=pflash,format=raw,file={T}/vars.fd", "-drive", f"format=raw,file=fat:rw:{T}/esp,if=virtio",
        "-vga", "none", "-device", f"virtio-vga,xres={res[0]},yres={res[1]}", "-serial", f"file:{T}/serial.log", "-qmp", f"unix:{sk},server,nowait"],
        env={**os.environ, "LD_LIBRARY_PATH": str(Q / "usr/lib"), "QEMU_MODULE_DIR": str(Q / "usr/lib/qemu")})
    try:
        s = socket.socket(socket.AF_UNIX)
        for _ in range(50):
            try: s.connect(sk); break
            except OSError: time.sleep(.1)
        f = s.makefile("rw"); f.readline()
        def cmd(x, **a):
            f.write(json.dumps({"execute": x, "arguments": a}) + "\n"); f.flush()
            while not ({"return", "error"} & (r := json.loads(f.readline())).keys()): pass
            if "error" in r: raise RuntimeError(r)
        cmd("qmp_capabilities"); t0 = time.time()
        for t, name in ((5, "1-grub"), (5.5, None), (12, "2-boot"), (16, "3-boot")):
            time.sleep(max(0, t0 + t - time.time()))
            cmd("screendump", filename=str(SHOT / f"{name}.png"), format="png") if name else cmd("send-key", keys=[{"type": "qcode", "data": "ret"}])
    finally: q.kill(); q.wait(); Path(sk).unlink(missing_ok=True)


tools(); boot(disk()); print("스크린샷:", *sorted(SHOT.iterdir()), sep="\n  ")
