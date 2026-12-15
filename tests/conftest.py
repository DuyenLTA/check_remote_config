"""FakeAdb: tang adb gia, ghi lai lenh da goi. Suite chay duoc khi khong cam may.

Du lieu trong `fixtures/` la NOI DUNG THAT doc tu may (Pixel 4 / Pixel 7,
2026-09-07), rut gon so key cho de doc. Nho vay test gac dung schema that chu
khong phai schema tu tuong tuong ra.
"""

from __future__ import annotations

import json
import pathlib

import pytest

@pytest.fixture(autouse=True)
def _khong_ghi_plan_tuan_that(monkeypatch):
    """May dev co RC_PLAN_TUAN_SHEET: test luong test pass khong duoc tai / ghi sheet plan that (plan_tuan_ghi)."""
    monkeypatch.setenv("RC_PLAN_TUAN_GHI", "0")
    # Test can plan thi tu setenv + gia `plan_tuan.tai`; khong de luong nhan build tai sheet plan that cua may.
    monkeypatch.delenv("RC_PLAN_TUAN_SHEET", raising=False)


@pytest.fixture(autouse=True)
def _khong_tai_sheet_thong_so_kt(monkeypatch):
    """cham_thu_muc tai sheet thong so KT de biet loai ad in-app: test khong duoc goi mang -> coi nhu tai hong.
    Test can sheet thi tu monkeypatch `_tai_file` tra file xlsx tu tao."""
    from rcr import sdk_nextgen_loai_ad_inapp_tu_sheet
    from rcr.models import RcError

    def _hong(_out_dir):
        raise RcError("test khong tai sheet that")

    monkeypatch.setattr(sdk_nextgen_loai_ad_inapp_tu_sheet, "_tai_file", _hong)


PKG = "com.ai.videogenerator.photocreator.aiart"
SERIAL = "29301FDH2006K7"
APP_ID = "1:310944273102:android:c1649cae37e57475f4b69f"
ACTIVATE = f"frc_{APP_ID}_firebase_activate.json"
SETTINGS = f"frc_{APP_ID}_firebase_settings.xml"

# --- noi dung file that (rut gon) -------------------------------------------

ACTIVATE_JSON = json.dumps(
    {
        "configs_key": {
            "enable_onb3_screen": "true",
            "splash_banner_change": "true",
            "ad_load_timeout": "20",
            "banner_fail_time": "3",
            "paywall_config": '{"a":1}',
            "ad_positions_high_rank": '["LFO1","LFO2"]',
        },
        "fetch_time_key": 1781492084614,
        "abt_experiments_key": [],
        "personalization_metadata_key": {},
        "template_version_number_key": 232,
        "rollout_metadata_key": [],
    },
    separators=(",", ":"),
)

SETTINGS_XML = """<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <string name="last_fetch_etag">etag-310944273102-firebase-fetch-781665809</string>
    <long name="backoff_end_time_in_millis" value="-1" />
    <long name="last_template_version" value="232" />
    <int name="last_fetch_status" value="-1" />
    <long name="last_fetch_time_in_millis" value="1781492084614" />
    <int name="num_failed_fetches" value="0" />
</map>
"""

# Mirror THAT: ten key y het RC.
MIRROR_FIRST_OPEN = """<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <boolean name="enable_onb3_screen" value="true" />
    <boolean name="splash_banner_change" value="true" />
    <string name="layout_onb2_screen">layout1</string>
    <int name="banner_fail_time" value="3" />
</map>
"""

MIRROR_BILLING = """<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <string name="paywall_config">{&quot;a&quot;:1}</string>
</map>
"""

# 0 key giao voi RC -> STATE NOI BO app, tuyet doi khong duoc ghi vao.
LOCAL_PREFS = """<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <boolean name="ARG_KEY_SHOW_LFO" value="true" />
    <boolean name="ARG_KEY_SHOW_ONBOARDING" value="false" />
    <string name="ARG_KEY_SELECTED_LANGUAGE">vi</string>
</map>
"""

