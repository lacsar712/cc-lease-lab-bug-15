"""回收确认清错原因字段读轨审计。"""
from __future__ import annotations

from app.services import reclr as core
from app.services import reclr_cutover as cutover
from app.services import reclr_dualwrite as dual


def audit_summary() -> dict:
    return {
        "title": "回收确认清错原因字段审计",
        "core": core.dashboard(),
        "cutover": cutover.board(),
        "dualwrite": dual.dual_board(),
        "half": core.half_fix_display(),
    }
