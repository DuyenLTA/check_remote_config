"""Chia danh sach case cua mot luot thanh cac don vi: 1 case doc lap HOAC ca chuoi "Tiep noi" (chay nguyen khoi tren 1 may)."""

from __future__ import annotations

import re

from . import act_cau_fo, act_compound, act_resolver, net_ctl, run_batch, tc_select


def chia(case_keys: list[str], runnable: dict) -> list[list[str]]:
    """Moi don vi = cac case cung chuoi (theo thu tu goc trong `case_keys`), thu tu don vi = theo case dau tien cua no.
    Case thieu dau chuoi trong danh sach -> chuoi bat dau tu case co mat dau tien; case go sai giu nguyen thanh
    don vi rieng de vong chay bao loi nhu cu."""
    keys: list[str] = []
    for wanted in case_keys:
        try:
            key = tc_select.pick(runnable, wanted)
        except Exception:       # noqa: BLE001 - go sai: de vong chay bao loi, khong duoc lam hong viec chia
            key = wanted
        if key not in keys:
            keys.append(key)
    co_mat = set(keys)

    def goc(key: str) -> str:
        # Di nguoc theo case truoc truc tiep trong chuoi toi khi het case co mat trong danh sach.
        if key not in runnable:
            return key
        duong = run_batch.duong_chuoi(key, runnable)
        truoc = duong[-2] if len(duong) > 1 else None
        return goc(truoc) if truoc in co_mat else key

    nhom: dict[str, list[str]] = {}
    for key in keys:
        nhom.setdefault(goc(key), []).append(key)
    return list(nhom.values())


_RESUME_RES = (act_compound.HOME_RE, act_compound.MO_LAI_RE, act_compound.KILL_RE,
               act_resolver.LAUNCH_RE, act_cau_fo.MO_LAI_TU_RE)


def can_giu_rc_ca_case(chosen: dict) -> bool:
    """Case an/mo lai/kill/mo app lai/chay runtime/tat mang truoc khi mo: app lay lai RC giua case, nen RC cua may khac
    chen vao la lam sai ket qua -> phai giu khoa RC ca case. Thua con hon sot: sai chi cham, khong sai ket qua."""
    if chosen.get("runtime"):
        return True
    steps = tuple(chosen.get("actions") or ())
    precondition = chosen.get("precondition") or ""
    if net_ctl.tat_truoc_khi_mo(precondition, steps):
        return True
    # "Mo app." o DAU Action la lan mo dau (tool da mo san, buoc nay noop) - khong phai mo lai. Do 14/12/2026: TC 3.7.3
    # moi case CFG bat dau bang "Mo app." -> ca 14 case bi giu khoa ca case, hai may chay lan luot, khong nhanh hon.
    i = 0
    while (i < len(steps) and act_resolver.LAUNCH_RE.search(steps[i] or "")
           and not re.search(r"\bl(?:ại|ai)\b", steps[i] or "", re.I)):
        i += 1
    cac_dong = list(steps[i:]) + [d for d in re.split(r"[\r\n]+", precondition) if d.strip()]
    return any(r.search(d or "") for d in cac_dong for r in _RESUME_RES)
