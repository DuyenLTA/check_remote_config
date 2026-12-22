"""Dong bo ORDER cua dev -> plan tuan cua QA tren Discord: lenh /update-plan + vong tu dong moi gio (bot chinh).

User chot 15/12/2026. Vong tu dong chi chay o bot chinh; co thay doi thi dang DUNG MOT dong o qa-auto, khong co thi im,
loi chi ghi log. /update-plan chay ngay va tra loi rieng (ephemeral) cho nguoi go. Logic o `plan_order_dong_bo`.
"""

from __future__ import annotations

import asyncio
import logging

import discord

from . import plan_order_dong_bo as dbo, plan_tuan, plan_tuan_ghi

log = logging.getLogger("rcr-bot")
CHU_KY = 3600
MAX_LIET_KE = 8
_khoa = asyncio.Lock()      # lenh tay va vong gio khong ghi sheet cung luc


GIOI_HAN = 1900     # Discord cat o 2000 ky tu


def _ds(muc: list[str]) -> str:
    return ", ".join(muc[:MAX_LIET_KE]) + (f" … (+{len(muc) - MAX_LIET_KE})" if len(muc) > MAX_LIET_KE else "")


def chi_tiet(kh: dict, dry: bool = False) -> str:
    """Liet ke TUNG dong: sua o nao (dong may, cot nao), them dong nao (chen o dong may), khong xoa gi."""
    dau = "sẽ" if dry else "đã"
    out = [f"📋 Plan `{kh['tab']}` {dau} cập nhật theo order `{kh['tab_order']}`:"]
    if kh["sua"]:
        out.append(f"✏️ **Sửa {len(kh['sua'])} dòng** (dòng đã có trong plan, chỉ đổi ô):")
        out += [f"• dòng {s['dong']}: {s['ma']} {s['version']} — {', '.join(s['truong'])}" for s in kh["sua"]]
    if kh["them"]:
        them = kh["them"]
        out.append(f"➕ **Thêm {len(them['dong'])} dòng** (chèn mới từ dòng {them['dong'][0]['hang']}, sau {them['ma_sau'] or 'dòng ' + str(them['sau_dong'])}):")
        out += [f"• dòng {d['hang']}: {d['ma']} {d['version']}" for d in them["dong"]]
    out.append("🗑 **Xoá: không dòng nào** (bot không bao giờ xoá dòng plan).")
    if kh["chi_plan"]:
        out.append(f"⚠️ Plan có, order không có (giữ nguyên): {', '.join(kh['chi_plan'])}.")
    txt = "\n".join(out)
    return txt if len(txt) <= GIOI_HAN else txt[:GIOI_HAN].rsplit("\n", 1)[0] + "\n… (còn nữa, chạy /update-plan để xem đủ)"


def tom_tat(kh: dict, dry: bool = False) -> str:
    """Tra loi cua /update-plan (dry: ke hoach chua ghi)."""
    if kh["lydo"]:
        return f"Không đồng bộ: {kh['lydo']}."
    if dbo.tom_tat_viec(kh):
        return chi_tiet(kh, dry)
    dong = [f"Plan `{kh['tab']}` đã khớp order `{kh['tab_order']}`."]
    if kh["chi_plan"]:
        dong.append(f"Plan có, order không có (không xoá): {_ds(kh['chi_plan'])}.")
    return "\n".join(dong)


def dong_qa_auto(kh: dict) -> str:
    """Tin o qa-auto khi vong gio co sua / them: liet ke tung dong."""
    return chi_tiet(kh)


async def chay(bot) -> dict:
    async with _khoa:
        return await asyncio.to_thread(dbo.dong_bo, bot.out)


async def lenh_update_plan(bot, it: discord.Interaction) -> None:
    if not bot._duoc_duyet(it.user):
        await it.response.send_message("Chỉ QA được duyệt mới dùng được /update-plan.", ephemeral=True)
        return
    await it.response.defer(ephemeral=True, thinking=True)
    try:
        kq = tom_tat(await chay(bot))
    except Exception as exc:                 # noqa: BLE001 - loi sheet / Claude tra ve cho nguoi go
        log.exception("/update-plan loi")
        kq = f"⛔ Lỗi: {exc}"
    await it.followup.send(kq[:2000], ephemeral=True)


def dang_ky(bot) -> None:
    @bot.tree.command(name="update-plan", description="Chép các dòng Android của sheet order (dev) vào plan tuần của QA")
    async def update_plan(it: discord.Interaction):
        await lenh_update_plan(bot, it)


async def vong_lap(bot) -> None:
    """Moi CHU_KY giay dong bo; chi bot chinh. Cong tat RC_PLAN_TUAN_GHI=0 / chua cau hinh plan -> bo qua luot."""
    if getattr(bot, "vai_tro", "chinh") == "phu":
        return
    await bot.wait_until_ready()
    while not bot.is_closed():
        if plan_tuan_ghi.bat():
            try:
                kh = await chay(bot)
                if kh["co_viec"]:
                    kenh = await bot._kenh_qa()
                    await kenh.send(dong_qa_auto(kh))
                    log.info("dong bo plan theo order: %s", dbo.tom_tat_viec(kh))
            except Exception as exc:          # noqa: BLE001 - sheet / Claude / Discord loi khong duoc giet vong lap
                log.warning("dong bo plan theo order loi: %s", exc)
        await asyncio.sleep(CHU_KY)
