"""Luc publish: tach trang audit nhung srcdoc ra audit.html, report nap bang src (trinh xem artifact khong chay srcdoc)."""

from __future__ import annotations

from pathlib import Path

from rcr import audit_tom_tat as at, bot_cho_publish, report_tach_tab_audit as tach, sdk_nextgen_report

FIX = Path(__file__).parent / "fixtures" / "audit-artifact-aisong.html"
PKG = "aisong.generator.creatsong.music"


def _report(tmp_path, monkeypatch, co_audit: bool) -> Path:
    out = tmp_path / "out"
    out.mkdir()
    (out / f"{PKG}-artifact.html").write_text(FIX.read_text("utf-8"), "utf-8")
    monkeypatch.setattr(at, "thu_muc_out", lambda: out)
    audit = at.tim(PKG, out=out) if co_audit else None
    f = tmp_path / "report.html"
    f.write_text(sdk_nextgen_report.render({"meta": {"package": PKG, "muc": [], "audit": audit}, "ket_qua": []}), "utf-8")
    return f


def test_tach_audit_ra_file_rieng_va_nap_bang_src(tmp_path, monkeypatch):
    files = tach.tach(_report(tmp_path, monkeypatch, True), tmp_path / "pub")
    index, trang = (f.read_text("utf-8") for f in files)
    assert [f.name for f in files] == ["index.html", "audit.html"]
    assert "srcdoc=" not in index and 'src="audit.html"' in index and 'class="rt-bar"' in index
    assert trang == FIX.read_text("utf-8")                      # trang audit nguyen ven, khong con escape
    assert 'class="rt-bar"' not in trang                        # khong long lai report


def test_report_khong_co_audit_chi_publish_index(tmp_path, monkeypatch):
    f = _report(tmp_path, monkeypatch, False)
    files = tach.tach(f, tmp_path / "pub")
    assert [x.name for x in files] == ["index.html"] and files[0].read_text("utf-8") == f.read_text("utf-8")


def test_cli_tach_in_duong_dan_file(tmp_path, monkeypatch, capsys):
    f = _report(tmp_path, monkeypatch, True)
    assert bot_cho_publish.main(["tach", str(f), str(tmp_path / "pub")]) == 0
    assert [Path(x).name for x in capsys.readouterr().out.split()] == ["index.html", "audit.html"]
