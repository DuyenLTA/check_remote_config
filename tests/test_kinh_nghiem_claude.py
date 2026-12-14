"""Test kinh_nghiem_claude: kiem dau ra Claude bang code + chot an toan lenh. Khong goi Claude that."""

import json
import subprocess
from types import SimpleNamespace

from rcr import kinh_nghiem_claude as kn

MAU = [
    {"id": "M01", "loai": "can_nguoi", "khoa": "khong thay nut", "so_lan": 3, "so_luot": 2,
     "vi_du": [{"ma": "AIP1", "version": "1.0", "case": "C1", "tab": "T", "trich": "x"}]},
    {"id": "M02", "loai": "loi_tool", "khoa": "timeout", "so_lan": 2, "so_luot": 2,
     "vi_du": [{"ma": "AIP2", "version": "1.1", "case": "C2", "tab": "", "trich": "y"}]},
]


def _repo(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x", encoding="utf-8")
    return tmp_path


def _dx(**kw):
    d = {"van_de": "loi lap", "bang_chung": ["M01"], "de_xuat_sua": "sua a.py + test", "loai": "luat_cham",
         "file_lien_quan": ["src/a.py"]}
    d.update(kw)
    return d


def _stdout(ds, raw=None):
    chu = "phan tich...\nDE_XUAT: " + (raw if raw is not None else json.dumps(ds, ensure_ascii=False))
    return json.dumps({"result": chu, "is_error": False})


def test_hop_le_do_code_gan_id_vi_du_dau_van_tay(tmp_path):
    ds = kn.doc_de_xuat(_stdout([_dx(bang_chung=["M01", "M02", "M01"], vi_du=[{"ma": "BIA"}])]), MAU, _repo(tmp_path))
    assert len(ds) == 1
    d = ds[0]
    assert d["id"].startswith("KN") and d["id"].endswith("-1")
    assert d["bang_chung"] == ["M01", "M02"]
    assert [v["ma"] for v in d["vi_du"]] == ["AIP1", "AIP2"]          # lay tu mau, khong tu Claude
    assert d["dau_van_tay"] == "luat_cham|can_nguoi:khong thay nut|loi_tool:timeout"


def test_id_mau_khong_co_bi_bo(tmp_path):
    assert kn.doc_de_xuat(_stdout([_dx(bang_chung=["M99"]), _dx(bang_chung=[])]), MAU, _repo(tmp_path)) == []


def test_loai_la_bi_bo(tmp_path):
    assert kn.doc_de_xuat(_stdout([_dx(loai="tu_sua_code")]), MAU, _repo(tmp_path)) == []


def test_file_ngoai_repo_hoac_khong_ton_tai_bi_bo(tmp_path):
    repo = _repo(tmp_path / "repo") if (tmp_path / "repo").mkdir() is None else None
    (tmp_path / "ngoai.txt").write_text("s", encoding="utf-8")
    for f in ["../../etc/passwd", "../ngoai.txt", "src/khong-co.py", str(tmp_path / "ngoai.txt"), "src", 5, "a\0b"]:
        assert kn.doc_de_xuat(_stdout([_dx(file_lien_quan=[f])]), MAU, repo) == [], f


def test_cat_8_de_xuat_va_cat_truong(tmp_path):
    ds = kn.doc_de_xuat(_stdout([_dx(van_de="v" * 999, de_xuat_sua="s" * 5000) for _ in range(12)]), MAU, _repo(tmp_path))
    assert len(ds) == 8
    assert [d["id"][-1] for d in ds] == list("12345678")
    assert len(ds[0]["van_de"]) == kn.CAT_VAN_DE and len(ds[0]["de_xuat_sua"]) == kn.CAT_DE_XUAT_SUA


def test_thieu_dong_hoac_json_hong_la_rong_khong_nem_loi(tmp_path):
    repo = _repo(tmp_path)
    assert kn.doc_de_xuat(json.dumps({"result": "khong co dong nao"}), MAU, repo) == []
    assert kn.doc_de_xuat(_stdout([], raw="[{hong"), MAU, repo) == []
    assert kn.doc_de_xuat(_stdout([], raw='{"a": 1}'), MAU, repo) == []
    assert kn.doc_de_xuat("khong phai json", MAU, repo) == []
    assert kn.doc_de_xuat(_stdout(["chuoi", 5, None]), MAU, repo) == []


def _chay_gia(monkeypatch, p=None, exc=None):
    goi = []

    def run(cmd, **kw):
        goi.append((cmd, kw))
        if exc:
            raise exc
        return p
    monkeypatch.setattr(kn.subprocess, "run", run)
    return goi


def test_soat_khong_mau_khong_goi_claude(tmp_path, monkeypatch):
    goi = _chay_gia(monkeypatch, exc=AssertionError("khong duoc goi"))
    assert kn.soat([], tmp_path, tmp_path / "out", []) == {"de_xuat": [], "loi": ""}
    assert goi == []


def test_soat_timeout_co_loi(tmp_path, monkeypatch):
    _chay_gia(monkeypatch, exc=subprocess.TimeoutExpired("claude", 1))
    r = kn.soat(MAU, tmp_path, tmp_path / "out", [])
    assert r["de_xuat"] == [] and "phút" in r["loi"]


def test_soat_khong_co_claude_co_loi(tmp_path, monkeypatch):
    _chay_gia(monkeypatch, exc=FileNotFoundError("claude"))
    assert "FileNotFoundError" in kn.soat(MAU, tmp_path, tmp_path / "out", [])["loi"]


def test_soat_dinh_dang_hong_khong_nem_loi_va_ghi_log(tmp_path, monkeypatch):
    p = SimpleNamespace(returncode=0, stdout=json.dumps({"result": "xin chao"}), stderr="")
    _chay_gia(monkeypatch, p)
    r = kn.soat(MAU, tmp_path, tmp_path / "out", [])
    assert r["de_xuat"] == [] and "định dạng" in r["loi"]
    assert list((tmp_path / "out" / "kinh-nghiem").glob("claude-*.log"))


def test_soat_thanh_cong_che_bi_mat_va_log(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    bi_mat = "TOKEN-RAT-BI-MAT-123"
    p = SimpleNamespace(returncode=0, stderr="", stdout=_stdout([_dx(de_xuat_sua=f"dung {bi_mat} de sua")]))
    goi = _chay_gia(monkeypatch, p)
    r = kn.soat(MAU, repo, tmp_path / "out", [bi_mat])
    assert r["loi"] == "" and len(r["de_xuat"]) == 1
    assert bi_mat not in r["de_xuat"][0]["de_xuat_sua"]
    log = next((tmp_path / "out" / "kinh-nghiem").glob("claude-*.log")).read_text(encoding="utf-8")
    assert bi_mat not in log
    assert goi[0][1]["cwd"] == repo and "MAU LAP" in goi[0][1]["input"]


def test_lenh_chi_3_tool_doc_khong_mcp():
    c = kn.lenh()
    tools = c[c.index("--allowedTools") + 1:]
    assert tools == ["Read(./**)", "Glob(./**)", "Grep(./**)"]
    assert not any(t in " ".join(tools) for t in ("Edit", "Write", "Bash", "MultiEdit"))
    cam = c[c.index("--disallowedTools") + 1:c.index("--allowedTools")]
    assert set(cam) == {"Bash", "Edit", "Write", "NotebookEdit", "WebFetch", "WebSearch", "Task"}
    assert c[c.index("--permission-mode") + 1] == "default"
    assert "--strict-mcp-config" in c and c[c.index("--max-turns") + 1] == "40"


def test_prompt_chi_dung_mau_va_noi_dung_la_du_lieu():
    mau = [{"id": "M01", "loai": "x", "khoa": "ABC-KHOA", "vi_du": []}]
    p = kn.dung_prompt(mau)
    assert "ABC-KHOA" in p and "{mau}" not in p and "DU LIEU" in p
    assert kn.dung_prompt([]).count("\n===") == 2
    import inspect
    assert list(inspect.signature(kn.dung_prompt).parameters) == ["mau"]
