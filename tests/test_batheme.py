"""python -m unittest tests.test_batheme   (no root, no artwork needed; uses temp folders)"""
import http.client, importlib.util, io, json, shutil, tempfile, threading, unittest, zipfile
from pathlib import Path
from PIL import Image
from batheme import assets, build, config as c, server

spec = importlib.util.spec_from_file_location("sysapply", c.ROOT / "system/apply.py"); ap = importlib.util.module_from_spec(spec); spec.loader.exec_module(ap)


def png(w=64, h=64, col=(200, 60, 90, 255)):
    b = io.BytesIO(); Image.new("RGBA", (w, h), col).save(b, "PNG"); return b.getvalue()


class Temp(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self.old = (c.USER_ASSETS, c.CONFIG, c.BUILD)
        c.USER_ASSETS, c.CONFIG, c.BUILD = self.d / "assets", self.d / "config.json", self.d / "build"
    def tearDown(self): c.USER_ASSETS, c.CONFIG, c.BUILD = self.old; shutil.rmtree(self.d)


class Config(Temp):
    def test_rejects_bad_values(self):
        for bad in ({"grub": {"accent": "red"}}, {"grub": {"timeout": 0}}, {"grub": {"timeout": True}}, {"grub": {"title": "a\nb"}}, {"grub": {"title": "x" * 99}}, {"nope": {}}, {"boot": {"nope": 1}}, {"boot": {"sprite_cuts": "0,5"}}, {"boot": {"hop": float("nan")}}, {"grub": {"resolution": "1x1"}}, []):
            with self.assertRaises(c.ConfigError, msg=repr(bad)): c.merge(c.defaults(), bad)
    def test_roundtrip(self):
        c.save(c.merge(c.load(), {"boot": {"sprite_cuts": "69, 25"}})); self.assertEqual(c.load()["boot"]["sprite_cuts"], "25,69")


    def test_assign(self):
        n = c.assign(c.defaults(), ["grub.timeout=9", "desktop.lock=false", "grub.title=A=B"]); self.assertEqual((n["grub"]["timeout"], n["desktop"]["lock"], n["grub"]["title"]), (9, False, "A=B"))
        for bad in ("grub.timeout", "grub.timeout=x", "grub.timeout=0", "desktop.lock=yes", "x.y=1"):
            with self.assertRaises(c.ConfigError, msg=bad): c.assign(c.defaults(), [bad])


class Assets(Temp):
    def test_custom_upload_changes_mode(self):
        assets.store("logo", png()); self.assertEqual(c.load()["boot"]["logo_mode"], "as-is")
        with self.assertRaises(c.ConfigError): assets.store("logo", b"<svg/>")
        with self.assertRaises(c.ConfigError): assets.store("../x", png())
    def test_goods_only_known_members(self):
        z = self.d / "g.zip"
        with zipfile.ZipFile(z, "w") as f: f.writestr("../../evil.png", png()); f.writestr(c.SLOT["sprite"]["member"], png())
        self.assertEqual(assets.import_goods(z), ["sprite"]); self.assertEqual([p.name for p in c.USER_ASSETS.iterdir()], ["sprite.png"])
        self.assertFalse((self.d.parent / "evil.png").exists())


class Build(Temp):
    def test_needs_upload(self):
        with self.assertRaises(c.ConfigError): build.build()
    def test_placeholder_build_and_escaping(self):
        evil = '"; Qt.quit(); //'
        cfg = c.merge(c.defaults(), {"sddm": {"start_text": evil}, "grub": {"resolution": "1366x768"}})
        out = build.build(cfg, allow_missing=True); js = (out / "sddm/ba-gamedev/settings.js").read_text()
        self.assertEqual(json.loads(js.split("var cfg = ")[1].rstrip().rstrip(";"))["start_text"], evil)
        t = (out / "grub/ba-arona/theme.txt").read_text(); self.assertNotRegex(t, r"\d\.\d+%"); self.assertNotRegex(t, r"@(?!TIMEOUT_NOTIFICATION_SHORT@)[A-Z_0-9]+@")
        for f in ("plymouth/ba-gamedev/chibi0.png", "splash-gamedev.bmp", "desktop/ksplash/contents/splash/settings.js", "options.json"): self.assertTrue((out / f).exists(), f)
        ap.check_build(out); (out / "link").symlink_to("/etc/shadow")
        with self.assertRaises(ap.Fail): ap.check_build(out)


class SystemEdits(unittest.TestCase):
    def test_idempotent(self):
        t = ap.set_key("A=1\n#GRUB_THEME=x\n", "GRUB_THEME", '"y"'); self.assertEqual(t, 'A=1\nGRUB_THEME="y"\n'); self.assertEqual(ap.set_key(t, "GRUB_THEME", '"y"'), t); self.assertEqual(ap.del_key(t, "GRUB_THEME"), "A=1\n")
        h = ap.add_hook("X=1\nHOOKS=(base udev autodetect)\n"); self.assertIn("(base udev plymouth autodetect)", h); self.assertEqual(ap.add_hook(h), h)
        self.assertIn("(base systemd plymouth kms)", ap.add_hook("HOOKS=(base systemd kms)\n"))
        m = ap.add_cmdline("root=X rw loglevel=4\n"); self.assertTrue(m.startswith("root=X rw loglevel=4 quiet splash rd.udev")); self.assertNotIn("loglevel=3", m); self.assertEqual(ap.add_cmdline(m), m)
    def test_preset(self):
        t = "PRESETS=('default')\ndefault_uki=\"/boot/a.efi\"\ndefault_options=\"--splash /old.bmp -S x\"\nfallback_uki=\"/boot/b.efi\"\n"
        self.assertEqual(ap.active_ukis(t), {"default": "/boot/a.efi"}); self.assertIn('"--splash /n.bmp -S x"', ap.set_splash(t, "default", "/n.bmp")); self.assertIn('fallback_options="--splash /n"', ap.set_splash(t, "fallback", "/n"))
    def test_custom_cfg(self):
        mine = "menuentry 'mine' {\n  true\n}\n"; legacy = "menuentry 'Arch Linux (Backup: before theme)' --class arch {\n  search x\n  chainloader /EFI/backup/arch-linux-pretheme.efi\n}\n"
        self.assertEqual(ap.strip_block(mine + legacy), mine); self.assertEqual(ap.strip_block(mine + ap.MARK[0] + "\nfoo\n" + ap.MARK[1] + "\n"), mine)
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / "k").mkdir(); (d / "a").write_text("old"); (d / "t").mkdir(); (d / "t/x").write_text("1"); (d / "s").mkdir(); (d / "s/y").write_text("2")
            x = ap.Txn(d / "k"); x.write(d / "a", "new"); x.write(d / "b", "made"); x.tree(d / "s", d / "t"); self.assertEqual([p.name for p in (d / "t").iterdir()], ["y"]); x.rollback()
            self.assertEqual((d / "a").read_text(), "old"); self.assertFalse((d / "b").exists()); self.assertEqual([p.name for p in (d / "t").iterdir()], ["x"])