WIDGET_LOCAL = """<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <boolean name="widget_fetch_successful" value="true" />
</map>
"""

FILES_LS = f"""PersistedInstallation.W0RFRkFVTFRd.json
{ACTIVATE}
frc_{APP_ID}_fireperf_activate.json
frc_{APP_ID}_firebase_defaults.json
generatefid.lock
profileInstalled
"""

PREFS_LS = """admin.xml
com.google.firebase.crashlytics.xml
vsl_billing_remote_config.xml
vsl_template4_prefs.xml
vsl_template4_remote_first_open.xml
vsl_widget_local_prefs.xml
""" + f"{SETTINGS}\n"

DEVICES_OUT = f"""List of devices attached
{SERIAL}         device usb:1-1 product:panther model:Pixel_7 device:panther
99261FFAZ0077C         unauthorized usb:1-2
"""

PACKAGES_OUT = f"package:{PKG}\npackage:ai.photogenerator.aivideo.aivideogenerator.aiart\n"


class FakeAdb:
    """Tang adb gia. `files` map duong-dan-tren-device -> noi dung.

    `fails` khop theo chuoi con trong dong lenh -> tra (stdout, stderr, code).
    """

    def __init__(self, *, files=None, fails=None, debuggable=True, rooted=False, adb_root=False):
        self.calls: list[str] = []
        self.fails = fails or {}
        self.debuggable = debuggable
        self.rooted = rooted
        # `adb root`: shell da la uid 0 (emulator Google APIs), khong co `su -c`.
        self.adb_root = adb_root
        self.tmp: dict[str, str] = {}  # /data/local/tmp/... -> noi dung
        self.files = dict(files) if files is not None else {
            f"files/{ACTIVATE}": ACTIVATE_JSON,
            f"shared_prefs/{SETTINGS}": SETTINGS_XML,
            "shared_prefs/vsl_template4_remote_first_open.xml": MIRROR_FIRST_OPEN,
            "shared_prefs/vsl_billing_remote_config.xml": MIRROR_BILLING,
            "shared_prefs/vsl_template4_prefs.xml": LOCAL_PREFS,
            "shared_prefs/vsl_widget_local_prefs.xml": WIDGET_LOCAL,
        }

    # --- interface ma app_sandbox / rc_baseline / rc_write dung --------------

    async def _run(self, *args, timeout=None):
        """rc_write goi truc tiep de `adb push`."""
        cmd = " ".join(args)
        self.calls.append(cmd)
        for needle, res in self.fails.items():
            if needle in cmd:
                return res
        if "push" in args:
            i = args.index("push")
            local, remote = args[i + 1], args[i + 2]
            self.tmp[remote] = pathlib.Path(local).read_text(encoding="utf-8")
            return f"1 file pushed to {remote}\n", "", 0
        if "shell" in args:
            i = args.index("shell")
            return self._dispatch(f"-s {args[1]} shell " + " ".join(args[i + 1:]))
        return "", "", 0

    async def shell(self, serial, *args, timeout=None):
        return self._dispatch(f"-s {serial} shell " + " ".join(args))

    async def shell_line(self, serial, line, timeout=None):
        return self._dispatch(f"-s {serial} shell {line}")

    async def devices(self):
        from rcr.adb_parsers import parse_devices

        return parse_devices(DEVICES_OUT)

    async def packages(self, serial):
        from rcr.adb_parsers import parse_packages

        return parse_packages(PACKAGES_OUT)

    async def is_debuggable(self, serial, package):
        return self.debuggable

    # --- dieu phoi -----------------------------------------------------------

    def _dispatch(self, cmd: str) -> tuple[str, str, int]:
        self.calls.append(cmd)
        for needle, res in self.fails.items():
            if needle in cmd:
                return res
        if "svc wifi" in cmd or "svc data" in cmd:
            # May that: `svc` khong in gi, trang thai doc bang ping o buoc sau.
            self.mang = "enable" in cmd
            return "", "", 0
        if "ping " in cmd:
            # Ping la thu DUY NHAT net_ctl tin: `svc` tra ve ngay ca khi mang
            # chua len. Fake phai tra loi theo dung trang thai svc vua dat.
            return ("THONG" if getattr(self, "mang", True) else "TAC") + "\n", "", 0
        if " rm -f /data/local/tmp/" in cmd:
            self.tmp.pop(cmd.rsplit(" ", 1)[1], None)
            return "", "", 0
        if " run-as " in f" {cmd} " or cmd.endswith("run-as"):
            if not self.debuggable:
                return "", f"run-as: package not debuggable: {PKG}", 1
            return self._as_app(cmd)
        if "su -c" in cmd:
            if not self.rooted:
                return "", "/system/bin/sh: su: not found", 127
            return self._as_root(cmd)
        if self.adb_root:
            if cmd.endswith(" shell id"):
                return "uid=0(root) gid=0(root)\n", "", 0
            if " shell cd " in cmd:
                return self._as_root(cmd)
        return "", "", 0

    def _as_root(self, cmd: str) -> tuple[str, str, int]:
        """Root co cwd `/` (khac run-as) -> lenh doc/ghi bang duong dan tuong
        doi ma khong `cd` vao thu muc app la trung cho khac, giong may that."""
        if " id" in self._unquote(cmd) and "/data/data/" not in cmd:
            return self._as_app(cmd)
        if f"cd /data/data/{PKG} &&" not in self._unquote(cmd):
            return "", "No such file or directory (cwd la /)", 1
        return self._as_app(cmd)

    @staticmethod
    def _unquote(cmd: str) -> str:
        """Bo lop nhay cua shell - tren may that `sh` tu boc.

        app_sandbox.quote() boc nhay don va escape nhay trong thanh `'\''`.
        Fake phai boc lai de match duoc lenh, giong `sh` tren device.
        """
        # `su -c '<inner>'` co HAI lop nhay (sh boc 1 lop, roi arg boc lop nua)
        # -> boc den khi on dinh, giong `sh` tren device.
        prev = None
        while prev != cmd:
            prev = cmd
            cmd = cmd.replace("'\\''", "\x00").replace("'", "").replace("\x00", "'")
        return cmd

    def _as_app(self, cmd: str) -> tuple[str, str, int]:
        cmd = self._unquote(cmd)
        if ">" in cmd and "cat " in cmd:
            # `cat <tmp> > <dest>` (ca duong su, run-as, va duong stdin)
            # Duong stdin co dang `cat <tmp> | run-as pkg sh -c cat > <dest>`
            # -> nguon nam TRUOC dau pipe. May that thi `sh` lo viec nay.
            head = cmd.split("|", 1)[0] if "|" in cmd else cmd
            src = head.split("cat ", 1)[1].split(">")[0].strip()
            dest = cmd.rsplit(">", 1)[1].strip()
            if src.startswith("/data/local/tmp/"):
                if src not in self.tmp:
                    return "", f"cat: {src}: No such file or directory", 1
                self.files[dest] = self.tmp[src]
            else:
                # duong stdin: noi dung den qua pipe -> lay tu tmp trong dong lenh
                for k in self.tmp:
                    if k in cmd:
                        self.files[dest] = self.tmp[k]
                        break
            return "", "", 0
        if " id" in cmd and " ls " not in cmd and " cat " not in cmd:
            return ("uid=0(root)\n" if "su -c" in cmd else f"uid=10123({PKG})\n"), "", 0
        if " ls " in cmd:
            sub = cmd.rsplit(" ls ", 1)[1].strip()
            if sub == "files":
                return FILES_LS, "", 0
            if sub == "shared_prefs":
                return PREFS_LS, "", 0
            return "", f"ls: {sub}: No such file or directory", 1
        if " cat " in cmd:
            path = cmd.rsplit(" cat ", 1)[1].strip()
            content = self.files.get(path)
            if content is None:
                return "", f"cat: {path}: No such file or directory", 1
            return content, "", 0
        return "", "", 0

    def cmds_with(self, needle: str) -> list[str]:
        return [c for c in self.calls if needle in c]


