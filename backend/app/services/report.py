"""审核报告领域服务：保留通用登记/动作骨架，并配置签发流转状态。

跨模块的签发核对、不可变签发快照和冲突再办理逻辑在
``app.services.issuance.RiskReportIssuanceService`` 中实现。通用资源动作
``正式签发/报告签发`` 也委托给同一套签发规则，避免专用接口与通用动作产生两套口径。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.services.issuance import RiskReportIssuanceService

issuance_service = RiskReportIssuanceService()


class ReportService(BaseModuleService):
    MODULE = "report"
    ENTITY = "审核报告"
    OPERATION_TERM = "报告签发"
    ACTION_HOLD = None
    LIST_FIELDS = ["报告编号", "合同编号", "风险汇总", "建议措施", "负责人", "附注"]
    REQUIRED_FIELDS = ["报告编号", "合同编号", "风险汇总"]
    STATUS_ORDER = ["草稿", "待确认", "待签发", "已签发", "已撤回", "签发受阻"]
    ACTION_RULES = {
        "报告确认": "已确认",
        "提交确认": "待确认",
        "提交签发": "待签发",
        "正式签发": "已签发",
        "报告签发": "已签发",
        "撤回记录": "已撤回",
        "撤回报告": "已撤回",
        "退回补正": "签发受阻",
    }
    NEGATIVE_ACTIONS = ["撤回记录", "撤回报告", "退回补正"]
    TERMINAL_STATUSES = {"已确认", "已签发", "已撤回"}

    def run_action(
        self,
        entry_id: int,
        action: str,
        remark: str | None = None,
        actor: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        if action in {"正式签发", "报告签发"}:
            result = issuance_service.issue_report(
                entry_id,
                actor=actor,
                remark=remark or str((metadata or {}).get("remark") or ""),
            )
            entry = result.get("report")
            if result.get("ok"):
                return entry, str(result.get("message", "审核报告已正式签发"))
            # 通用动作契约以 None 表示失败；冲突详情仍可通过专用签发接口读取。
            return None, str(result.get("message", "签发核对未通过"))
        return super().run_action(
            entry_id,
            action,
            remark=remark,
            actor=actor,
            metadata=metadata,
        )
