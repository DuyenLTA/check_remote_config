"""Tab TC "gen ngam": mo man tao anh / video bang BUOC LAI khai trong cong thuc app (`tao_buoc`), cho app KHONG co tab
tao anh / video + the style (khuon chung cua `gen_ngam_tao`).

AIP872 AI Photo Beauty Gallery 2.0.0 (Pixel 7 Android 15, 08/12/2026): app Compose, Home "AI Studio" chi co the tinh
"Image to Image Generate" / "Image to Video" -> "Tap to Upload" (photopicker he thong) -> o prompt -> "Generate" ->
sheet "Watch Ads (0/N)". Thanh duoi khong co tab tao anh / video -> `vao_tab("tab_anh")` luon hut.

Cong thuc (`data/gen_ngam_cong_thuc.yaml`, muc app):
  tao_buoc:
    anh:   {ten: <ten ghi vao so do>, buoc: [<buoc lai iaa_lai.buoc>..., <buoc CUOI = bam nut tao>]}
    video: {...}
Buoc cuoi PHAI la buoc bam nut tao: gio may ngay truoc buoc do = moc `t_confirm` (nhu luc bam Confirm / Done).
Sheet xem reward ad sau nut tao do `gen_ngam_tao.xem_1_ads` lo, KHONG khai trong `buoc`.
"""

from __future__ import annotations

from . import gen_ngam_may as may


def co_buoc(ct: dict, loai: str) -> bool:
    """App khai `tao_buoc.<loai>.buoc` (anh / video) -> tao bang buoc lai thay vi tab + the style."""
    return bool(((ct.get("tao_buoc") or {}).get(loai) or {}).get("buoc"))


async def bat_dau(client, serial, package, ct, loai: str, vao_tab) -> dict:
    """Ve Home, lai cac buoc toi nut tao roi bam. {t_confirm, style} hoac {loi, style}.
    `vao_tab(...)` = ham ve tab cua gen_ngam_tao (truyen vao de tranh import vong)."""
    from . import iaa_lai
    cf = ct["tao_buoc"][loai]
    ten = str(cf.get("ten") or ("tạo ảnh" if loai == "anh" else "tạo video"))
    await vao_tab(client, serial, package, ct, "tab_home")
    cac_buoc = list(cf["buoc"])
    log: list[str] = []
    for b in cac_buoc[:-1]:
        if not await iaa_lai.buoc(client, serial, package, b, log):
            return {"loi": f"không mở được màn {ten}: {'; '.join(log[-2:]) or b}", "style": ten}
    t = await may.gio(client, serial)
    if not await iaa_lai.buoc(client, serial, package, cac_buoc[-1], log):
        return {"loi": f"màn {ten} không bấm được nút tạo: {'; '.join(log[-2:]) or cac_buoc[-1]}", "style": ten}
    return {"t_confirm": t, "style": ten}
