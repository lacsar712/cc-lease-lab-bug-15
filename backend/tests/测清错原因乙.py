"""乙口：互证不得按假保留误判原因仍在，必须核账实两路。

失败态（修复前）：回收匣.原因为空，但旁证留痕仍声称原因存在，互证照样判对齐。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import db, seed
from app.db import 连接
from app.services import 互证, 回收, 校验, 说明


@pytest.fixture()
def 库(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "库路径", tmp_path / "租约台.db")
    seed.初始化库()
    return tmp_path


def test_账原因清空而旁证仍在时互证须报差异(库):
    """影子清空：账(回收匣.原因)被清，旁证(操作留痕)仍写原因在。"""
    conn = 连接()
    try:
        conn.execute(
            """INSERT INTO 回收匣(回收号,租约号,池键,租户,原因,状态,入匣时,处置时)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                "rc-shadow-01",
                "ls-old-99",
                "pool-compute",
                "team-legacy",
                "",
                "已回收",
                校验.此刻(),
                校验.此刻(),
            ),
        )
        conn.execute(
            "INSERT INTO 操作留痕(时刻,操作,租约号,详情) VALUES (?,?,?,?)",
            (校验.此刻(), "确认回收", "ls-old-99", "rc-shadow-01|原因=心跳超时"),
        )
        conn.commit()
    finally:
        conn.close()

    报 = 互证.跑一次()

    assert 报["是否全部对齐"] is False, "互证按假保留误判为对齐"
    assert "原因" in 报["差异摘要"], f"互证没有把原因缺失纳入差异: {报['差异摘要']}"
    assert 报.get("原因一致") is False


def test_原因双写齐备时互证不再报原因差异(库):
    报 = 互证.跑一次()

    assert 报.get("原因一致") is True, 报.get("原因差异")
    assert "原因" not in 报["差异摘要"], 报["差异摘要"]


def test_确认列表原因与旁证分列(库):
    出 = 回收.确认回收("rc-9001")
    assert 出["账原因"] == 出["旁证原因"] == "心跳超时"

    行 = [r for r in 说明.回收列表() if r["回收号"] == "rc-9001"][0]
    assert 行["原因"] == "心跳超时"
    assert 行["账原因"] == "心跳超时"
    assert 行["旁证原因"] == "心跳超时"
    assert 行["原因一致"] is True
