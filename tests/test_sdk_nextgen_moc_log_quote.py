"""Moc log ghi vao logcat may: noi dung bat ky van phai la MOT doi so shell (khong cat, khong chay lenh)."""

import asyncio
import shlex

from rcr import sdk_nextgen_thu_log as t


def test_moc_co_nhay_don_van_la_mot_doi_so():
    ghi = []

    class C:
        async def shell(self, serial, *args, **k):
            ghi.append(args)
            return "", "", 0

    asyncio.run(t._moc(C(), "S", "lan 1'; reboot; echo '"))
    assert shlex.split(ghi[0][-1]) == ["lan 1'; reboot; echo '"]
