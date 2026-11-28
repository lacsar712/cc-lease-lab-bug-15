"""甲口：确认回收不得清空原因字段（正式字段 + 活页旁证双写 + 清空回写直接拒）。

骨签：确认不得清原因字段。
失败态（修复前）：确认回收把 回收匣.原因 写成空，或确认过程因持锁再连库而失败。
"""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import db, seed
from app.db import 连接
from app.services import 回收, 说明


@pytest.fixture()
def 库(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "库路径", tmp_path / "租约台.db")
    seed.初始化库()
    return tmp_path


def _匣一条(回收号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone()
        assert row is not None
        return dict(row)
    finally:
        conn.close()


def test_确认回收后原因正式字段仍在(库):
    前 = _匣一条("rc-9001")
    assert 前["原因"] == "心跳超时"
    assert 前["状态"] == "待回收"

    出 = 回收.确认回收("rc-9001")

    assert 出["状态"] == "已回收"
    assert 出["原因"] == "心跳超时", "确认回收把原因正式字段清空了"
    后 = _匣一条("rc-9001")
    assert 后["状态"] == "已回收"
    assert 后["原因"] == "心跳超时"
    assert 后["处置时"]


def test_确认原因写入活页旁证且账实一致(库):
    出 = 回收.确认回收("rc-9001")

    assert 出.get("账原因") == "心跳超时"
    assert 出.get("旁证原因") == "心跳超时"
    assert 出.get("原因一致") is True

    conn = 连接()
    try:
        痕 = conn.execute(
            "SELECT 详情 FROM 操作留痕 WHERE 操作='确认回收' AND 租约号='ls-old-99' "
            "ORDER BY 编号 DESC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()
    assert 痕 is not None
    assert "rc-9001" in 痕["详情"]
    assert "心跳超时" in 痕["详情"], "确认旁证没有带上原因，账实未双写"


def test_清空原因的回写直接被拒(库):
    conn = 连接()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE 回收匣 SET 原因='' WHERE 回收号='rc-9001'")
            conn.commit()
        conn.rollback()
    finally:
        conn.close()

    with pytest.raises(ValueError):
        回收.确认回收("rc-9001", 原因="")

    assert _匣一条("rc-9001")["原因"] == "心跳超时"


def test_确认回收不得清空原因且不得久等(库):
    起 = time.monotonic()
    出 = 回收.确认回收("rc-9001")
    耗时 = time.monotonic() - 起

    assert 出["原因"] == "心跳超时"
    assert 耗时 < 3.0, f"确认回收耗时 {耗时:.2f}s，疑似库锁互等"
    assert all(str(r["原因"]).strip() for r in 说明.回收列表()), "确认后出现原因为空的匣记录"
