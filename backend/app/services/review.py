"""人工复核领域服务：字段、状态和动作来自业务配置，撤回/新意见另行留痕。"""
from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.domain import as_evidence_list, now_iso, normalize_grade
from app.services.base import BaseModuleService
from app.store import store


class ReviewService(BaseModuleService):
    MODULE = "review"
    ENTITY = "人工复核"
    OPERATION_TERM = "复核确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["复核编号", "原评估结果", "复核意见", "最终结论", "负责人", "附注"]
    REQUIRED_FIELDS = ["复核编号", "原评估结果", "复核意见"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回", "已变更"]
    ACTION_RULES = {
        "复核确认": "已确认",
        "提交确认": "待确认",
        "撤回记录": "已撤回",
        "撤回已采纳意见": "已撤回",
        "变更意见": "已变更",
    }
    NEGATIVE_ACTIONS = ["撤回记录", "撤回已采纳意见", "变更意见"]
    TERMINAL_STATUSES = {"已确认", "已撤回", "已变更"}

    def run_action(
        self,
        entry_id: int,
        action: str,
        remark: str | None = None,
        actor: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        # 已签字意见的通用“撤回记录”也走带依据和签发版影响扫描的专用撤回逻辑；
        # 草稿/待确认记录仍沿用基类状态流转，保留原有通用模块行为。
        if action in {"撤回记录", "撤回已采纳意见"}:
            entry = store.find(self.MODULE, entry_id)
            if entry is not None and entry.get("status") == "已确认":
                metadata = metadata or {}
                reason = str(metadata.get("reason") or remark or "").strip()
                evidence = metadata.get("evidence")
                return self.withdraw_opinion(
                    entry_id,
                    reason=reason,
                    evidence=evidence,
                    actor=actor,
                    remark=remark,
                )
        return super().run_action(
            entry_id,
            action,
            remark=remark,
            actor=actor,
            metadata=metadata,
        )

    def withdraw_opinion(
        self,
        review_id: int,
        *,
        reason: str = "",
        evidence: Any | None = None,
        actor: str | None = None,
        remark: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """撤回已签字生效的人工意见，并永久保存撤回依据和签发版引用影响。"""
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, review_id)
            if entry is None:
                return None, f"{self.ENTITY} {review_id} 不存在或已归档"
            if entry.get("status") == "已撤回":
                return entry, "该人工意见已撤回，撤回依据已留存，不重复办理"
            if entry.get("status") != "已确认":
                return None, "只有已签字生效的人工意见可以撤回；未决争议可补充结论或登记新意见"

            old_status = entry.get("status")
            evidence_list = as_evidence_list(evidence)
            operator = actor or str(entry.get("签字人") or entry.get("负责人") or "当前用户")
            withdrawn_at = now_iso()
            entry["status"] = "已撤回"
            entry["pending"] = False
            entry["abnormal"] = True
            entry["withdrawn_at"] = withdrawn_at
            entry["withdraw_reason"] = reason.strip()
            entry["withdraw_evidence"] = evidence_list
            entry["withdrawn_by"] = operator
            entry["生效状态"] = "已撤回"
            entry["采纳状态"] = "已撤回（历史签发快照不受溯及）"

            cited_versions: list[dict[str, Any]] = []
            for report in store.rows("report"):
                for version in report.get("issuance_versions", []) or []:
                    for citation in version.get("citations", []) or []:
                        human = citation.get("human_signature") or {}
                        if human.get("review_id") == review_id:
                            cited_versions.append(
                                {
                                    "report_id": report.get("id"),
                                    "report_no": report.get("报告编号"),
                                    "version": version.get("version"),
                                    "issued_at": version.get("issued_at"),
                                    "cited_review_code": human.get("review_code"),
                                    "cited_level": human.get("conclusion"),
                                }
                            )
            entry["cited_in_issued_versions"] = cited_versions

            event = {
                "id": f"evt-{uuid4().hex[:12]}",
                "at": withdrawn_at,
                "action": "撤回已采纳意见",
                "from_status": old_status,
                "to_status": "已撤回",
                "actor": operator,
                "remark": remark or reason.strip(),
                "detail": {
                    "reason": reason.strip(),
                    "evidence": evidence_list,
                    "cited_in_issued_versions": cited_versions,
                    "immutable_snapshot_note": "已签发版本继续保留签发时引用的意见和等级",
                },
            }
            entry.setdefault("audit_trail", []).append(event)
            message = "人工意见已撤回，撤回原因与证据已留存"
            if cited_versions:
                message += f"；其引用的 {len(cited_versions)} 个历史签发版本保持不变"
            return entry, message

    def create_followup_opinion(
        self,
        values: dict[str, Any],
        *,
        evidence: Any | None = None,
        actor: str | None = None,
        confirm: bool = True,
    ) -> tuple[dict[str, Any] | None, list[str]]:
        """撤回/争议后另行办理新意见；默认登记后立即签字确认。"""
        payload = dict(values or {})
        with store.edit(self.MODULE):
            if not str(payload.get("复核编号") or "").strip():
                rows = store.rows(self.MODULE)
                next_id = max((int(row.get("id", 0)) for row in rows), default=0) + 1
                payload["复核编号"] = f"REV-FOLLOW-{next_id:04d}"
            entry, missing = self._create_entry(payload)
            if entry is None:
                return None, missing

            relational_fields = [
                "合同编号",
                "合同名称",
                "条款编号",
                "条款名称",
                "争议编号",
                "关联风险评估ID",
                "关联风险评估编号",
                "意见类型",
                "复核依据",
                "新证据",
                "取代复核ID",
                "继承自复核ID",
            ]
            for field in relational_fields:
                if field in payload and payload[field] not in (None, ""):
                    entry[field] = payload[field]

            evidence_list = as_evidence_list(evidence) or as_evidence_list(payload.get("证据"))
            if evidence_list:
                entry["证据"] = evidence_list
            if payload.get("复核依据"):
                entry["复核依据"] = as_evidence_list(payload.get("复核依据"))

            grade = normalize_grade(payload.get("最终结论") or payload.get("人工等级"))
            if grade:
                entry["最终结论"] = grade
                entry["人工等级"] = grade
                entry["结论等级"] = grade

            operator = actor or str(payload.get("签字人") or payload.get("负责人") or "当前用户")
            if confirm:
                entry, _ = self._run_action(
                    entry["id"],
                    "复核确认",
                    remark=str(payload.get("确认说明") or "补充新证据后重新核定并签字生效"),
                    actor=operator,
                    metadata={"followup": True, "new_evidence": evidence_list},
                )
                if entry is not None:
                    signed_at = now_iso()
                    entry["签字人"] = operator
                    entry["签字时间"] = signed_at
                    entry["签署方式"] = entry.get("签署方式") or "电子签名"
                    entry["生效状态"] = "已生效"
                    entry["采纳状态"] = "新人工意见已生效（可另行引用）"
                    entry["争议状态"] = "已核定"
                    if payload.get("取代复核ID"):
                        entry["取代复核ID"] = payload["取代复核ID"]
            return entry, []
