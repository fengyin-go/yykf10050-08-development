"""签发版风险报告、人工意见撤回/变更留痕和并发冲突测试。"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from app.routers.report_issuance import (
    IssuePayload,
    WithdrawOpinionPayload,
    issue_report as router_issue_report,
    report_snapshot as router_report_snapshot,
    report_worklist as router_worklist,
    withdraw_review as router_withdraw_review,
)
from app.services import SERVICES
from app.services.issuance import RiskReportIssuanceService
from app.services.review import ReviewService
from app.store import Store


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    db_store = Store(tmp_path / "report-issuance-test.sqlite3")
    monkeypatch.setattr("app.services.base.store", db_store)
    monkeypatch.setattr("app.services.review.store", db_store)
    monkeypatch.setattr("app.services.issuance.store", db_store)
    return db_store


def _followup_values(*, code: str = "REV-SCENE-C001-H02", level: str = "低") -> dict:
    return {
        "复核编号": code,
        "原评估结果": "RISK-SCENE-C001-M01｜补充新证据后重新核定",
        "复核意见": "补充付款流水和新的履约证据后，认为原高风险应下调。",
        "最终结论": level,
        "负责人": "林审",
        "合同编号": "CONT-SCENE-2026-001",
        "条款编号": "CL-SCENE-C001",
        "争议编号": "DISP-SCENE-C001",
        "关联风险评估ID": 101,
        "关联风险评估编号": "RISK-SCENE-C001-M01",
        "证据": [{"type": "new_evidence", "ref": "NEW-EVIDENCE-001", "summary": "新付款凭证"}],
    }


def test_worklist_uses_effective_human_grade_but_keeps_machine_high(isolated_store):
    service = RiskReportIssuanceService()
    worklist = service.worklist()

    stats = worklist["stats"]
    assert stats["pending_report_count"] == 1
    assert stats["effective_human_opinion_count"] == 1
    assert stats["unresolved_dispute_count"] == 1
    assert stats["preview"]["grade_counts"] == {"高": 0, "中": 1, "低": 0}
    assert stats["preview"]["source_counts"] == {"人工生效意见": 1}
    assert stats["preview"]["raw_machine_grade_counts"] == {"高": 1, "中": 0, "低": 0}

    assert len(worklist["checklist"]) == 1
    checklist_item = worklist["checklist"][0]
    assert checklist_item["review_id"] == 101
    assert checklist_item["conclusion"] == "中"
    assert checklist_item["counted_in_pending_stats"] is True

    assert len(worklist["unresolved_items"]) == 1
    unresolved = worklist["unresolved_items"][0]
    assert unresolved["reference_id"] == "REF-SCENE-002"
    assert unresolved["counted_in_stats"] is False
    assert "履约通知" in unresolved["handling"]

    detail = service.get_detail(101)
    by_ref = {item["reference_id"]: item for item in detail["items"]}
    adopted = by_ref["REF-SCENE-001"]
    assert adopted["final_level"] == "中"
    assert adopted["grade_source"] == "人工生效意见"
    assert adopted["included_in_stats"] is True
    assert adopted["machine"]["id"] == 101
    assert adopted["machine"]["level"] == "高"
    assert adopted["machine"]["score"] == 0.93
    assert adopted["human"]["id"] == 101
    assert adopted["human"]["status"] == "已确认"

    pending = by_ref["REF-SCENE-002"]
    assert pending["final_level"] is None
    assert pending["grade_source"] == "未决争议"
    assert pending["included_in_stats"] is False
    assert pending["effective_missing_handling"]


def test_issue_freezes_citation_and_later_withdrawal_does_not_change_snapshot(isolated_store):
    issuance = RiskReportIssuanceService()
    review = ReviewService()

    issued = issuance.issue_report(101, actor="沈签发", remark="核对无误，同意签发")
    assert issued["ok"] is True
    snapshot = issued["snapshot"]
    assert snapshot["version"] == "V1"
    assert snapshot["statistics"]["grade_counts"] == {"高": 0, "中": 1, "低": 0}
    assert snapshot["statistics"]["excluded_count"] == 1

    citation = snapshot["citations"][0]
    assert citation["clause_no"] == "CL-SCENE-C001"
    assert citation["final_level"] == "中"
    assert citation["grade_source"] == "人工生效意见"
    assert citation["machine_source"]["source_id"] == 101
    assert citation["machine_source"]["level_at_issuance"] == "高"
    assert citation["human_signature"]["review_id"] == 101
    assert citation["human_signature"]["review_code"] == "REV-SCENE-C001-H01"
    assert citation["human_signature"]["conclusion"] == "中"
    assert citation["human_signature"]["status_at_issuance"] == "已确认"

    excluded_citation = snapshot["citations"][1]
    assert excluded_citation["included_in_stats"] is False
    assert excluded_citation["human_signature"] is None
    assert "不进入签发风险统计" in excluded_citation["exclusion"]["handling"]

    report = isolated_store.find("report", 101)
    assert report["status"] == "已签发"
    assert report["current_version"] == "V1"

    withdrawn, message = review.withdraw_opinion(
        101,
        reason="报告确认时申请人申请撤回已采纳意见",
        evidence=["撤回申请书.pdf", "沟通记录.png"],
        actor="林审",
    )
    assert withdrawn is not None
    assert withdrawn["status"] == "已撤回"
    assert withdrawn["withdraw_reason"] == "报告确认时申请人申请撤回已采纳意见"
    assert withdrawn["withdraw_evidence"] == ["撤回申请书.pdf", "沟通记录.png"]
    assert withdrawn["audit_trail"][-1]["action"] == "撤回已采纳意见"
    assert withdrawn["cited_in_issued_versions"][0]["version"] == "V1"
    assert "历史签发版本保持不变" in message

    archived = issuance.get_snapshot(101, 1)
    assert archived is not None
    archived_citation = archived["snapshot"]["citations"][0]
    assert archived_citation["human_signature"]["review_id"] == 101
    assert archived_citation["human_signature"]["conclusion"] == "中"
    assert archived["snapshot"]["statistics"]["grade_counts"]["中"] == 1

    new_review, missing = review.create_followup_opinion(
        _followup_values(),
        evidence=[{"type": "new_evidence", "ref": "NEW-EVIDENCE-001"}],
        actor="林审",
    )
    assert missing == []
    assert new_review is not None
    assert new_review["id"] == 103
    assert new_review["status"] == "已确认"
    assert new_review["人工等级"] == "低"
    assert new_review["签字时间"]

    # 新意见另行办理后，原签发版仍指向原签字和原等级。
    archived_after_new = issuance.get_snapshot(101, 1)
    old_human = archived_after_new["snapshot"]["citations"][0]["human_signature"]
    assert old_human["review_id"] == 101
    assert old_human["conclusion"] == "中"


def test_withdrawal_first_blocks_issue_and_adoption_of_new_opinion_allows_reissue(isolated_store):
    issuance = RiskReportIssuanceService()
    review = ReviewService()

    withdrawn, _ = review.withdraw_opinion(101, reason="同步办理撤回", evidence=["race.pdf"], actor="林审")
    assert withdrawn["status"] == "已撤回"

    blocked = issuance.issue_report(101, actor="沈签发")
    assert blocked["ok"] is False
    assert blocked["conflict_code"] == "ISSUANCE_BLOCKED"
    assert blocked["blockers"][0]["code"] == "ADOPTED_OPINION_NOT_EFFECTIVE"
    assert blocked["next_action"]["type"] == "register_followup_and_adopt"

    report = isolated_store.find("report", 101)
    assert report["status"] == "签发受阻"
    assert report["conflicts"]

    new_review, missing = review.create_followup_opinion(
        _followup_values(code="REV-SCENE-C001-H02", level="中"),
        actor="林审",
    )
    assert missing == [] and new_review is not None

    adopted = issuance.adopt_review(101, "REF-SCENE-001", new_review["id"], actor="沈签发")
    assert adopted["ok"] is True
    assert adopted["reference"]["human_source_id"] == new_review["id"]
    assert adopted["reference"]["final_level"] == "中"

    reissued = issuance.issue_report(101, actor="沈签发", remark="新意见已生效，重新签发")
    assert reissued["ok"] is True
    citation = reissued["snapshot"]["citations"][0]
    assert citation["human_signature"]["review_id"] == new_review["id"]
    assert citation["human_signature"]["review_code"] == "REV-SCENE-C001-H02"
    assert citation["human_signature"]["conclusion"] == "中"

    report = isolated_store.find("report", 101)
    assert report["reference_history"][-1]["old_review_id"] == 101
    assert report["reference_history"][-1]["new_review_id"] == new_review["id"]


def test_unresolved_clause_without_handling_blocks_issuance(isolated_store):
    issuance = RiskReportIssuanceService()
    with isolated_store.edit("report"):
        report = isolated_store.find("report", 101)
        pending_ref = next(ref for ref in report["references"] if ref["reference_id"] == "REF-SCENE-002")
        pending_ref["missing_handling"] = ""
        report["缺项处理规则"] = ""

    result = issuance.issue_report(101)
    assert result["ok"] is False
    codes = {blocker["code"] for blocker in result["blockers"]}
    assert "MISSING_HANDLING" in codes
    assert isolated_store.find("report", 101)["issuance_versions"] == []


def test_concurrent_issue_and_withdraw_never_produces_inconsistent_snapshot(isolated_store):
    issuance = RiskReportIssuanceService()
    review = ReviewService()

    with ThreadPoolExecutor(max_workers=2) as executor:
        issue_future = executor.submit(
            lambda: issuance.issue_report(101, actor="并发签发人", remark="并发签发")
        )
        withdraw_future = executor.submit(
            review.withdraw_opinion,
            101,
            reason="并发撤回",
            evidence=["concurrent.pdf"],
            actor="林审",
        )
        issue_result = issue_future.result(timeout=30)
        withdrawn, _ = withdraw_future.result(timeout=30)

    assert withdrawn["status"] == "已撤回"
    if issue_result["ok"]:
        # 签发事务先提交：快照必须证明引用意见在签发时仍为已确认。
        human = issue_result["snapshot"]["citations"][0]["human_signature"]
        assert human["review_id"] == 101
        assert human["status_at_issuance"] == "已确认"
        assert issue_result["report"]["status"] == "已签发"
        archived = issuance.get_snapshot(101, 1)
        assert archived is not None
    else:
        # 撤回事务先提交：签发必须明确受阻并给出再次办理入口。
        assert issue_result["conflict_code"] == "ISSUANCE_BLOCKED"
        assert issue_result["next_action"]["type"] == "register_followup_and_adopt"
        assert isolated_store.find("report", 101)["status"] == "签发受阻"


def test_generic_resource_actions_delegate_to_issuance_rules(isolated_store):
    report_service = SERVICES["report"]
    review_service = SERVICES["review"]

    report, message = report_service.run_action(101, "正式签发", actor="通用动作")
    assert report is not None
    assert report["status"] == "已签发"
    assert report["issuance_versions"][0]["version"] == "V1"
    assert "已正式签发" in message

    review, message = review_service.run_action(
        101,
        "撤回记录",
        remark="通用动作撤回",
        actor="林审",
        metadata={"reason": "通用接口留存撤回依据", "evidence": ["generic.pdf"]},
    )
    assert review is not None
    assert review["status"] == "已撤回"
    assert review["withdraw_reason"] == "通用接口留存撤回依据"
    assert review["withdraw_evidence"] == ["generic.pdf"]
    assert review["cited_in_issued_versions"][0]["version"] == "V1"

    snapshot = RiskReportIssuanceService().get_snapshot(101, 1)
    assert snapshot["snapshot"]["citations"][0]["human_signature"]["conclusion"] == "中"


def test_app_registers_issuance_routes():
    from app.main import app

    paths = set(app.openapi()["paths"])
    assert "/api/report-issuance/worklist" in paths
    assert "/api/report-issuance/reports/{report_id}/issue" in paths
    assert "/api/report-issuance/reviews/{review_id}/withdraw" in paths
    assert "/api/report-issuance/reviews/follow-up" in paths
    assert "/api/report-issuance/reports/{report_id}/adopt-review" in paths


def test_router_handlers_complete_workflow(isolated_store):
    worklist = router_worklist()
    assert worklist["stats"]["preview"]["grade_counts"]["中"] == 1

    issue = router_issue_report(101, IssuePayload(actor="API签发"))
    assert issue["ok"] is True
    assert issue["snapshot"]["version"] == "V1"

    withdraw = router_withdraw_review(
        101,
        WithdrawOpinionPayload(reason="API 撤回留痕", evidence=["api.pdf"], actor="林审"),
    )
    assert withdraw.ok is True
    assert withdraw.entry is not None
    assert withdraw.entry["status"] == "已撤回"

    snapshot = router_report_snapshot(101, 1)
    citation = snapshot["snapshot"]["citations"][0]
    assert citation["human_signature"]["review_id"] == 101
    assert citation["human_signature"]["conclusion"] == "中"
