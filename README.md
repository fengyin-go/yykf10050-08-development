# 合同审查台

本地NLP模型根据合同条款段落判断风险级别与缺失条款，展示判断依据并将模糊条款交给人工复核。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/views/ReportIssuanceView.vue  签发版风险报告专用核对/签发台
│   ├── src/components/GradeBadge.vue     高/中/低等级标识
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/report_issuance.py   签发版报告专用接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/issuance.py        签发核对、快照、冲突与再办理
│   ├── app/services/base.py     共享服务骨架
│   ├── app/scenario.py          签发演练标准场景
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 合同登记 | `contract` | 合同 | 合同编号、合同名称、签约主体 |
| 条款抽取 | `clause` | 条款 | 条款编号、条款内容、条款分类 |
| 风险模型 | `risk_model` | 风险模型 | 模型版本、训练样本、准确率值 |
| 风险评估 | `risk_result` | 风险评估 | 评估编号、条款编号、风险等级 |
| 人工复核 | `review` | 人工复核 | 复核编号、原评估结果、复核意见 |
| 条款模板 | `template` | 条款模板 | 模板名称、条款分类、标准表述 |
| 缺失条款 | `gap` | 缺失条款 | 合同编号、缺失类型、影响程度 |
| 签约主体 | `party` | 签约主体 | 主体名称、信用等级、历史纠纷 |
| 期限管理 | `deadline` | 期限 | 期限编号、起算日期、截止日期 |
| 修订记录 | `amendment` | 修订记录 | 修订编号、修订内容、修订原因 |
| 关键词库 | `keyword` | 关键词 | 关键词、风险权重、匹配模式 |
| 训练样本 | `train_data` | 训练样本 | 样本编号、条款原文、标注结果 |
| 版本比对 | `compare` | 版本比对 | 比对编号、源版本号、目标版本 |
| 法规库 | `statute` | 法规 | 法规编号、法规名称、发布单位 |
| 纠错反馈 | `feedback` | 纠错 | 纠错编号、原预测项、正确结果 |
| 义务矩阵 | `obligation` | 义务矩阵 | 义务编号、责任主体、义务内容 |
| 违约金条款 | `penalty` | 违约金 | 条款编号、触发条件、计算方式 |
| 历史合同 | `history` | 历史合同 | 合同编号、合同摘要、履行状态 |
| 批量审核 | `batch` | 批量审核 | 批次编号、合同数量、审核进度 |
| 审核报告 | `report` | 审核报告 | 报告编号、合同编号、风险汇总 |

## 签发版风险报告

访问前端 `/report`（或 `/report-issuance`）进入专用签发台。标准场景在首次初始化数据库时写入固定编号：

- 报告：`RPT-SCENE-2026-001`（数据库记录 id `101`，状态 `待签发`）。
- 同一争议 `DISP-SCENE-C001` 引用两份来源：
  - 机器初评 `RISK-SCENE-C001-M01`：原始等级 `高`、分数 `0.93`，页面始终可查看原始高分；
  - 人工已签字意见 `REV-SCENE-C001-H01`：状态 `已确认`、结论 `中`、签字人 `林审`，拟签发统计采用人工等级 `中`。
- 未决争议 `DISP-SCENE-C002` 对应 `REV-SCENE-C002-H01`，没有最终结论；报告写明缺项处理，签发时排除在统计之外。

流转与留痕规则：

1. `待签发` 报告执行 `POST /api/report-issuance/reports/{id}/issue` 后进入 `已签发`，生成不可覆盖的 `V1/V2...` 快照。
2. 快照逐条保存机器来源、实际引用的人工复核编号、签字人、签发时状态、当时等级和统计口径；可通过 `GET /api/report-issuance/reports/{id}/versions/{version_no}` 回查。
3. 已采纳人工意见可通过 `POST /api/report-issuance/reviews/{review_id}/withdraw` 撤回，必须保存原因和证据；撤回只改变当前有效性，不溯及已签发快照。
4. 撤回或补证后的新意见通过 `POST /api/report-issuance/reviews/follow-up` 另行办理；若报告仍在待签发/签发受阻，可调用 `POST /api/report-issuance/reports/{id}/adopt-review` 重新引用并再次签发。
5. 若撤回事务先于签发提交，签发返回 `ISSUANCE_BLOCKED` 和 `register_followup_and_adopt` 再次办理入口；SQLite `BEGIN IMMEDIATE` 写事务保证“签发”和“撤回”并发办理时只有一种提交顺序，不会生成引用失效意见的签发快照。

主要接口：

```bash
curl http://127.0.0.1:8000/api/report-issuance/worklist
curl http://127.0.0.1:8000/api/report-issuance/reports/101
curl -X POST http://127.0.0.1:8000/api/report-issuance/reports/101/issue \
  -H 'Content-Type: application/json' -d '{"actor":"沈签发","remark":"核对通过"}'
curl -X POST http://127.0.0.1:8000/api/report-issuance/reviews/101/withdraw \
  -H 'Content-Type: application/json' -d '{"reason":"申请人申请撤回","evidence":["撤回申请.pdf"]}'
```

签发流程回归测试：

```bash
cd backend
WORKBENCH_DB=/tmp/report-issuance-tests.sqlite3 .venv/bin/python -m pytest tests/test_report_issuance.py -q
```

## 约定

- 除 `/report` 使用 `ReportIssuanceView.vue` 外，其余模块共享 `frontend/src/views/WorkbenchView.vue|tsx` 和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中；签发跨模块规则位于 `app/services/issuance.py`。
- 通用列表接口统一返回 `{ items, total, page, size }`，通用动作接口统一返回 `{ ok, message }`；签发专用接口返回核对详情、快照或带 `conflict_code/next_action` 的办理结果。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
