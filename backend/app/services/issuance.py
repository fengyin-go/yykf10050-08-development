"""签发版风险报告领域服务。

核心规则：
- 拟签发报告按“争议条款”汇总机器初评和人工意见；
- 只有状态为已确认且有等级结论的人工意见，才能作为生效人工等级进入统计；
- 未决争议必须有清楚的缺项处理，并从签发统计中排除；
- 正式签发时冻结不可变快照，记录实际引用的签字意见和当时等级；
- 引用意见在签发后撤回，不溯及已签发快照；签发前冲突则给出再次办理入口。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any
from uuid import uuid4

from app.domain import normalize_grade, now_iso
from app.store import store


class RiskReportIssuanceService:
    MODULE = "report"

    # ------------------------------------------------------------------
    # 查询与核对
    # ------------------------------------------------------------------

    def worklist(self, status: str | None = None) -> dict[str, Any]:
        cases: list[dict[str, Any]] = []
        for report in store.rows("report"):
            if not report.get("references"):
                continue
            detail = self.assemble_report(report)
            cases.append(self._worklist_item(report, detail))
        if status:
            cases = [case for case in cases if case.get("status") == status]

        pending_cases = [
            case for case in cases
            if case.get("status") in {"草稿", "待确认", "待签发", "签发受阻"}
        ]
        issued_cases = [case for case in cases if case.get("status") == "已签发"]
        all_versions = [
            version
            for report in store.rows("report")
            for version in report.get("issuance_versions", []) or []
            if report.get("references")
        ]
        latest_versions = self._latest_versions_by_report(store.rows("report"))

        checklist: list[dict[str, Any]] = []
        unresolved: list[dict[str, Any]] = []
        conflicts: list[dict[str, Any]] = []
        effective_human_ids: set[int] = set()

        for case in pending_cases:
            for item in case.get("items", []):
                base = {
                    "report_id": case["id"],
                    "report_no": case["报告编号"],
                    "report_status": case["status"],
                    "reference_id": item.get("reference_id"),
                    "dispute_id": item.get("dispute_id"),
                    "clause_no": item.get("clause_no"),
                    "clause_name": item.get("clause_name"),
                }
                if item.get("included_in_stats") and item.get("grade_source") == "人工生效意见":
                    human = item.get("human") or {}
                    if human.get("id") is not None:
                        effective_human_ids.add(int(human["id"]))
                    checklist.append(
                        {
                            **base,
                            "confirmation_type": "人工复核确认",
                            "review_id": human.get("id"),
                            "review_code": human.get("code"),
                            "conclusion": item.get("final_level"),
                            "actor": human.get("actor"),
                            "signed_at": human.get("signed_at"),
                            "counted_in_pending_stats": True,
                        }
                    )
                elif item.get("resolution_status") == "unresolved":
                    unresolved.append(
                        {
                            **base,
                            "reason": item.get("missing_reason") or (item.get("human") or {}).get("status"),
                            "handling": item.get("effective_missing_handling"),
                            "counted_in_stats": False,
                        }
                    )
                if item.get("conflict_code"):
                    conflicts.append({**base, "conflict_code": item["conflict_code"],
                                      "message": item.get("conflict_message")})

        preview_stats = self._aggregate_statistics(
            [case["statistics"] for case in pending_cases]
        )
        issued_latest_stats = self._aggregate_statistics(
            [version.get("statistics") or {} for version in latest_versions]
        )
        issued_all_stats = self._aggregate_statistics(
            [version.get("statistics") or {} for version in all_versions]
        )

        return {
            "items": cases,
            "checklist": checklist,
            "unresolved_items": unresolved,
            "conflicts": conflicts,
            "stats": {
                "pending_report_count": sum(case.get("status") == "待签发" for case in cases),
                "blocked_report_count": sum(case.get("status") == "签发受阻" for case in cases),
                "draft_report_count": sum(case.get("status") in {"草稿", "待确认"} for case in cases),
                "issued_report_count": len(issued_cases),
                "issued_version_count": len(all_versions),
                "effective_human_opinion_count": len(effective_human_ids),
                "unresolved_dispute_count": len(unresolved),
                "preview": preview_stats,
                "issued_latest": issued_latest_stats,
                "issued_all_versions": issued_all_stats,
            },
        }

    def get_detail(self, report_id: int) -> dict[str, Any] | None:
        report = store.find("report", report_id)
        if report is None:
            return None
        return self.assemble_report(report)

    def get_snapshot(self, report_id: int, version_no: int) -> dict[str, Any] | None:
        report = store.find("report", report_id)
        if report is None:
            return None
        for version in report.get("issuance_versions", []) or []:
            if int(version.get("version_no", 0)) == version_no:
                return {"report": report, "snapshot": version}
        return None

    def assemble_report(self, report: dict[str, Any]) -> dict[str, Any]:
        items = [self.resolve_reference(ref, report) for ref in report.get("references", []) or []]
        statistics = self.build_statistics(items)
        return {
            "id": report.get("id"),
            "report": deepcopy(report),
            "items": items,
            "statistics": statistics,
            "versions": deepcopy(report.get("issuance_versions", []) or []),
            "conflicts": deepcopy(report.get("conflicts", []) or []),
        }

    def resolve_reference(
        self,
        reference: dict[str, Any],
        report: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        item = deepcopy(reference)
        machine_row = self._find_source(
            "risk_result",
            reference.get("machine_source_id"),
            reference.get("machine_source_code"),
            "评估编号",
        )
        human_row = self._find_source(
            "review",
            reference.get("human_source_id"),
            reference.get("human_source_code"),
            "复核编号",
        )
        item["machine"] = self._source_view(machine_row, "machine")
        item["human"] = self._source_view(human_row, "human")

        machine_level = normalize_grade(reference.get("machine_level"))
        if item["machine"] and item["machine"].get("level"):
            machine_level = normalize_grade(item["machine"]["level"]) or machine_level
        human_level = normalize_grade(reference.get("human_level"))
        if human_row:
            human_level = (
                normalize_grade(human_row.get("人工等级"))
                or normalize_grade(human_row.get("最终结论"))
                or human_level
            )

        human_effective = bool(
            human_row
            and human_row.get("status") == "已确认"
            and human_level
            and not human_row.get("superseded_by")
        )
        item["current_machine_level"] = machine_level
        item["current_human_level"] = human_level
        item["human_effective"] = human_effective
        item["effective_missing_handling"] = (
            reference.get("missing_handling")
            or (report or {}).get("缺项处理规则")
            or (report or {}).get("缺项处理")
            or ""
        )

        explicit_missing = bool(reference.get("missing"))
        human_open_without_conclusion = bool(
            human_row
            and human_row.get("status") in {"草稿", "待确认"}
            and not human_level
        )
        has_human_slot = bool(reference.get("human_source_id") or reference.get("human_source_code"))

        if explicit_missing or human_open_without_conclusion:
            item.update(
                {
                    "final_level": None,
                    "grade_source": "未决争议",
                    "included_in_stats": False,
                    "resolution_status": "unresolved",
                    "conflict_code": None,
                    "conflict_message": None,
                }
            )
            return item

        if reference.get("adopted") and has_human_slot and not human_effective:
            current_status = (human_row or {}).get("status", "来源缺失")
            item.update(
                {
                    "final_level": None,
                    "grade_source": "已采纳意见失效",
                    "included_in_stats": False,
                    "resolution_status": "blocked",
                    "conflict_code": "ADOPTED_OPINION_NOT_EFFECTIVE",
                    "conflict_message": (
                        f"报告引用的人工意见当前状态为「{current_status}」，"
                        "签发时必须确认其仍然生效；请撤回冲突后重新办理或重新引用有效意见。"
                    ),
                }
            )
            return item

        if human_effective:
            item.update(
                {
                    "final_level": human_level,
                    "grade_source": "人工生效意见",
                    "included_in_stats": True,
                    "resolution_status": "resolved_human",
                    "conflict_code": None,
                    "conflict_message": None,
                }
            )
            return item

        if has_human_slot:
            item.update(
                {
                    "final_level": None,
                    "grade_source": "人工意见未生效",
                    "included_in_stats": False,
                    "resolution_status": "unresolved",
                    "conflict_code": None,
                    "conflict_message": None,
                }
            )
            return item

        if machine_level:
            item.update(
                {
                    "final_level": machine_level,
                    "grade_source": "机器判断",
                    "included_in_stats": True,
                    "resolution_status": "resolved_machine",
                    "conflict_code": None,
                    "conflict_message": None,
                }
            )
            return item

        item.update(
            {
                "final_level": None,
                "grade_source": "缺少结论",
                "included_in_stats": False,
                "resolution_status": "missing_conclusion",
                "conflict_code": "MISSING_FINAL_GRADE",
                "conflict_message": "该条款没有可统计的机器或人工结论。",
            }
        )
        return item

    def build_statistics(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        included = [item for item in items if item.get("included_in_stats") and item.get("final_level")]
        excluded = [item for item in items if not item.get("included_in_stats")]
        grade_counts = {"高": 0, "中": 0, "低": 0}
        source_counts: dict[str, int] = {}
        raw_machine_counts = {"高": 0, "中": 0, "低": 0}

        for item in included:
            grade = normalize_grade(item.get("final_level")) or "其他"
            grade_counts[grade] = grade_counts.get(grade, 0) + 1
            source = str(item.get("grade_source") or "未知来源")
            source_counts[source] = source_counts.get(source, 0) + 1
            machine_grade = normalize_grade(item.get("current_machine_level"))
            if machine_grade:
                raw_machine_counts[machine_grade] = raw_machine_counts.get(machine_grade, 0) + 1

        return {
            "included_count": len(included),
            "excluded_count": len(excluded),
            "grade_counts": grade_counts,
            "source_counts": source_counts,
            "raw_machine_grade_counts": raw_machine_counts,
            "included_items": [
                {
                    "reference_id": item.get("reference_id"),
                    "dispute_id": item.get("dispute_id"),
                    "clause_no": item.get("clause_no"),
                    "clause_name": item.get("clause_name"),
                    "final_level": item.get("final_level"),
                    "grade_source": item.get("grade_source"),
                    "machine_code": (item.get("machine") or {}).get("code") or item.get("machine_source_code"),
                    "human_code": (item.get("human") or {}).get("code") or item.get("human_source_code"),
                }
                for item in included
            ],
            "excluded_items": [
                {
                    "reference_id": item.get("reference_id"),
                    "dispute_id": item.get("dispute_id"),
                    "clause_no": item.get("clause_no"),
                    "clause_name": item.get("clause_name"),
                    "resolution_status": item.get("resolution_status"),
                    "reason": item.get("missing_reason") or item.get("conflict_message"),
                    "handling": item.get("effective_missing_handling"),
                    "conflict_code": item.get("conflict_code"),
                }
                for item in excluded
            ],
        }

    # ------------------------------------------------------------------
    # 签发与再次办理
    # ------------------------------------------------------------------

    def issue_report(
        self,
        report_id: int,
        *,
        actor: str | None = None,
        remark: str | None = None,
    ) -> dict[str, Any]:
        with store.edit("report"):
            report = store.find("report", report_id)
            if report is None:
                return {
                    "ok": False,
                    "message": f"审核报告 {report_id} 不存在或已归档",
                    "conflict_code": "REPORT_NOT_FOUND",
                }

            old_status = report.get("status")
            if old_status == "已签发":
                latest = (report.get("issuance_versions") or [{}])[-1]
                return {
                    "ok": False,
                    "message": "报告已正式签发，签发快照不可覆盖；请查看签发版或另行办理变更/新报告",
                    "conflict_code": "ALREADY_ISSUED",
                    "report": deepcopy(report),
                    "snapshot": deepcopy(latest),
                    "next_action": {
                        "type": "view_issued_snapshot",
                        "label": "查看已签发版本及其实际引用签字",
                    },
                }

            if old_status not in {"待签发", "签发受阻"}:
                return {
                    "ok": False,
                    "message": f"当前状态「{old_status}」不能直接正式签发，请先提交到待签发清单",
                    "conflict_code": "INVALID_ISSUANCE_STATE",
                    "report": deepcopy(report),
                    "next_action": {"type": "submit_for_issuance", "label": "提交签发"},
                }

            detail = self.assemble_report(report)
            blockers = self._collect_blockers(detail["items"])
            if blockers:
                return self._record_blocked_issuance(
                    report, blockers, actor, remark, old_status
                )

            stats = detail["statistics"]
            version_no = len(report.get("issuance_versions", []) or []) + 1
            issued_at = now_iso()
            event_id = f"evt-issue-{uuid4().hex[:12]}"
            operator = actor or str(report.get("编制人") or report.get("负责人") or "当前签发人")

            citations = [self._build_citation(item) for item in detail["items"]]
            snapshot = {
                "version_no": version_no,
                "version": f"V{version_no}",
                "issued_at": issued_at,
                "actor": operator,
                "remark": remark or "",
                "report_id": report.get("id"),
                "report_no": report.get("报告编号"),
                "contract_no": report.get("合同编号"),
                "report_type": report.get("报告类型") or "审核报告",
                "statistics": deepcopy(stats),
                "items": deepcopy(detail["items"]),
                "citations": citations,
                "missing_items": deepcopy(stats.get("excluded_items", [])),
                "audit_event_id": event_id,
            }
            report.setdefault("issuance_versions", []).append(snapshot)
            report["status"] = "已签发"
            report["pending"] = False
            report["abnormal"] = False
            report["current_version"] = snapshot["version"]
            report["issued_at"] = issued_at
            report["issuance_statistics"] = deepcopy(stats)
            report.setdefault("audit_trail", []).append(
                {
                    "id": event_id,
                    "at": issued_at,
                    "action": "正式签发",
                    "from_status": old_status,
                    "to_status": "已签发",
                    "actor": operator,
                    "remark": remark or "签发版风险报告固化引用来源和当时等级",
                    "detail": {
                        "version": snapshot["version"],
                        "grade_counts": stats["grade_counts"],
                        "included_count": stats["included_count"],
                        "excluded_count": stats["excluded_count"],
                    },
                }
            )
            return {
                "ok": True,
                "message": (
                    f"报告 {report.get('报告编号')} 已正式签发，{snapshot['version']} "
                    "已固化实际引用的机器来源、人工签字和当时等级"
                ),
                "report": deepcopy(report),
                "snapshot": deepcopy(snapshot),
                "statistics": deepcopy(stats),
            }

    def adopt_review(
        self,
        report_id: int,
        reference_id: str,
        review_id: int,
        *,
        actor: str | None = None,
        remark: str | None = None,
    ) -> dict[str, Any]:
        with store.edit("report"):
            report = store.find("report", report_id)
            if report is None:
                return {"ok": False, "message": f"审核报告 {report_id} 不存在", "conflict_code": "REPORT_NOT_FOUND"}
            if report.get("status") == "已签发":
                return {
                    "ok": False,
                    "message": "已签发报告的历史版本不能被替换；新意见请另行办理，原签发版继续有效可查",
                    "conflict_code": "REPORT_ALREADY_ISSUED",
                    "report": deepcopy(report),
                }
            reference = next(
                (ref for ref in report.get("references", []) or [] if ref.get("reference_id") == reference_id),
                None,
            )
            if reference is None:
                return {"ok": False, "message": f"报告中没有引用项 {reference_id}", "conflict_code": "REFERENCE_NOT_FOUND"}

            review = store.find("review", review_id)
            if review is None:
                return {"ok": False, "message": f"人工复核 {review_id} 不存在", "conflict_code": "REVIEW_NOT_FOUND"}
            grade = normalize_grade(review.get("人工等级") or review.get("最终结论"))
            if review.get("status") != "已确认" or not grade:
                return {
                    "ok": False,
                    "message": "只能重新引用已签字生效且有明确等级结论的人工意见",
                    "conflict_code": "REVIEW_NOT_EFFECTIVE",
                    "review": deepcopy(review),
                }
            if reference.get("dispute_id") and review.get("争议编号") and str(reference["dispute_id"]) != str(review["争议编号"]):
                return {
                    "ok": False,
                    "message": "新人工意见与报告引用的争议编号不一致，不能跨争议引用",
                    "conflict_code": "DISPUTE_MISMATCH",
                }

            old_review_id = reference.get("human_source_id")
            old_review_code = reference.get("human_source_code")
            old_status = report.get("status")
            event_at = now_iso()
            operator = actor or str(report.get("负责人") or "当前签发人")
            history = {
                "id": f"ref-history-{uuid4().hex[:12]}",
                "at": event_at,
                "action": "重新引用人工意见",
                "reference_id": reference_id,
                "old_review_id": old_review_id,
                "old_review_code": old_review_code,
                "new_review_id": review.get("id"),
                "new_review_code": review.get("复核编号"),
                "new_level": grade,
                "actor": operator,
                "remark": remark or "撤回/补证后改引新的生效人工意见",
            }
            report.setdefault("reference_history", []).append(history)

            reference["human_source_id"] = review.get("id")
            reference["human_source_code"] = review.get("复核编号")
            reference["human_level"] = grade
            reference["human_status"] = review.get("status")
            reference["adopted"] = True
            reference["final_level"] = grade
            reference["grade_source"] = "人工生效意见"
            reference["included_in_stats"] = True
            reference["missing"] = False
            reference["resolved_after_conflict_at"] = event_at

            report["status"] = "待签发"
            report["pending"] = True
            report.setdefault("audit_trail", []).append(
                {
                    "id": history["id"],
                    "at": event_at,
                    "action": "重新引用人工意见",
                    "from_status": old_status,
                    "to_status": "待签发",
                    "actor": operator,
                    "remark": history["remark"],
                    "detail": {"reference_id": reference_id, "history": deepcopy(history)},
                }
            )
            return {
                "ok": True,
                "message": f"已将 {reference_id} 重新引用到 {review.get('复核编号')}（{grade}），可再次正式签发",
                "report": deepcopy(report),
                "reference": deepcopy(reference),
                "history": deepcopy(history),
            }

    # ------------------------------------------------------------------
    # 内部辅助
    # ------------------------------------------------------------------

    def _worklist_item(self, report: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any]:
        stats = detail["statistics"]
        blocked = [item for item in detail["items"] if item.get("conflict_code")]
        return {
            "id": report.get("id"),
            "报告编号": report.get("报告编号"),
            "合同编号": report.get("合同编号"),
            "合同名称": report.get("合同名称"),
            "status": report.get("status"),
            "pending": report.get("pending", True),
            "负责人": report.get("负责人"),
            "编制人": report.get("编制人"),
            "附注": report.get("附注"),
            "缺项处理规则": report.get("缺项处理规则"),
            "reference_count": len(detail["items"]),
            "included_count": stats["included_count"],
            "excluded_count": stats["excluded_count"],
            "grade_counts": stats["grade_counts"],
            "source_counts": stats["source_counts"],
            "raw_machine_grade_counts": stats["raw_machine_grade_counts"],
            "conflict_count": len(blocked),
            "conflict_codes": sorted({item["conflict_code"] for item in blocked if item.get("conflict_code")}),
            "current_version": report.get("current_version"),
            "issued_at": report.get("issued_at"),
            "items": detail["items"],
            "statistics": stats,
            "versions": detail["versions"],
        }

    def _find_source(
        self,
        module: str,
        source_id: Any,
        source_code: Any,
        code_field: str,
    ) -> dict[str, Any] | None:
        rows = store.rows(module)
        if source_id not in (None, ""):
            try:
                target_id = int(source_id)
            except (TypeError, ValueError):
                target_id = None
            if target_id is not None:
                row = next((item for item in rows if item.get("id") == target_id), None)
                if row is not None:
                    return row
        if source_code:
            return next(
                (item for item in rows if str(item.get(code_field, "")) == str(source_code)),
                None,
            )
        return None

    @staticmethod
    def _source_view(row: dict[str, Any] | None, kind: str) -> dict[str, Any] | None:
        if row is None:
            return None
        if kind == "machine":
            code_field = "评估编号"
            level = normalize_grade(row.get("机器等级") or row.get("风险等级"))
            raw_level = row.get("机器原始等级") or row.get("风险等级")
            actor = row.get("负责人")
            signed_at = row.get("评估时间") or row.get("created_at")
        else:
            code_field = "复核编号"
            level = normalize_grade(row.get("人工等级") or row.get("最终结论"))
            raw_level = row.get("最终结论") or row.get("人工等级")
            actor = row.get("签字人") or row.get("负责人")
            signed_at = row.get("签字时间")
        return {
            "id": row.get("id"),
            "code": row.get(code_field),
            "kind": kind,
            "status": row.get("status"),
            "level": level,
            "raw_level": raw_level,
            "score": row.get("机器分数", row.get("置信度值")) if kind == "machine" else None,
            "actor": actor,
            "signed_at": signed_at,
            "opinion": row.get("复核意见") or row.get("附注"),
            "basis": row.get("复核依据") or row.get("判断依据"),
            "evidence": row.get("证据") or [],
            "withdraw_reason": row.get("withdraw_reason"),
            "withdrawn_at": row.get("withdrawn_at"),
            "withdrawn_by": row.get("withdrawn_by"),
            "missing_materials": row.get("缺少材料"),
            "audit_trail": row.get("audit_trail") or [],
        }

    @staticmethod
    def _build_citation(item: dict[str, Any]) -> dict[str, Any]:
        machine = item.get("machine") or {}
        human = item.get("human") or {}
        return {
            "reference_id": item.get("reference_id"),
            "dispute_id": item.get("dispute_id"),
            "clause_no": item.get("clause_no"),
            "clause_name": item.get("clause_name"),
            "included_in_stats": bool(item.get("included_in_stats")),
            "final_level": item.get("final_level"),
            "grade_source": item.get("grade_source"),
            "machine_source": {
                "source_id": machine.get("id") or item.get("machine_source_id"),
                "source_code": machine.get("code") or item.get("machine_source_code"),
                "level_at_issuance": normalize_grade(item.get("current_machine_level") or item.get("machine_level")),
                "raw_level": machine.get("raw_level") or item.get("machine_level"),
                "score": machine.get("score") or item.get("machine_score"),
                "status_at_issuance": machine.get("status"),
            },
            "human_signature": (
                {
                    "review_id": human.get("id") or item.get("human_source_id"),
                    "review_code": human.get("code") or item.get("human_source_code"),
                    "conclusion": item.get("final_level") if item.get("grade_source") == "人工生效意见" else human.get("level"),
                    "status_at_issuance": human.get("status"),
                    "signer": human.get("actor"),
                    "signed_at": human.get("signed_at"),
                    "signature": human.get("actor"),
                    "evidence": human.get("evidence") or [],
                }
                if item.get("grade_source") == "人工生效意见"
                else None
            ),
            "exclusion": (
                {
                    "reason": item.get("missing_reason") or item.get("conflict_message"),
                    "handling": item.get("effective_missing_handling"),
                    "conflict_code": item.get("conflict_code"),
                }
                if not item.get("included_in_stats")
                else None
            ),
        }

    @staticmethod
    def _collect_blockers(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        blockers: list[dict[str, Any]] = []
        for item in items:
            if item.get("conflict_code"):
                blockers.append(
                    {
                        "reference_id": item.get("reference_id"),
                        "clause_no": item.get("clause_no"),
                        "code": item["conflict_code"],
                        "message": item.get("conflict_message"),
                    }
                )
            if item.get("resolution_status") == "unresolved" and not item.get("effective_missing_handling"):
                blockers.append(
                    {
                        "reference_id": item.get("reference_id"),
                        "clause_no": item.get("clause_no"),
                        "code": "MISSING_HANDLING",
                        "message": "未决争议缺少清楚的缺项处理说明，不能签发",
                    }
                )
        return blockers

    def _record_blocked_issuance(
        self,
        report: dict[str, Any],
        blockers: list[dict[str, Any]],
        actor: str | None,
        remark: str | None,
        old_status: str | None,
    ) -> dict[str, Any]:
        event_at = now_iso()
        operator = actor or str(report.get("负责人") or "当前签发人")
        conflict = {
            "id": f"conflict-{uuid4().hex[:12]}",
            "at": event_at,
            "action": "正式签发",
            "result": "blocked",
            "actor": operator,
            "remark": remark or "",
            "blockers": blockers,
            "next_action": self._next_action(blockers),
        }
        report["status"] = "签发受阻"
        report["pending"] = True
        report.setdefault("conflicts", []).append(conflict)
        report.setdefault("audit_trail", []).append(
            {
                "id": conflict["id"],
                "at": event_at,
                "action": "正式签发",
                "from_status": old_status,
                "to_status": "签发受阻",
                "actor": operator,
                "remark": "签发核对发现冲突或缺项，已给出再次办理入口",
                "detail": {"blockers": blockers},
            }
        )
        return {
            "ok": False,
            "message": "签发核对未通过：存在证据冲突或缺少缺项处理，请按再次办理入口处理",
            "conflict_code": "ISSUANCE_BLOCKED",
            "blockers": blockers,
            "next_action": conflict["next_action"],
            "report": deepcopy(report),
        }

    @staticmethod
    def _next_action(blockers: list[dict[str, Any]]) -> dict[str, Any]:
        for blocker in blockers:
            if blocker.get("code") == "ADOPTED_OPINION_NOT_EFFECTIVE":
                return {
                    "type": "register_followup_and_adopt",
                    "label": "补充新证据并办理新的人工复核，再重新引用后签发",
                    "reference_id": blocker.get("reference_id"),
                    "clause_no": blocker.get("clause_no"),
                }
            if blocker.get("code") == "MISSING_HANDLING":
                return {
                    "type": "add_missing_handling",
                    "label": "补全未决条款的缺项处理说明后再次签发",
                    "reference_id": blocker.get("reference_id"),
                    "clause_no": blocker.get("clause_no"),
                }
        return {"type": "recheck_issuance", "label": "核对来源和统计后再次办理签发"}

    @staticmethod
    def _latest_versions_by_report(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
        latest: list[dict[str, Any]] = []
        for report in reports:
            versions = report.get("issuance_versions", []) or []
            if versions:
                latest.append(versions[-1])
        return latest

    @staticmethod
    def _aggregate_statistics(stat_list: list[dict[str, Any]]) -> dict[str, Any]:
        grade_counts = {"高": 0, "中": 0, "低": 0}
        source_counts: dict[str, int] = {}
        raw_machine_counts = {"高": 0, "中": 0, "低": 0}
        included = excluded = 0
        for stats in stat_list:
            if not stats:
                continue
            included += int(stats.get("included_count", 0) or 0)
            excluded += int(stats.get("excluded_count", 0) or 0)
            for grade, count in (stats.get("grade_counts") or {}).items():
                grade_counts[grade] = grade_counts.get(grade, 0) + int(count or 0)
            for source, count in (stats.get("source_counts") or {}).items():
                source_counts[source] = source_counts.get(source, 0) + int(count or 0)
            for grade, count in (stats.get("raw_machine_grade_counts") or {}).items():
                raw_machine_counts[grade] = raw_machine_counts.get(grade, 0) + int(count or 0)
        return {
            "included_count": included,
            "excluded_count": excluded,
            "grade_counts": grade_counts,
            "source_counts": source_counts,
            "raw_machine_grade_counts": raw_machine_counts,
        }
