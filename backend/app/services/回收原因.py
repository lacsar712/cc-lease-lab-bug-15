"""回收原因账实两路：账（回收匣.原因）、旁证（活页操作留痕）、冷档（影子清空另档）。

读引用分列：任何页面都分别拿到 账原因 / 旁证原因 / 冷档原因，不合并成一处。
骨签：确认不得清原因字段；留因轨与清因轨不得并册。
"""
from __future__ import annotations

_旁证操作 = "确认回收"


def 旁证详情(回收号: str, 原因: str) -> str:
    """活页旁证的写入格式：<回收号>|原因=<原因>。"""
    return f"{回收号}|原因={原因}"


def 解析旁证(详情: str | None) -> str:
    """从留痕详情里读回旁证原因；只认 原因= 之后的字段。"""
    text = str(详情 or "")
    if "原因=" not in text:
        return ""
    return text.rsplit("原因=", 1)[1].split("|", 1)[0].strip()


def 查旁证(conn, 回收号: str, 租约号: str) -> str:
    """查该回收号最近一次确认旁证（活页留痕）。"""
    row = conn.execute(
        """SELECT 详情 FROM 操作留痕
           WHERE 操作=? AND 租约号=? AND 详情 LIKE ?
           ORDER BY 编号 DESC LIMIT 1""",
        (_旁证操作, 租约号, f"{回收号}|%"),
    ).fetchone()
    return 解析旁证(row["详情"]) if row else ""


def 查冷档(conn, 回收号: str) -> str:
    """影子清空另档：账原因被清时，清掉的值只能沉在这里。"""
    row = conn.execute(
        "SELECT 原因 FROM 回收原因冷档 WHERE 回收号=?", (回收号,)
    ).fetchone()
    return str(row["原因"]).strip() if row else ""


def 沉冷档(conn, 回收号: str, 原因: str, 时刻: str) -> None:
    """把被清出的原因沉入冷档，留待联查，绝不回写活页账。"""
    文本 = str(原因 or "").strip()
    if not 文本:
        return
    conn.execute(
        """INSERT INTO 回收原因冷档(回收号,原因,沉档时) VALUES (?,?,?)
           ON CONFLICT(回收号) DO UPDATE SET 原因=excluded.原因, 沉档时=excluded.沉档时""",
        (回收号, 文本, 时刻),
    )


def 两路对齐(账: str, 旁证: str, 冷档: str, 状态: str) -> bool:
    """账实是否对齐：账必须非空；已回收须账实双写一致；冷档有值即视为未回填。"""
    账文 = str(账 or "").strip()
    旁文 = str(旁证 or "").strip()
    冷文 = str(冷档 or "").strip()
    if not 账文:
        return False
    if 状态 == "已回收":
        return bool(旁文) and 旁文 == 账文 and not 冷文
    if 旁文:
        return 旁文 == 账文 and not 冷文
    return not 冷文
