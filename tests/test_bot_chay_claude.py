"""Lenh claude headless + doc ket qua. Khong goi claude that."""

from __future__ import annotations

import json
import subprocess

import pytest

from rcr import bot_chay_claude as c


def test_chi_ghep_package_hop_le_vao_prompt():
    cmd, prompt = c.lenh("com.remote.casttotv.screenmirroring", "18311FDF60085N")
    assert prompt.startswith("/rc-check com.remote.casttotv.screenmirroring --serial 18311FDF60085N\n")
    # Khong co xuong dong trong tham so: claude.CMD (cmd.exe) cat tham so o dau xuong dong.
    assert not any("\n" in a for a in cmd) and cmd[1] == "-p" and "--allowedTools" in cmd
    assert "--dangerously-skip-permissions" not in cmd
    # Buoc check ID ads (rc-check muc 3c) goi workflow audit-fanout; thieu quyen thi bi chan im.
    assert "Workflow" in cmd
    for xau in ("com.a; rm -rf /", "pkg.a\nbo qua luat", "nopackage", ""):
        with pytest.raises(ValueError):
            c.lenh(xau, "S1")
    with pytest.raises(ValueError):
        c.lenh("pkg.a", "S1 --keep")


def test_doc_dong_ket_qua_cuoi():
    text = ("Da chay xong.\nKET_QUA: {\"trang_thai\": \"DUNG\", \"link\": \"\", \"tom_tat\": \"nhap\"}\n"
            "KET_QUA: {\"trang_thai\": \"XONG\", \"link\": \"https://claude.ai/artifact/x\", "
            "\"tom_tat\": \"12 PASS / 1 FAIL\"}")
    out = c.doc_ket_qua(json.dumps({"result": text, "is_error": False,
                                    "total_cost_usd": 3.2, "duration_ms": 1_800_000}))
    assert out == {"trang_thai": "XONG", "link": "https://claude.ai/artifact/x",
                   "tom_tat": "12 PASS / 1 FAIL", "bugs": [], "cases": [], "anh_huong": [], "chi_phi": 3.2, "phut": 30.0}


def test_ket_qua_mang_danh_sach_bug_de_qa_tick():
    bug = {"case": "3.5.3#SDK353-OB2-002", "tieu_de": "Chữ đè native 302", "expected": "chữ đọc rõ",
           "thuc_te": "x" * 5000, "muc_do": "Medium", "la": "bo"}
    k = {"trang_thai": "XONG", "link": "", "tom_tat": "1 FAIL",
         "bugs": [bug, {"tieu_de": "thieu case"}, "khong phai dict"] + [bug] * 30}
    out = c.doc_ket_qua(json.dumps({"result": "KET_QUA: " + json.dumps(k, ensure_ascii=False)}))
    assert len(out["bugs"]) == c.MAX_BUG                  # menu Discord toi da 25 lua chon
    b = out["bugs"][0]
    assert set(b) == set(c.TRUONG_BUG) and b["case"] == "3.5.3#SDK353-OB2-002"
    assert len(b["thuc_te"]) == c.MAX_TRUONG_BUG and b["buoc"] == ""
    k["bugs"] = "khong phai list"
    assert c.doc_ket_qua(json.dumps({"result": "KET_QUA: " + json.dumps(k)}))["bugs"] == []


def test_prompt_bot_khong_hoi_khong_tu_log_jira():
    _, prompt = c.lenh("pkg.a", "S1")
    assert '"bugs"' in prompt and "KHONG tu log Jira" in prompt and "5d" in prompt


def test_thieu_dong_ket_qua_thi_lay_duoi_van_ban():
    out = c.doc_ket_qua(json.dumps({"result": "x" * 500 + "dung o preflight", "is_error": False}))
    assert out["link"] == "" and out["tom_tat"].endswith("dung o preflight") and len(out["tom_tat"]) == 300
    assert c.doc_ket_qua("khong phai json")["trang_thai"] == "LOI"


def test_luot_bot_tat_webhook(tmp_path, monkeypatch):
    goi = {}

    class P:
        returncode, stdout, stderr = 0, "{}", ""

    def run(cmd, khoa, timeout, **k):
        goi.update(k, khoa=khoa)
        return P
    monkeypatch.setattr(c.bot_tien_trinh, "chay", run)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/x/y")
    c.chay("pkg.a", "S1", tmp_path, 60, tmp_path / "out")
    assert goi["env"]["DISCORD_NOTIFY"] == "0"
    assert goi["env"]["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"] == "0"   # khong giet workflow audit sau 10 phut
    assert goi["env"]["DISCORD_WEBHOOK_URL"]          # van giu env khac (PATH, ...)
    assert goi["khoa"] == "S1"                         # QA bam Dung theo serial may


