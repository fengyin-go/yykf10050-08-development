"""签发版风险报告的标准演练场景。

场景围绕同一条争议条款保留两类来源：
1. 风险模型的机器初评（原始高分可查）；
2. 人工已签字、已生效并被拟签发报告引用的复核结论。

另设一条尚无结论的未决争议，用于验证缺项处理和签发统计排除规则。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

SCENARIO_CONTRACT_NO = "CONT-SCENE-2026-001"
SCENARIO_REPORT_ID = 101
SCENARIO_MACHINE_HIGH_ID = 101
SCENARIO_MACHINE_PENDING_ID = 102
SCENARIO_HUMAN_SIGNED_ID = 101
SCENARIO_HUMAN_UNRESOLVED_ID = 102

SCENARIO_RISK_ROWS: list[dict[str, Any]] = [
    {
        "id": SCENARIO_MACHINE_HIGH_ID,
        "status": "已确认",
        "pending": False,
        "abnormal": False,
        "评估编号": "RISK-SCENE-C001-M01",
        "条款编号": "CL-SCENE-C001",
        "风险等级": "高",
        "置信度值": "0.93",
        "负责人": "本地NLP模型",
        "附注": "机器初评：逾期付款违约金条款，原始高风险分 0.93；人工复核已核定为中。",
        "合同编号": SCENARIO_CONTRACT_NO,
        "合同名称": "智慧城市运维服务合同（签发演练）",
        "条款名称": "逾期付款违约金",
        "争议编号": "DISP-SCENE-C001",
        "来源类型": "机器初评",
        "来源系统": "合同审查台 NLP risk-2.4.1",
        "模型版本": "nlp-risk-2.4.1",
        "机器等级": "高",
        "机器原始等级": "高",
        "机器分数": 0.93,
        "判断依据": [
            "约定日千分之五违约金，折算年化显著高于常见资金成本口径",
            "现有文本未体现违约金过高时的司法酌减空间",
        ],
        "证据": [
            {
                "type": "model_output",
                "ref": "MODEL-RUN-20261204-001",
                "summary": "模型输出高风险，置信度 0.93，命中违约金过高规则。",
            }
        ],
        "audit_trail": [
            {
                "id": "evt-scene-risk-101-confirm",
                "at": "2026-12-04T09:10:00+08:00",
                "action": "评估确认",
                "from_status": "待确认",
                "to_status": "已确认",
                "actor": "算法员-高源",
                "remark": "机器初评结果入库，保留原始高分。",
            }
        ],
    },
    {
        "id": SCENARIO_MACHINE_PENDING_ID,
        "status": "已确认",
        "pending": False,
        "abnormal": False,
        "评估编号": "RISK-SCENE-C002-M01",
        "条款编号": "CL-SCENE-C002",
        "风险等级": "高",
        "置信度值": "0.88",
        "负责人": "本地NLP模型",
        "附注": "机器初评：单方解除与免责条款；人工争议尚未形成结论。",
        "合同编号": SCENARIO_CONTRACT_NO,
        "合同名称": "智慧城市运维服务合同（签发演练）",
        "条款名称": "单方解除与免责范围",
        "争议编号": "DISP-SCENE-C002",
        "来源类型": "机器初评",
        "来源系统": "合同审查台 NLP risk-2.4.1",
        "模型版本": "nlp-risk-2.4.1",
        "机器等级": "高",
        "机器原始等级": "高",
        "机器分数": 0.88,
        "判断依据": [
            "免责条款表述宽泛，可能排除系统中断导致的主要违约责任",
            "缺少履约通知和故障责任边界材料",
        ],
        "证据": [
            {
                "type": "model_output",
                "ref": "MODEL-RUN-20261204-002",
                "summary": "模型输出高风险，置信度 0.88，提示免责范围争议。",
            }
        ],
        "audit_trail": [
            {
                "id": "evt-scene-risk-102-confirm",
                "at": "2026-12-04T09:12:00+08:00",
                "action": "评估确认",
                "from_status": "待确认",
                "to_status": "已确认",
                "actor": "算法员-高源",
                "remark": "机器判断仅作为来源保留，最终等级待人工核定。",
            }
        ],
    },
]

SCENARIO_REVIEW_ROWS: list[dict[str, Any]] = [
    {
        "id": SCENARIO_HUMAN_SIGNED_ID,
        "status": "已确认",
        "pending": False,
        "abnormal": False,
        "复核编号": "REV-SCENE-C001-H01",
        "原评估结果": "RISK-SCENE-C001-M01｜机器高风险 0.93",
        "复核意见": (
            "日千分之五违约金约定明显偏高；履约记录显示采购人存在迟延付款，"
            "且依据《民法典》第五百八十五条，违约金可请求法院或仲裁机构酌减。"
            "综合合同上下文与付款流水，核定为中风险。"
        ),
        "最终结论": "中",
        "负责人": "林审",
        "附注": "人工已签字生效意见，被 RPT-SCENE-2026-001 拟引用；撤回或变更均须留痕。",
        "合同编号": SCENARIO_CONTRACT_NO,
        "合同名称": "智慧城市运维服务合同（签发演练）",
        "条款编号": "CL-SCENE-C001",
        "条款名称": "逾期付款违约金",
        "争议编号": "DISP-SCENE-C001",
        "关联风险评估ID": SCENARIO_MACHINE_HIGH_ID,
        "关联风险评估编号": "RISK-SCENE-C001-M01",
        "意见类型": "人工复核结论",
        "人工等级": "中",
        "结论等级": "中",
        "签字人": "林审",
        "签字时间": "2026-12-04T10:32:00+08:00",
        "签署方式": "电子签名",
        "生效状态": "已生效",
        "采纳状态": "已采纳（拟签发报告引用）",
        "复核依据": [
            "合同第8.2条约定日千分之五违约金",
            "银行流水证明采购人较约定账期迟延 18 日付款",
            "《民法典》第五百八十五条关于违约金酌减的规定",
        ],
        "证据": [
            {"type": "合同条款", "ref": "CLAUSE-SCENE-C001", "summary": "逾期付款违约金条款原文"},
            {"type": "付款流水", "ref": "PAY-202611-C001", "summary": "证明对方迟延付款"},
            {"type": "法律依据", "ref": "STATUTE-CIVIL-585", "summary": "违约金过高可请求调整"},
        ],
        "audit_trail": [
            {
                "id": "evt-scene-review-101-create",
                "at": "2026-12-04T10:05:00+08:00",
                "action": "登记复核",
                "from_status": "",
                "to_status": "草稿",
                "actor": "林审",
                "remark": "针对同一违约金争议发起人工复核。",
            },
            {
                "id": "evt-scene-review-101-submit",
                "at": "2026-12-04T10:20:00+08:00",
                "action": "提交确认",
                "from_status": "草稿",
                "to_status": "待确认",
                "actor": "林审",
                "remark": "已补充合同上下文和付款流水。",
            },
            {
                "id": "evt-scene-review-101-sign",
                "at": "2026-12-04T10:32:00+08:00",
                "action": "复核确认",
                "from_status": "待确认",
                "to_status": "已确认",
                "actor": "林审",
                "remark": "电子签字生效：机器高风险复核确认为中风险。",
            },
        ],
    },
    {
        "id": SCENARIO_HUMAN_UNRESOLVED_ID,
        "status": "待确认",
        "pending": True,
        "abnormal": False,
        "复核编号": "REV-SCENE-C002-H01",
        "原评估结果": "RISK-SCENE-C002-M01｜机器高风险 0.88",
        "复核意见": (
            "免责条款是否覆盖本次系统中断损失存在争议；现有材料缺少完整履约通知、"
            "故障工单及双方往来函件，暂不能形成最终核定等级。"
        ),
        "最终结论": "",
        "负责人": "周核",
        "附注": "未决争议：等待补充证据；不得计入已签发风险统计。",
        "合同编号": SCENARIO_CONTRACT_NO,
        "合同名称": "智慧城市运维服务合同（签发演练）",
        "条款编号": "CL-SCENE-C002",
        "条款名称": "单方解除与免责范围",
        "争议编号": "DISP-SCENE-C002",
        "关联风险评估ID": SCENARIO_MACHINE_PENDING_ID,
        "关联风险评估编号": "RISK-SCENE-C002-M01",
        "意见类型": "人工复核草稿",
        "人工等级": None,
        "结论等级": None,
        "签字人": None,
        "签字时间": None,
        "生效状态": "未生效",
        "采纳状态": "未采纳（未有结论）",
        "争议状态": "未决",
        "缺少材料": ["履约通知函", "系统故障工单", "双方往来邮件"],
        "缺项处理": "单列未决争议并要求补充证据；补齐并完成人工确认前不评定最终等级、不进入签发统计。",
        "证据": [
            {"type": "初步笔录", "ref": "REVIEW-NOTE-C002-01", "summary": "争议焦点和缺证清单已记录。"}
        ],
        "audit_trail": [
            {
                "id": "evt-scene-review-102-create",
                "at": "2026-12-04T11:00:00+08:00",
                "action": "登记复核",
                "from_status": "",
                "to_status": "草稿",
                "actor": "周核",
                "remark": "同一免责争议进入人工复核。",
            },
            {
                "id": "evt-scene-review-102-submit",
                "at": "2026-12-04T11:18:00+08:00",
                "action": "提交确认",
                "from_status": "草稿",
                "to_status": "待确认",
                "actor": "周核",
                "remark": "证据不足，保持未决。",
            },
        ],
    },
]

SCENARIO_REPORT_ROWS: list[dict[str, Any]] = [
    {
        "id": SCENARIO_REPORT_ID,
        "status": "待签发",
        "pending": True,
        "abnormal": False,
        "报告编号": "RPT-SCENE-2026-001",
        "合同编号": SCENARIO_CONTRACT_NO,
        "风险汇总": (
            "本报告引用同一合同两条争议条款：CL-SCENE-C001 同时引用机器初评（高，0.93）"
            "和人工已签字意见（中，已生效），签发统计采用人工结论“中”，原始高分保留可查；"
            "CL-SCENE-C002 为未决争议，按缺项处理单列，不计入本次签发统计。"
        ),
        "建议措施": (
            "1. 对逾期付款违约金条款按中风险预留酌减与谈判预案；"
            "2. 限期补齐免责条款的履约通知、故障工单和往来函件；"
            "3. 新证据到位后另行办理人工复核，历史签发版保持可追溯。"
        ),
        "负责人": "沈签发",
        "附注": "签发演练主报告：待签发；核对统计使用生效人工中风险，并可查看机器原始高分。",
        "报告类型": "人工复核签发版风险报告",
        "合同名称": "智慧城市运维服务合同（签发演练）",
        "编制人": "沈签发",
        "编制时间": "2026-12-04T16:00:00+08:00",
        "签发状态": "待签发",
        "缺项处理规则": (
            "未有结论的争议条款不得混入已签发风险统计；应在报告中单列缺项、"
            "写明缺失材料和补证入口，待新意见另行确认后再办理后续版本。"
        ),
        "references": [
            {
                "reference_id": "REF-SCENE-001",
                "dispute_id": "DISP-SCENE-C001",
                "clause_no": "CL-SCENE-C001",
                "clause_name": "逾期付款违约金",
                "machine_source_id": SCENARIO_MACHINE_HIGH_ID,
                "machine_source_code": "RISK-SCENE-C001-M01",
                "machine_level": "高",
                "machine_score": 0.93,
                "human_source_id": SCENARIO_HUMAN_SIGNED_ID,
                "human_source_code": "REV-SCENE-C001-H01",
                "human_level": "中",
                "human_status": "已确认",
                "adopted": True,
                "final_level": "中",
                "grade_source": "人工生效意见",
                "included_in_stats": True,
                "missing": False,
            },
            {
                "reference_id": "REF-SCENE-002",
                "dispute_id": "DISP-SCENE-C002",
                "clause_no": "CL-SCENE-C002",
                "clause_name": "单方解除与免责范围",
                "machine_source_id": SCENARIO_MACHINE_PENDING_ID,
                "machine_source_code": "RISK-SCENE-C002-M01",
                "machine_level": "高",
                "machine_score": 0.88,
                "human_source_id": SCENARIO_HUMAN_UNRESOLVED_ID,
                "human_source_code": "REV-SCENE-C002-H01",
                "human_level": None,
                "human_status": "待确认",
                "adopted": False,
                "final_level": None,
                "grade_source": "未决争议",
                "included_in_stats": False,
                "missing": True,
                "missing_reason": "缺少完整履约通知、故障工单和往来函件，人工复核未形成结论。",
                "missing_handling": (
                    "单列未决争议与缺项清单；要求补充履约通知函、系统故障工单、往来邮件；"
                    "补齐并完成人工确认前暂不评级，该条不进入签发风险统计。"
                ),
                "required_evidence": ["履约通知函", "系统故障工单", "双方往来邮件"],
            },
        ],
        "reference_history": [],
        "issuance_versions": [],
        "conflicts": [],
        "audit_trail": [
            {
                "id": "evt-scene-report-101-create",
                "at": "2026-12-04T15:40:00+08:00",
                "action": "登记报告",
                "from_status": "",
                "to_status": "草稿",
                "actor": "沈签发",
                "remark": "根据风险评估和人工复核结果编制拟签发报告。",
            },
            {
                "id": "evt-scene-report-101-submit",
                "at": "2026-12-04T16:00:00+08:00",
                "action": "提交签发",
                "from_status": "草稿",
                "to_status": "待签发",
                "actor": "沈签发",
                "remark": "进入待签发核对；统计仅纳入已结论条款。",
            },
        ],
    },
]

SCENARIO_ROWS: dict[str, list[dict[str, Any]]] = {
    "risk_result": SCENARIO_RISK_ROWS,
    "review": SCENARIO_REVIEW_ROWS,
    "report": SCENARIO_REPORT_ROWS,
}

SCENARIO_IDS = {
    "risk_result": {row["id"] for row in SCENARIO_RISK_ROWS},
    "review": {row["id"] for row in SCENARIO_REVIEW_ROWS},
    "report": {row["id"] for row in SCENARIO_REPORT_ROWS},
}


def install_canonical_scenario(store: Any) -> dict[str, list[dict[str, Any]]]:
    """把标准场景按固定 ID 幂等写入指定 Store（测试和演示重置使用）。"""
    with store.edit_many(tuple(SCENARIO_ROWS)) as records_by_module:
        for module, rows in SCENARIO_ROWS.items():
            current = {int(row.get("id", 0)): row for row in records_by_module[module]}
            for row in rows:
                current[row["id"]] = deepcopy(row)
            records_by_module[module] = sorted(current.values(), key=lambda row: int(row.get("id", 0)))
    return deepcopy(SCENARIO_ROWS)
