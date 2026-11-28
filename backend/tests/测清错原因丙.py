"""丙口：确认与读匣并发不得互盖。

失败态（修复前）：确认回收持写锁时另开连接释放池占用 → database is locked；
读匣与确认相互覆盖，出现空原因、状态与原因不同步。
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import db, seed
from app.db import 连接
from app.services import 回收, 说明, 校验


@pytest.fixture()
def 库(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "库路径", tmp_path / "租约台.db")
    seed.初始化库()
    # 多备几条待回收，便于并发交错
    conn = 连接()
    try:
        for i in range(2, 9):
            conn.execute(
                """INSERT INTO 租约(租约号,池键,租户,状态,申领时,生效时,到期时刻,续约次数,更新时)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    f"ls-bulk-{i:02d}",
                    "pool-compute",
                    "team-bulk",
                    "已回收",
                    校验.此刻(),
                    校验.此刻(),
                    校验.此刻(),
                    0,
                    校验.此刻(),
                ),
            )
            conn.execute(
                """INSERT INTO 回收匣(回收号,租约号,池键,租户,原因,状态,入匣时,处置时)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    f"rc-bulk-{i:02d}",
                    f"ls-bulk-{i:02d}",
                    "pool-compute",
                    "team-bulk",
                    f"到期未续-{i}",
                    "待回收",
                    校验.此刻(),
                    "",
                ),
            )
        conn.commit()
    finally:
        conn.close()
    return tmp_path


def test_确认与读匣并发不互盖(库):
    收回 = 回收.确认回收("rc-9001")
    assert 收回["原因"] == "心跳超时"

    错 = []
    停 = threading.Event()

    def 读匣():
        while not 停.is_set():
            try:
                行 = 说明.回收列表()
                for r in 行:
                    if r["状态"] == "已回收" and not str(r["原因"]).strip():
                        错.append(f"已回收但原因为空: {r['回收号']}")
            except Exception as e:  # noqa: BLE001
                错.append(f"读匣异常: {type(e).__name__}: {e}")

    def 确认批():
        for i in range(2, 9):
            try:
                出 = 回收.确认回收(f"rc-bulk-{i:02d}")
                if 出["原因"] != f"到期未续-{i}":
                    错.append(f"确认后原因被改: {出['回收号']} -> {出['原因']!r}")
            except Exception as e:  # noqa: BLE001
                错.append(f"确认异常: {type(e).__name__}: {e}")

    读线程 = [threading.Thread(target=读匣) for _ in range(3)]
    for t in 读线程:
        t.start()
    确线程 = threading.Thread(target=确认批)
    确线程.start()
    确线程.join(timeout=30)
    停.set()
    for t in 读线程:
        t.join(timeout=10)

    assert not 确线程.is_alive(), "确认线程超时未完成（疑似库锁互等）"
    assert not 错, "并发互盖: " + "; ".join(错[:6])

    for i in range(2, 9):
        row = [r for r in 说明.回收列表() if r["回收号"] == f"rc-bulk-{i:02d}"][0]
        assert row["状态"] == "已回收"
        assert row["原因"] == f"到期未续-{i}"


def test_并发总耗时受限(库):
    起 = time.monotonic()
    回收.确认回收("rc-9001")
    耗 = time.monotonic() - 起
    assert 耗 < 3.0, f"单次确认 {耗:.2f}s，疑似库锁互等"