@pytest.fixture
def adb():
    return FakeAdb()

@pytest.fixture(autouse=True)
def _no_discord(monkeypatch):
    """Test khong bao gio duoc cham mang that: tat thong bao Discord mac dinh."""
    monkeypatch.setenv("DISCORD_NOTIFY", "0")
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    from rcr import discord_notify
    # May dev co token bot that trong registry: test khong duoc gui bang bot.
    monkeypatch.setattr(discord_notify, "_qua_bot", lambda: None)


@pytest.fixture(autouse=True)
def _out_tam(monkeypatch, tmp_path):
    """Test khong duoc ghi vao `<repo>/out` that: file luot ghi sau moi case, test goi
    CLI khong truyen --out-dir thi roi vao do."""
    from rcr import cli_check

    monkeypatch.setattr(cli_check, "DEFAULT_OUT", tmp_path / "out")


@pytest.fixture(autouse=True)
def _khong_dung_firebase_that(monkeypatch):
    """May dev da `firebase login` thi ban release se di duong doi RC qua Firebase - test khong duoc cham server
    that. Test rieng cua duong Firebase tu bat lai."""
    from rcr import rc_firebase
    monkeypatch.setattr(rc_firebase, "da_dang_nhap", lambda: False)


@pytest.fixture(autouse=True)
def _quen_firebase_da_nho():
    """Template / token / installation Firebase nho theo tien trinh - test sau khong duoc thay cua test truoc."""
    from rcr import rc_firebase_app, rc_firebase_http
    rc_firebase_http.quen()
    rc_firebase_app._INST.clear()
    yield
    rc_firebase_http.quen()
    rc_firebase_app._INST.clear()