class Server(Temp):
    def setUp(self):
        super().setUp(); self.s = server.make_server(0, "tok"); self.p = self.s.server_port; threading.Thread(target=self.s.serve_forever, daemon=True).start()
    def tearDown(self): self.s.shutdown(); self.s.server_close(); super().tearDown()
    def req(self, m, path, body=None, token="tok", host=None):
        h = http.client.HTTPConnection("127.0.0.1", self.p); h.request(m, path, body, {"X-Token": token, "Host": host or f"127.0.0.1:{self.p}"}); r = h.getresponse(); d = r.read(); h.close(); return r.status, d
    def test_guards(self):
        self.assertEqual(self.req("GET", "/api/state", token="")[0], 403); self.assertEqual(self.req("GET", "/api/state", host=f"evil.test:{self.p}")[0], 403)
        self.assertEqual(self.req("GET", "/")[0], 200); self.assertEqual(self.req("GET", "/../config.py")[0], 404); self.assertEqual(self.req("GET", "/api/image/..%2f..")[0], 400)
    def test_flow(self):
        self.assertEqual(self.req("PUT", "/api/config", b'{"grub":{"timeout":9}}')[0], 200); self.assertEqual(c.load()["grub"]["timeout"], 9); self.assertEqual(self.req("PUT", "/api/config", b'{"grub":{"timeout":999}}')[0], 400)
        self.assertEqual(self.req("PUT", "/api/image/lock", png())[0], 200); self.assertEqual(self.req("GET", "/api/image/lock")[0], 200); self.assertEqual(self.req("PUT", "/api/image/lock", b"no")[0], 400)
        self.assertEqual(self.req("POST", "/api/apply", b'["grub"]')[0], 400)
        for n in ("grub", "boot", "shutdown", "sddm", "login", "wallpaper", "lock"): self.assertEqual(self.req("GET", "/api/preview/" + n)[0], 200, n)


if __name__ == "__main__": unittest.main()