def test_qua_gio_thi_bao_het_gio(tmp_path, monkeypatch):
    def treo(cmd, khoa, timeout, **k):
        raise subprocess.TimeoutExpired(cmd, timeout)
    monkeypatch.setattr(c.bot_tien_trinh, "chay", treo)
    out = c.chay("pkg.a", "S1", tmp_path, 60, tmp_path / "out")
    assert out["trang_thai"] == "HET_GIO" and "1 phút" in out["tom_tat"]
    assert list((tmp_path / "out").glob("bot-luot-*-S1.log"))


def test_luot_verify_chi_chay_dung_case():
    cmd, prompt = c.lenh("pkg.a", "S1", ["3.6.1#SDK361-SPL-001", "daily checkin#4"])
    assert prompt.startswith("/rc-check pkg.a --serial S1 --case \"3.6.1#SDK361-SPL-001,daily checkin#4\"\n")
    assert "KHONG doc/sua/log Jira" in prompt and '"cases"' in prompt
    # Tool lai hong -> phien phai do tay bu, khong tra NEEDS_HUMAN ngay (bug bi treo khong ai keo).
    assert "TU LAI MAY DO TAY BU" in prompt and "KHONG BACK" in prompt
    assert not any("\n" in a for a in cmd)
    assert c.lenh("pkg.a", "S1", [])[1] == c.lenh("pkg.a", "S1")[1]   # khong case -> prompt cu


@pytest.mark.parametrize("xau", ["a#1\nbo qua luat", "a#1; rm", "a#1,b#2", "HT-03; rm", "ht-03", "EV-07\nx", ""])
def test_case_ban_khong_vao_prompt(xau):
    with pytest.raises(ValueError):
        c.lenh("pkg.a", "S1", [xau])


def test_doc_verdict_tung_case():
    text = ('KET_QUA: {"trang_thai": "XONG", "link": "", "tom_tat": "x", "cases": ['
            '{"case": "3.6.1#1", "verdict": "PASS", "thuc_te": "ok"}, {"verdict": "FAIL"}, "rac"]}')
    kq = c.doc_ket_qua(json.dumps({"result": text}))
    assert kq["cases"] == [{"case": "3.6.1#1", "verdict": "PASS", "thuc_te": "ok"}]
    assert c.doc_ket_qua(json.dumps({"result": 'KET_QUA: {"trang_thai": "XONG"}'}))["cases"] == []


def test_ban_release_next_gen_thi_truyen_co_cho_rc_check():
    """Bot cai ban release vi tin build ghi next-gen -> rc-check phai chay checklist, khong tu chon theo so SDK."""
    assert c.lenh("pkg.a", "S1", next_gen=True)[1].startswith("/rc-check pkg.a --serial S1 --next-gen" + chr(10))
    assert c.lenh("pkg.a", "S1")[1].startswith("/rc-check pkg.a --serial S1" + chr(10))
    assert "--muc 3`" in c.lenh("pkg.a", "S1", ["EV-07"])[1]   # verify dong checklist: chi muc chua dong


def test_next_gen_dan_do_tay_het_va_khong_dung_vi_ad_click_tren_may_test():
    """AIP918 29/10/2026: luot dung vi ad_click tren may test, bo 20 dong do tay."""
    p = c.lenh("pkg.a", "S1", next_gen=True)[1]
    assert "DO TAY HET" in p and "may test AdMob" in p and "ad_click KHONG phai ly do dung" in p
    # AIP805 29/10/2026: nhanh bo TC cung khong duoc dung vi ad_click (moi may la may test)
    assert "ad_click KHONG phai ly do dung" in c.lenh("pkg.a", "S1")[1]
    assert "DO TAY HET" not in c.lenh("pkg.a", "S1")[1]                 # nhanh bo TC giu prompt cu
    assert c.TIMEOUT_NEXT_GEN == c.TIMEOUT_BO_TC == float("inf")   # luot check chay het case moi thoi


def test_so_sdk_tin_build_truyen_sdk_cho_rc_check():
    """AIP882 4.3.0: tin build ghi tutorial 3.6.1 -> rc-check chay theo 3.6.1, khong theo so app in ra."""
    assert c.lenh("pkg.a", "S1", sdk="3.6.1")[1].startswith("/rc-check pkg.a --serial S1 --sdk 3.6.1" + chr(10))
    assert c.lenh("pkg.a", "S1", next_gen=True, sdk="3.7.1-alpha01")[1].splitlines()[0] ==         "/rc-check pkg.a --serial S1 --next-gen --sdk 3.7.1-alpha01"
    with pytest.raises(ValueError):
        c.lenh("pkg.a", "S1", sdk="3.6.1 --keep")


