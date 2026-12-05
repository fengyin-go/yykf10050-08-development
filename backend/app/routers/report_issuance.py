"""签发版风险报告专用接口：待签发清单、核对、签发快照、撤回和再办理。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.schemas import ActionResult
from app.services import SERVICES
from app.services.issuance import RiskReportIssuanceService

router = APIRouter(prefix="/api/report-issuance", tags=["签发版风险报告"])

issuance_service = RiskReportIssuanceService()
review_service = SERVICES["review"]


class IssuePayload(BaseModel):
    actor: str | None = None
    remark: str | None = None


class WithdrawOpinionPayload(BaseModel):
    reason: str = ""
    evidence: list[Any] | str | None = None
    actor: str | None = None
    remark: str | None = None


class FollowupOpinionPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    evidence: list[Any] | str | None = None
    actor: str | None = None
    confirm: bool = True


class AdoptReviewPayload(BaseModel):
    reference_id: str
    review_id: int
    actor: str | None = None
    remark: str | None = None


@router.get("/worklist")
def report_worklist(status: str | None = None) -> dict[str, Any]:
    return issuance_service.worklist(status=status)


@router.get("/reports/{report_id}")
def report_detail(report_id: int) -> dict[str, Any]:
    detail = issuance_service.get_detail(report_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"审核报告 {report_id} 不存在或已归档")
    return detail


@router.get("/reports/{report_id}/versions/{version_no}")
def report_snapshot(report_id: int, version_no: int) -> dict[str, Any]:
    snapshot = issuance_service.get_snapshot(report_id, version_no)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="签发版快照不存在")
    return snapshot


@router.post("/reports/{report_id}/issue")
def issue_report(report_id: int, payload: IssuePayload) -> dict[str, Any]:
    return issuance_service.issue_report(
        report_id,
        actor=payload.actor,
        remark=payload.remark,
    )


@router.post("/reviews/{review_id}/withdraw", response_model=ActionResult)
def withdraw_review(review_id: int, payload: WithdrawOpinionPayload) -> ActionResult:
    entry, message = review_service.withdraw_opinion(
        review_id,
        reason=payload.reason,
        evidence=payload.evidence,
        actor=payload.actor,
        remark=payload.remark,
    )
    return ActionResult(ok=entry is not None, message=message, entry=entry)


@router.post("/reviews/follow-up", response_model=ActionResult)
def create_followup_review(payload: FollowupOpinionPayload) -> ActionResult:
    entry, missing = review_service.create_followup_opinion(
        payload.values,
        evidence=payload.evidence,
        actor=payload.actor,
        confirm=payload.confirm,
    )
    if missing:
        return ActionResult(ok=False, message=f"缺少必填字段：{'、'.join(missing)}")
    return ActionResult(
        ok=True,
        message=f"新人工意见已另行办理并生效：{entry.get('复核编号')}",
        entry=entry,
    )


@router.post("/reports/{report_id}/adopt-review")
def adopt_review(report_id: int, payload: AdoptReviewPayload) -> dict[str, Any]:
    return issuance_service.adopt_review(
        report_id,
        payload.reference_id,
        payload.review_id,
        actor=payload.actor,
        remark=payload.remark,
    )
