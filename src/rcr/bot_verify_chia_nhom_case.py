"""Luot verify chay HET cac nhom case (TC, checklist Next-Gen, sub, IAA, ID ads) trong mot lan bam, moi nhom mot
lan goi Claude (prompt / timeout / doi RC rieng), roi gop ket qua thanh mot `kq` cho buoc doi trang thai Jira.

Truoc 21/12/2026 moi luot chi chay nhom dong nhat, nhom kia bo "bam Verify bug Jira sau" (AIP872 2.1.0 (21): IAA-09-01
bi bo vi luot chay 4 bug checklist) - user chot: mot luot chay het.
"""

from __future__ import annotations

from . import bot_verify_jira as v

THU_TU = ("tc", "checklist", "sub", "iaa", "id_ads")
TEN = {"tc": "TC", "checklist": "checklist Next-Gen", "sub": "sub", "iaa": "IAA", "id_ads": "ID ads"}


def chia(verify: list[dict]) -> list[tuple[str, list[dict]]]:
    """[(loai nhom, bug cua nhom)] theo THU_TU; bug `phan_loai` da loc nen moi bug deu co loai."""
    nhom: dict[str, list[dict]] = {}
    for u in verify:
        nhom.setdefault(v.loai_case(u["case"]), []).append(u)
    return [(lo, nhom[lo]) for lo in THU_TU if lo in nhom]


def _mot_lan_moi_case(ds) -> list[dict]:
    """Hai nhom cung danh gia vung anh huong co the chay lai cung mot case -> giu ban dau, khong nhan doi bug / dong."""
    ra, da = [], set()
    for x in ds:
        k = x.get("case") if isinstance(x, dict) else None
        if k and k in da:
            continue
        da.add(k)
        ra.append(x)
    return ra


def gop(cac: list[tuple[str, list[dict], dict]]) -> dict:
    """[(loai, bug, kq cua nhom)] -> mot kq. Nhom XONG gop `cases`; nhom dung / het gio / loi ghi ly do vao
    `loi_nhom` {case: ly do} de bug cua nhom do giu nguyen trang thai, bug nhom khac van ket luan binh thuong."""
    if len(cac) == 1:
        return cac[0][2]
    xong = [kq.get("trang_thai") == "XONG" for _, _, kq in cac]
    ra: dict = {"trang_thai": "XONG" if any(xong) else cac[0][2].get("trang_thai", "LOI"),
                "tom_tat": " · ".join(f"{TEN[lo]}: {kq.get('tom_tat') or kq.get('trang_thai', '?')}"
                                      for lo, _, kq in cac),
                "cases": [c for (_, _, kq), ok in zip(cac, xong) if ok for c in kq.get("cases") or []],
                "bugs": _mot_lan_moi_case(b for _, _, kq in cac for b in kq.get("bugs") or []),
                "anh_huong": _mot_lan_moi_case(a for _, _, kq in cac for a in kq.get("anh_huong") or []),
                "dong_chua_xep": [d for _, _, kq in cac for d in kq.get("dong_chua_xep") or []],
                "links": [kq["link"] for _, _, kq in cac if kq.get("link")],
                "loi_nhom": {u["case"]: f"nhóm {TEN[lo]} {kq.get('trang_thai', '?')}: {kq.get('tom_tat', '')}"
                             for (lo, us, kq), ok in zip(cac, xong) if not ok for u in us}}
    ra["link"] = ra["links"][0] if ra["links"] else ""
    phut = [kq["phut"] for _, _, kq in cac if isinstance(kq.get("phut"), (int, float))]
    if phut:
        ra["phut"] = sum(phut)
    log = [kq["log"] for _, _, kq in cac if kq.get("log")]
    if log:
        ra["log"] = log[0]
    return ra