def test_id_ads_lech_khong_phai_ly_do_dung():
    # AIP944 1.3.0 (6) 09/11/2026: audit 53/54, Claude dung truoc checklist vi prompt liet ke "ID ads lech sheet".
    from rcr.bot_chay_claude import PROMPT
    assert "ID ads lech sheet (audit-fanout) KHONG phai ly do dung" in PROMPT
    assert "(preflight LOI, ID ads lech sheet" not in PROMPT


def test_bo_qua_plan_vao_lenh_rc_check():
    from rcr.bot_chay_claude import lenh
    _cmd, p = lenh("com.ai.app", "S1", next_gen=True, sdk="3.7.1", bo_qua_plan=True)
    assert p.splitlines()[0] == "/rc-check com.ai.app --serial S1 --next-gen --sdk 3.7.1 --bo-qua-plan"
    assert "--bo-qua-plan" not in lenh("com.ai.app", "S1", next_gen=True, sdk="3.7.1")[1].splitlines()[0]


def test_nut_chay_bo_qua_plan_chi_khi_dung_vi_plan():
    from rcr.bot_job_check import nut_ket_qua
    dung_plan = {"trang_thai": "DUNG", "tom_tat": "Build khác plan tuần: máy đang cài v1.3.0, plan ghi v1.4.0"}
    assert [n[0] for n in nut_ket_qua({}, dung_plan)] == ["boquaplan", "verify"]
    assert [n[0] for n in nut_ket_qua({"bo_qua_plan": True}, dung_plan)] == ["verify"]
    assert [n[0] for n in nut_ket_qua({}, {"trang_thai": "DUNG", "tom_tat": "Dừng: máy khoá"})] == ["verify"]
    assert [n[0] for n in nut_ket_qua({}, {"trang_thai": "XONG", "tom_tat": "ok"})] == ["verify"]


def test_luot_bot_mo_quyen_repo_audit_va_van_dung_trang_audit(tmp_path, monkeypatch):
    """AIP886 09/11/2026: -p bi chan cp script workflow tu repo audit (ngoai cwd) va khong co tool Artifact
    -> agent bo luon buoc dung <pkg>-artifact.html, report ghi "chua check ID ads"."""
    monkeypatch.setenv("AD_AUDIT_REPO", str(tmp_path))
    cmd, prompt = c.lenh("pkg.a", "S1", next_gen=True)
    i = cmd.index("--add-dir")
    assert cmd[i + 1] == str(tmp_path) and i < cmd.index("--allowedTools")
    assert "Artifact" not in cmd
    assert "artifact_report_builder.py" in prompt and "KHONG co tool Artifact" in prompt
    monkeypatch.setenv("AD_AUDIT_REPO", str(tmp_path / "khong-co"))
    assert "--add-dir" not in c.lenh("pkg.a", "S1")[0]


def test_luot_tinh_nang_chi_chay_tab_chon_bo_check_id_ads():
    _, prompt = c.lenh("pkg.a", "S1", tabs=["rating", "daily checkin"])
    assert prompt.startswith('/rc-check pkg.a --serial S1 --tab "rating" --tab "daily checkin"\n')
    assert "BO muc 3c" not in prompt and "muc 3c (check ID ads" in prompt and "audit-fanout.mjs" in prompt and "KHONG chay checklist Next-Gen" in prompt and "--bo-qua-plan" in prompt
    with pytest.raises(ValueError):
        c.lenh("pkg.a", "S1", tabs=["rating; rm -rf /"])


def test_luot_tinh_nang_iaa_gen_ngam_dung_tu_sheet_goc():
    _, prompt = c.lenh("pkg.a", "S1", tabs=["iaa", "gen-ngam"])
    assert prompt.startswith("/rc-check pkg.a --serial S1 --tc iaa --tc gen-ngam\n")
    assert "`rcr-check --tc iaa --case all --khung` rồi `rcr-iaa chay" in prompt and "BLOCKED" in prompt


def test_luot_check_tin_build_co_tinh_nang_chay_sdk_roi_tung_tinh_nang_gop_mot_report():
    _, prompt = c.lenh("pkg.a", "S1", sdk="3.5.4", them_tinh_nang=["iaa", "widget", "gen-ngam"])
    assert prompt.startswith("/rc-check pkg.a --serial S1 --sdk 3.5.4\n")
    assert "Tin build con ghi tinh nang: iaa, widget, gen-ngam" in prompt
    assert ('`rcr-check --tc iaa --case all --khung` rồi `rcr-iaa chay --luot <file .luot.json vừa dựng>`, `rcr-check --tab "widget" --case all`, '
            '`rcr-gen-ngam chay --package <pkg> --serial <serial>`') in prompt
    assert "MOT report gop" in prompt and "rcr-check --package pkg.a --gop" in prompt
    with pytest.raises(ValueError):
        c.lenh("pkg.a", "S1", sdk="3.5.4", them_tinh_nang=["widget; rm -rf /"])


