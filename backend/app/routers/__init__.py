"""业务路由汇总：签发报告专用路由优先，其余模块共用一套资源路由。"""
from __future__ import annotations

from app.routers import report_issuance, resource

ROUTERS = [report_issuance, resource]