@pytest.fixture(autouse=True)
def _testvsl_san_sang(monkeypatch):
    """Bot kiem dieu kien testvsl tren Firebase that (keo APK qua adb) truoc luot release -> test mac dinh coi la
    san sang; test cua chinh buoc kiem (test_bot_kiem_testvsl) goi ham that qua `bot_kiem_testvsl.THAT`."""
    from rcr import bot_kiem_testvsl

    async def san_sang(serial, package):
        return None

    async def khong_tao(serial, package, version, ma=""):
        return ""
    monkeypatch.setattr(bot_kiem_testvsl, "loi_testvsl", san_sang)
    monkeypatch.setattr(bot_kiem_testvsl, "tu_tao", khong_tao)    # test khong publish Firebase that


@pytest.fixture(autouse=True)
def _usage_log_khong_ghi_vao_out_that(tmp_path, monkeypatch):
    """Test goi `bao_ket_qua` voi bot gia (out = out/ that cua repo) tung ghi dong gia "AIP920 ... pkg.a" vao
    out/usage-log-bot.md moi lan chay suite (11/11/2026). Ghi vao out/ that thi chuyen sang tmp_path."""
    from rcr import usage_log

    that = (pathlib.Path(__file__).resolve().parents[1] / "out").resolve()
    goc = usage_log.ghi_luot_bot

    def ghi(job, kq, out_dir, *a, **k):
        if pathlib.Path(out_dir).resolve() == that:
            out_dir = tmp_path
        return goc(job, kq, out_dir, *a, **k)

    monkeypatch.setattr(usage_log, "ghi_luot_bot", ghi)


@pytest.fixture(autouse=True)
def _tin_hieu_luot_khong_ghi_vao_out_that(tmp_path, monkeypatch):
    """Test chay luong bot voi out = out/ that: so tin hieu luot khong duoc nhan dong gia vao file that."""
    from rcr import tin_hieu_luot

    that = (pathlib.Path(__file__).resolve().parents[1] / "out").resolve()
    goc = tin_hieu_luot.ghi

    def ghi(out, dong):
        return goc(tmp_path if pathlib.Path(out).resolve() == that else out, dong)

    monkeypatch.setattr(tin_hieu_luot, "ghi", ghi)
