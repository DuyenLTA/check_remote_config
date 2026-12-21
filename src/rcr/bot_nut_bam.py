"""Xu ly nut bam / menu cua bot chinh: Check (xep hang), Bo qua, Huy, Dung, Verify, tick bug + Log Jira.

Goi tu `BuildBot.on_interaction` (bot chinh; may phu bo qua nut bam). custom_id `rcr:<hanh_dong>:<msg_id>`
(bot_giao_dien). CHI chu bot (DISCORD_DUYET_USER_IDS) bam duoc; nguoi khac bam -> bot bao rieng chu bot
(user chot 30/11/2026). Lenh slash thi ai cung dung duoc.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import discord

from . import bot_cong_viec, bot_dung_luot, bot_hop_thu_bug, bot_job_verify, bot_kenh_project, bot_keo_sprint, bot_log_jira
from . import bot_jira_rest as jira_rest
from . import bot_tin_goc as tin_goc
from . import bot_jira_dinh_kem, bot_verify_jira
from . import bot_hoi_dap, bot_testvsl, build_ma_app, plan_tuan_fixing, tin_hieu_luot
from .bot_giao_dien import MENU_TOI_DA, NUT_HOI, NUT_HUY, XAM, nut

log = logging.getLogger("rcr-bot")


def _nhan_nut(it: discord.Interaction, hanh_dong: str) -> str:
    """Chu tren nut / menu nguoi do vua bam (khong tim thay thi tra ma hanh dong)."""
    cid = (it.data or {}).get("custom_id", "")
    for hang in getattr(it.message, "components", None) or []:
        for c in getattr(hang, "children", None) or []:
            if getattr(c, "custom_id", None) == cid:
                return getattr(c, "label", None) or getattr(c, "placeholder", None) or hanh_dong
    return hanh_dong


async def bao_chu_bam_nut(bot, it: discord.Interaction, hanh_dong: str) -> None:
    """Nguoi khong phai chu bot bam nut: khong lam gi, nhan rieng chu bot ai bam nut nao o tin nao."""
    tin = getattr(it.message, "jump_url", "") or ""
    chu = f"🔘 **{it.user.display_name}** bấm nút «{_nhan_nut(it, hanh_dong)}» — {tin}\nBot chưa làm gì; muốn chạy thì bạn tự bấm ở tin đó."
    for uid in getattr(bot, "duyet", set()):
        try:
            await (await bot.fetch_user(uid)).send(chu, allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            log.warning("khong nhan rieng duoc chu bot %s (bam nut)", uid)
    await it.response.send_message("Chỉ chủ bot bấm được nút này, bot đã báo chủ bot.", ephemeral=True)


async def xu_ly(bot, it: discord.Interaction) -> None:
    cid = (it.data or {}).get("custom_id", "")
    if not cid.startswith("rcr:"):
        return
    _, hanh_dong, msg_id = cid.split(":")
    if not bot_hoi_dap.la_chu(bot, it.user):    # nut bam chi chu bot; nguoi khac chi dung lenh slash
        await bao_chu_bam_nut(bot, it, hanh_dong)
        return
    c = bot.q.tin_cua(int(msg_id))
    if c is None:
        await it.response.send_message("Bot không còn nhớ build này.", ephemeral=True)
        return
    if c.get("loai") == bot_testvsl.LOAI:       # tin nhac xoa condition testvsl (QA bao test pass)
        await bot_testvsl.xu_ly_nut(bot, it, hanh_dong, c)
        return
    if hanh_dong == bot_testvsl.TAO:            # tin nhac thieu / sai testvsl cua luot: tao theo build
        await bot_testvsl.bam_tao(bot, it, c)
        return
    if hanh_dong == "bo":
        await it.response.edit_message(content=f"{bot_cong_viec.dau_tin(c)}\nBỏ qua — {it.user.mention}", view=None)
        return
    if hanh_dong in ("chon", "tatca", "jira", "khongbug"):
        await bot._review_bug(it, hanh_dong, c)
        return
    if hanh_dong == "huy":
        await bot._huy(it, c)
        return
    if hanh_dong == "huyhd":             # nut Huy trong bang /hang-doi: tin bang khong phai tin cua luot
        await huy_tu_hang_doi(bot, it, c)
        return
    if hanh_dong == "dung":
        await bot_dung_luot.bam_dung(bot, it, c)
        return
    if hanh_dong == bot_job_verify.CHAY:  # QA duyet luot verify bot da tim bug san -> moi xep hang, tai build
        vi_tri = bot.q.them({**c, "nguoi_duyet": it.user.id, "nguoi_duyet_ten": it.user.display_name})
        if vi_tri is None:
            await it.response.defer()
            return
        await it.response.edit_message(
            content=tin_goc.noi(it.message.content.replace("\nTải bản release từ App Tester rồi verify các bug trên. "
                                                           "Chạy không?", ""),
                                f"Đã duyệt bởi {it.user.mention} — vị trí {vi_tri} trong hàng đợi."),
            view=bot_job_verify.nut(c["msg_id"], ("huy", "Huỷ")))
        return
    if hanh_dong == "verify":
        await it.response.defer()
        try:
            tom_tat = await bot_job_verify.xep(bot, c, bot.get_channel(bot.kenh_qa), bam_tay=True)
        except Exception as exc:         # noqa: BLE001 - loi Jira ghi len tin goc
            log.exception("verify lai loi")
            tom_tat = f"⛔ Lỗi: {exc}"
        await it.message.edit(content=tin_goc.noi(_bo_dong_verify(it.message.content),
                                                  f"🔁 Verify bug Jira — {it.user.mention}: {tom_tat}"))
        return
    c = {**c, "loai_ban": build_ma_app.loai_ban(c)}   # tin hoi tu truoc 31/10/2026 con ghi "debug" -> ban release
    # check | thu lai | boquaplan (chay lai luot vua dung vi build khac plan tuan, preflight chi con CHU Y)
    c.pop("bo_qua_plan", None)
    bo_qua = hanh_dong == "boquaplan"
    vi_tri = bot.q.them({**c, "nguoi_duyet": it.user.id, "nguoi_duyet_ten": it.user.display_name, **({"bo_qua_plan": True} if bo_qua else {})})
    if vi_tri is None:                   # da trong hang: tin goc da ghi vi tri, khong tra loi them
        await it.response.defer()
        return
    goc = bot.q.tin_cua(int(msg_id))
    if goc is not None:                  # dev day lai cung version: tin da bam Check thi hoi tin moi (bot_dev_day_lai)
        bot.q.cap_nhat(goc, da_bam=True)
    ghi = " — **bỏ qua plan tuần**" if bo_qua else ""
    await it.response.edit_message(view=nut(*NUT_HUY, msg_id=c["msg_id"]),
                                   content=f"{bot_cong_viec.dau_tin(c)}\nĐã duyệt bởi {it.user.mention}{ghi} — "
                                           f"bản {c['loai_ban']}, vị trí {vi_tri} trong hàng đợi.")


async def huy(bot, it: discord.Interaction, c: dict) -> None:
    """Bo job DANG CHO khoi hang (bam nham Check, dev bao day nham ban). Job dang chay: nut Dung (bot_dung_luot)."""
    kq = bot.q.huy(c["msg_id"])
    if kq != "da_huy":                   # dang chay (tin goc dang co nut Dung) / da xong: khong tra loi them
        await it.response.defer()
        return
    await it.response.edit_message(**tin_sau_huy(c, it.user.mention))


async def huy_tu_hang_doi(bot, it: discord.Interaction, c: dict) -> None:
    """Huy tu bang /hang-doi (tin rieng cua nguoi go lenh): bo khoi hang roi sua TIN CUA LUOT o kenh QA
    giong bam Huy tai cho, tra loi rieng cho nguoi bam."""
    kq = bot.q.huy(c["msg_id"])
    if kq != "da_huy":
        await it.response.send_message(
            "Lượt này đang chạy trên máy — bấm **Dừng** nếu cần." if kq == "dang_chay"
            else "Build này không còn trong hàng đợi.", ephemeral=True)
        return
    await it.response.send_message(f"🚫 Đã huỷ {bot_cong_viec.dau_tin(c)} khỏi hàng đợi.", ephemeral=True)
    try:
        await (await bot._tin_qa(c["msg_id"])).edit(**tin_sau_huy(c, it.user.mention))
    except discord.HTTPException as exc:      # tin luot da xoa: job van da bo khoi hang
        log.warning("khong sua duoc tin luot sau khi huy: %s", exc)


def tin_sau_huy(c: dict, nguoi: str) -> dict:
    """Noi dung + nut cua tin luot sau khi bi huy khoi hang (nut Huy o tin do hoac o /hang-doi)."""
    ghi = f"🚫 Đã huỷ khỏi hàng đợi — {nguoi}"
    if c.get("loai_job") == "verify":   # bam Verify lai de xep lai
        return {"content": f"{bot_verify_jira.tin_ket_qua(c, [])}\n{ghi}",
                "view": nut(("verify", "Verify lại", XAM), msg_id=c["msg_id"])}
    # tra lai nut Check de chay lai khi can
    return {"content": f"{bot_cong_viec.dau_tin(c)}\n{ghi}", "view": nut(*NUT_HOI, msg_id=c["msg_id"])}


async def review_bug(bot, it: discord.Interaction, hanh_dong: str, c: dict, repo: Path, out: Path) -> None:
    """QA tick bug that trong menu roi bam Log Jira / Khong co bug that."""
    bugs, msg_id = c.get("bugs") or [], c["msg_id"]
    if not bugs or c.get("jira") is not None or msg_id in bot.dang_log:
        await it.response.defer()          # da xu ly / dang log: embed bug tren tin goc da ghi trang thai
        return
    if hanh_dong in ("chon", "tatca"):
        if hanh_dong == "tatca":         # nut toggle: dang chon het thi bo het, con lai chon het
            c["bug_chon"] = [] if len(c.get("bug_chon") or []) >= len(bugs) else list(range(len(bugs)))
        else:
            # Menu chi hien 25 bug dau: giu nguyen lua chon cua bug ngoai menu (vd da bam Chon tat ca).
            ngoai = [i for i in c.get("bug_chon") or [] if i >= MENU_TOI_DA]
            c["bug_chon"] = sorted({int(x) for x in (it.data or {}).get("values", [])
                                    if x.isdigit() and int(x) < min(len(bugs), MENU_TOI_DA)} | set(ngoai))
        bot.q.nho_tin(c)
        await it.response.edit_message(embeds=_embeds_bug(it, bugs, c["bug_chon"], c),
                                       view=bot_hop_thu_bug.view_menu_bug(c, c["bug_chon"]))
        return
    if hanh_dong == "khongbug":
        c["jira"] = {"issues": [], "loi": ""}
        bot.q.nho_tin(c)
        tin_hieu_luot.ghi_an_toan(out, tin_hieu_luot.dong_menu, c, [], "khong_bug")
        await it.response.edit_message(embeds=_embeds_bug(it, bugs, None, c,
                                                          f"Không log — {it.user.mention} xác nhận không có bug thật."),
                                       view=bot_hop_thu_bug.view_menu_bug(c, None))
        return
    chon = c.get("bug_chon") or []
    if not chon:
        await it.response.edit_message(embeds=_embeds_bug(it, bugs, chon, c,
                                                          "⚠️ Chưa tick bug nào — tick trong menu rồi bấm Log Jira."))
        return
    if not bot.reviewer:
        await it.response.edit_message(embeds=_embeds_bug(it, bugs, chon, c,
                                                          "⛔ Bot thiếu DISCORD_JIRA_REVIEWER trong bot.env."))
        return
    bot.dang_log.add(msg_id)
    await it.response.edit_message(embeds=_embeds_bug(it, bugs, chon, c,
                                                      f"Đang log {len(chon)} bug lên Jira ({c['ma']}) — {it.user.mention}"),
                                   view=bot_hop_thu_bug.view_menu_bug(c, None))
    try:
        # Gan bug cho dev gui build, khong de Jira tu gan nguoi mac dinh cua project (user chot 30/10/2026)
        dev = await bot_kenh_project.login_jira_gui_build(bot, c)
        kq = await asyncio.to_thread(bot_log_jira.chay, [bugs[i] for i in chon], {**c, "dev_jira": dev},
                                     c.get("link_report", ""), bot.reviewer, repo, out)
    except Exception as exc:             # noqa: BLE001 - loi luot log khong duoc giet bot
        log.exception("log jira loi")
        await it.message.edit(embeds=_embeds_bug(it, bugs, chon, c, f"⛔ Log Jira lỗi: {exc}"),
                              view=bot_hop_thu_bug.view_menu_bug(c, chon))   # tra menu lai de bam thu lai
        return
    finally:
        bot.dang_log.discard(msg_id)
    so = len([i for i in kq.get("issues") or [] if i.get("key")])
    if not so:
        # Khong tao duoc issue nao (Jira / MCP loi) -> chua tinh la da log: tra menu de bam thu lai.
        await it.message.edit(embeds=_embeds_bug(it, bugs, chon, c, bot_cong_viec.tin_jira(kq, len(chon))),
                              view=bot_hop_thu_bug.view_menu_bug(c, chon))
        return
    keys_moi = [i["key"] for i in kq.get("issues") or [] if i.get("key")]
    if jira_rest.bat(getattr(bot, "jira_url", ""), getattr(bot, "jira_token", "")):
        try:
            # Phien log co the xem nham board khong co sprint -> keo ngay vao sprint active (moi board scrum)
            kq["sprint"] = await asyncio.to_thread(bot_keo_sprint.keo_ngay, bot.jira_url, bot.jira_token, keys_moi)
        except Exception as exc:          # noqa: BLE001 - keo sprint hong khong duoc lam hong ket qua log
            log.warning("keo bug vua log vao sprint loi: %s", exc)
        try:
            # Anh bang chung cua tung case thay cho link report trong description (user chot 17/11/2026)
            gan = await asyncio.to_thread(bot_jira_dinh_kem.dinh_kem_issues, bot.jira_url, bot.jira_token, out,
                                          c["package"], kq.get("issues") or [])
            kq["dinh_kem"] = bot_cong_viec.tom_tat_dinh_kem(gan)
        except Exception as exc:          # noqa: BLE001 - dinh kem hong khong duoc lam hong ket qua log
            log.warning("dinh kem anh vao bug loi: %s", exc)
    c["jira"] = kq
    bot.q.nho_tin(c)
    tin_hieu_luot.ghi_an_toan(out, tin_hieu_luot.dong_menu, c, chon, "log")
    tin_dev = bot_cong_viec.tin_bao_dev(c, kq, [bugs[i] for i in chon])
    keys = [i["key"] for i in kq.get("issues") or [] if i.get("key")]
    kenh_dev = await bot._bao_dev(c, tin_dev, it.message, keys) if tin_dev else None
    # Log du + bao duoc dev o kenh project -> khong dang them tin o kenh QA (user chot 28/10/2026),
    # chi sua dong trang thai cua tin menu. Thieu issue / Jira bao loi / khong bao duoc dev -> bao o QA.
    if kenh_dev is not None and so == len(chon) and not kq.get("loi"):
        dong = f"✅ Đã log {so} bug, đã báo dev ở {kenh_dev.mention} — {it.user.mention}"
    else:
        dong = bot_cong_viec.tin_jira(kq, len(chon))
    # Da bao dev check bug -> plan tuan thanh "Fixing", trang thai truoc la gi cung doi (user chot 10/12, 21/12/2026)
    fixing = await plan_tuan_fixing.danh_dau(c, None, out) if tin_dev else None
    if fixing:
        dong += "\n" + fixing
    await it.message.edit(embeds=_embeds_bug(it, bugs, chon, c, dong))


def _embeds_bug(it: discord.Interaction, bugs, chon, c: dict, dong: str = "") -> list:
    """Embed cua tin goc voi phan "Bug can review" ve lai (kem dong trang thai Jira neu co)."""
    chu = bot_cong_viec.tin_bug(bugs, chon, c) + (f"\n\n{dong}" if dong else "")
    return tin_goc.thay(it.message, tin_goc.embed(tin_goc.BUG, chu))


def _bo_dong_verify(content: str) -> str:
    """Bam Verify nhieu lan: chi giu dong verify moi nhat tren tin goc."""
    return "\n".join(d for d in (content or "").splitlines() if not d.startswith("🔁 Verify bug Jira"))