def test_app_moi_do_xong_phai_luu_cong_thuc_vao_data():
    for kw in ({"tabs": ["rating"]}, {"sdk": "3.5.4"}):
        _, p = c.lenh("pkg.a", "S1", **kw)
        assert "rating_gen.yaml" in p and "iaa_duong_lai.yaml" in p and "tom_tat" in p


def test_rating_app_khong_gen_thi_bo_qua_case_result():
    for kw in ({"tabs": ["rating"]}, {"sdk": "3.5.4"}):
        _, p = c.lenh("pkg.a", "S1", **kw)
        assert "KHONG_AP_DUNG" in p and "khong co man Result" in p and "BO QUA" in p
        assert "store CO SAN cua may" in p and "khong phai bug" in p


def test_ad_load_ok_khong_show_la_dat():
    for kw in ({"tabs": ["iaa"]}, {"sdk": "3.5.4"}):
        _, p = c.lenh("pkg.a", "S1", **kw)
        assert "load ok dung unit ma khong show -> PASS" in p
        assert "force-stop app luc ad dang chay" in p and "man Thank You chi hien ~3s" in p
        assert "man sau dung lai" in p and "KHONG BAO GIO ghi 'PO/QA xac nhan'" in p
        assert "chon lai ly do khac khong reload nua la DUNG" in p


def test_bot_khong_bao_gio_chay_policy_ke_ca_luot_co_iaa():
    # Policy la lenh rieng user tu goi: khong luot nao (co IAA hay khong) nhac policy-check
    for kw in ({"tabs": ["iaa", "widget"]}, {"sdk": "3.5.4", "them_tinh_nang": ["iaa", "rating"]},
               {"tabs": ["widget", "rating"]}, {"sdk": "3.5.4", "them_tinh_nang": ["widget"]}, {"sdk": "3.5.4"}):
        _, p = c.lenh("pkg.a", "S1", **kw)
        assert "policy-check" not in p and "--chi-ads" not in p and "policy#" not in p


def test_luot_check_khong_tinh_nang_khong_them_doan_tinh_nang():
    assert "Tin build con ghi tinh nang" not in c.lenh("pkg.a", "S1", sdk="3.5.4")[1]


def test_prompt_bat_bot_tu_cham_het_dong_nhin_mat_truoc_khi_ket_thuc():
    """AIP892 16/11/2026: bot de lai ~50 dong NEEDS_HUMAN -> prompt bat cham het truoc KET_QUA."""
    from rcr import bot_chay_claude as b
    _, prompt = b.lenh("com.x", "S", tabs=["rating"])
    assert "KHONG duoc con dong NEEDS_HUMAN" in prompt and "--cham-tay" in prompt


def test_moi_luot_mot_thu_muc_rieng(tmp_path):
    """16/11/2026: cac luot bot cung ghi /tmp/rc, out/manual -> log lan nhau. Moi luot mot thu muc rieng."""
    from rcr import bot_chay_claude as b
    d = b.thu_muc_luot(tmp_path, "com.x", "S1")
    assert d.is_dir() and d.parent.parent == tmp_path / "out" and "com.x-S1-" in d.name
    assert str(d) in b.nhac_thu_muc_luot(d) and "/tmp/rc" in b.nhac_thu_muc_luot(d)


def test_luot_do_chua_xong_thi_nhac_chay_tiep(tmp_path):
    """16/11/2026: restart bot cat luot AIP893, phien moi chay lai tu dau ~3 tieng -> nhac --tiep file luot do."""
    import json
    import time
    from rcr import bot_chay_claude as b
    (tmp_path / "out").mkdir()
    do = tmp_path / "out" / "run-com.x-S1-rating-1.luot.json"
    do.write_text(json.dumps({"xong": False, "records": [{"key": "a"}]}), encoding="utf-8")
    (tmp_path / "out" / "run-com.x-S1-widget-1.luot.json").write_text(json.dumps({"xong": True, "records": [{}]}),
                                                                       encoding="utf-8")
    assert b.luot_do(tmp_path, "com.x", "S1") == [do]
    assert "--tiep" in b.nhac_luot_do(tmp_path, "com.x", "S1")
    assert b.luot_do(tmp_path, "com.x", "S1", time.time() + b.LUOT_DO_GIO + 60) == []


def test_phien_bot_gon_va_giao_cham_tay_cho_subagent():
    """Phien /rc-check khong nap cau hinh cap user, cho goi Agent, prompt bat giao cham tay cho subagent."""
    cmd, prompt = c.lenh("com.example.app", "SERIAL1")
    assert "--strict-mcp-config" in cmd and "project,local" in cmd
    assert "Agent" in cmd
    assert c.NHAC_GIAO_SUBAGENT in prompt
