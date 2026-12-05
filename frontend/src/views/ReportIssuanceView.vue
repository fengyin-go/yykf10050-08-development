<template>
  <section class="issuance-page" data-testid="report-issuance-page">
    <header class="page-head">
      <div>
        <h2>审核报告 · 签发版风险报告</h2>
        <p class="page-desc">
          待签发核对后推进到正式签发；签发时冻结机器初评与实际引用的人工签字。意见撤回、变更和新复核均留存依据，未决争议单列且不进入签发统计。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="refresh-worklist" type="button" @click="loadWorklist">刷新清单</button>
        <RouterLink class="btn router-btn" to="/review">前往人工复核</RouterLink>
      </div>
    </header>

    <p v-if="loading && !worklist" class="status-loading" role="status">正在读取签发清单…</p>
    <p v-if="pageError" class="alert alert-error" role="alert">{{ pageError }}</p>
    <p v-if="notice" class="alert" :class="`alert-${notice.type}`" role="status">{{ notice.text }}</p>

    <div class="stat-row issuance-stats">
      <article class="stat-card">
        <span class="stat-label">待签发报告</span>
        <strong class="stat-value" data-testid="stat-pending-reports">{{ worklist?.stats.pending_report_count ?? '—' }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">签发受阻/待处理</span>
        <strong class="stat-value warn-text" data-testid="stat-blocked-reports">{{ worklist?.stats.blocked_report_count ?? '—' }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">已签发版本</span>
        <strong class="stat-value ok-text" data-testid="stat-issued-versions">{{ worklist?.stats.issued_version_count ?? '—' }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">生效人工意见</span>
        <strong class="stat-value" data-testid="stat-effective-human">{{ worklist?.stats.effective_human_opinion_count ?? '—' }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">未决争议（不计统计）</span>
        <strong class="stat-value warn-text" data-testid="stat-unresolved">{{ worklist?.stats.unresolved_dispute_count ?? '—' }}</strong>
      </article>
    </div>

    <section class="panel">
      <div class="panel-head">
        <h3>拟签发统计核对</h3>
        <span class="muted">统计采用已生效人工结论；机器原始高分单独保留，不被覆盖</span>
      </div>
      <div class="grade-grid">
        <div v-for="grade in grades" :key="grade" class="grade-card" :class="`grade-card-${grade}`">
          <span>{{ grade }}风险 · 最终采用</span>
          <strong :data-testid="`preview-grade-${grade}`">{{ preview.grade_counts[grade] ?? 0 }}</strong>
        </div>
        <div class="grade-card machine">
          <span>机器原始高风险</span>
          <strong data-testid="preview-raw-high">{{ preview.raw_machine_grade_counts['高'] ?? 0 }}</strong>
        </div>
        <div class="grade-card excluded">
          <span>未决/缺项排除</span>
          <strong data-testid="preview-excluded">{{ preview.excluded_count }}</strong>
        </div>
      </div>
      <p class="hint-line">
        来源构成：{{ sourceText(preview.source_counts) }}；
        已签发最新版本统计：{{ gradeSummary(issuedLatest.grade_counts) }}，
        来源 {{ sourceText(issuedLatest.source_counts) }}。
      </p>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h3>报告待签发清单</h3>
        <span class="muted">风险确认结果进入本清单；未有结论的未决意见只列缺项，不计统计</span>
      </div>
      <div class="table-scroll">
        <table class="data-table issuance-table">
          <thead>
            <tr>
              <th>报告</th>
              <th>合同</th>
              <th>状态</th>
              <th>条款核定</th>
              <th>拟采用统计</th>
              <th>原始机器高分</th>
              <th>缺项/冲突</th>
              <th>签发版</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in worklist?.items ?? []"
              :key="item.id"
              :data-testid="`report-case-${item.id}`"
              :data-status="item.status"
            >
              <td>
                <strong>{{ item.报告编号 }}</strong>
                <br />
                <span class="muted small">{{ item.附注 }}</span>
              </td>
              <td>
                {{ item.合同编号 }}
                <br />
                <span class="muted small">{{ item.合同名称 }}</span>
              </td>
              <td><span class="status-pill" :class="statusClass(item.status)">{{ item.status }}</span></td>
              <td>{{ item.included_count }} 已结论 / {{ item.excluded_count }} 未决</td>
              <td>
                {{ gradeSummary(item.grade_counts) }}
                <br />
                <span class="muted small">{{ sourceText(item.source_counts) }}</span>
              </td>
              <td :data-testid="`worklist-raw-high-${item.id}`">{{ item.raw_machine_grade_counts['高'] ?? 0 }} 条高</td>
              <td>
                <span v-if="item.excluded_count" class="warn-text">{{ item.excluded_count }} 条缺项处理</span>
                <span v-if="item.conflict_count" class="error-text"> / {{ item.conflict_count }} 条冲突</span>
                <span v-if="!item.excluded_count && !item.conflict_count">—</span>
              </td>
              <td>{{ item.current_version || '未签发' }}</td>
              <td class="row-actions">
                <button
                  class="link"
                  :data-testid="`open-report-${item.id}`"
                  type="button"
                  @click="openDetail(item.id)"
                >
                  {{ item.status === '已签发' ? '查看签发版/核对' : '核对并签发' }}
                </button>
              </td>
            </tr>
            <tr v-if="!worklist || worklist.items.length === 0">
              <td colspan="9" class="empty-state">暂无签发报告数据</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="panel checklist-layout">
      <div class="checklist-column">
        <h3>风险确认结果清单</h3>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr><th>报告 / 条款</th><th>人工签字</th><th>确认等级</th><th>是否计入签发统计</th></tr>
            </thead>
            <tbody>
              <tr v-for="checklistItem in worklist?.checklist ?? []" :key="checklistItem.reference_id">
                <td>
                  {{ checklistItem.report_no }}
                  <br />
                  <span class="muted small">{{ checklistItem.clause_no }} {{ checklistItem.clause_name }}</span>
                </td>
                <td>
                  {{ checklistItem.review_code }}
                  <br />
                  <span class="muted small">{{ checklistItem.actor }} · {{ formatTime(checklistItem.signed_at) }}</span>
                </td>
                <td><GradeBadge :level="checklistItem.conclusion" /></td>
                <td><span class="ok-text">计入待签发统计</span></td>
              </tr>
              <tr v-if="!worklist || worklist.checklist.length === 0">
                <td colspan="4" class="empty-state">暂无已生效的风险确认结果</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div class="unresolved-column">
        <h3>未决争议与缺项处理</h3>
        <ul class="unresolved-list">
          <li v-for="unresolved in worklist?.unresolved_items ?? []" :key="unresolved.reference_id" data-testid="unresolved-card">
            <strong>{{ unresolved.clause_no }} · {{ unresolved.clause_name }}</strong>
            <p>{{ unresolved.reason }}</p>
            <p class="handling-line"><strong>缺项处理：</strong>{{ unresolved.handling }}</p>
            <p class="excluded-tag">该条不进入已签发风险统计</p>
          </li>
          <li v-if="!worklist || worklist.unresolved_items.length === 0" class="muted">暂无未决争议</li>
        </ul>
      </div>
    </section>

    <div v-if="detail" class="modal-backdrop" data-testid="report-detail-modal" @click.self="closeDetail">
      <div class="modal wide-modal">
        <div class="modal-head">
          <div>
            <h3>{{ detail.report['报告编号'] }} · 签发核对</h3>
            <p class="muted">
              {{ detail.report['合同编号'] }} {{ detail.report['合同名称'] }} · 当前状态：
              <span class="status-pill" :class="statusClass(detail.report.status)">{{ detail.report.status }}</span>
            </p>
          </div>
          <button class="btn ghost" type="button" @click="closeDetail">关闭</button>
        </div>

        <div v-if="detail.report['缺项处理规则']" class="callout callout-missing" data-testid="missing-policy">
          <strong>缺项处理规则：</strong>{{ detail.report['缺项处理规则'] }}
        </div>
        <div v-if="detail.report['附注']" class="callout">
          <strong>报告说明：</strong>{{ detail.report['附注'] }}
        </div>

        <div class="detail-stats">
          <div><span>拟采用等级</span><strong>{{ gradeSummary(detail.statistics.grade_counts) }}</strong></div>
          <div><span>等级来源</span><strong>{{ sourceText(detail.statistics.source_counts) }}</strong></div>
          <div><span>原始机器高分</span><strong>{{ detail.statistics.raw_machine_grade_counts['高'] ?? 0 }} 条高</strong></div>
          <div><span>排除条款</span><strong class="warn-text">{{ detail.statistics.excluded_count }}</strong></div>
        </div>

        <article
          v-for="item in detail.items"
          :key="item.reference_id"
          class="evidence-card"
          :data-testid="`evidence-${item.reference_id}`"
        >
          <div class="evidence-head">
            <div>
              <h4>{{ item.clause_no }} · {{ item.clause_name }}</h4>
              <span class="muted small">争议编号 {{ item.dispute_id }} · 引用项 {{ item.reference_id }}</span>
            </div>
            <div class="final-basis" :data-testid="`final-level-${item.reference_id}`">
              <span>最终采用</span>
              <GradeBadge v-if="item.final_level" :level="item.final_level" :test-id="`final-badge-${item.reference_id}`" />
              <strong v-else class="warn-text">未决 / 不计入</strong>
              <small>{{ item.grade_source }}</small>
            </div>
          </div>

          <div class="source-grid">
            <article class="source-box source-machine">
              <header>
                <strong>机器初评来源</strong>
                <span class="tag tag-machine">原始高分可查</span>
              </header>
              <p>来源编号：{{ item.machine?.code || item.machine_source_code || '—' }}</p>
              <p>
                机器等级：<GradeBadge :level="item.machine?.raw_level || item.machine_level" />
                <span class="muted" :data-testid="`machine-raw-${item.reference_id}`">
                  原始分数 {{ item.machine?.score ?? item.machine_score ?? '—' }}
                </span>
              </p>
              <p>状态：{{ item.machine?.status || '—' }}</p>
              <ul v-if="item.machine?.basis?.length" class="basis-list">
                <li v-for="basis in item.machine.basis" :key="basis">{{ basis }}</li>
              </ul>
            </article>

            <article class="source-box source-human" :class="{ 'source-withdrawn': item.human?.status === '已撤回' }">
              <header>
                <strong>人工签字来源</strong>
                <span class="tag" :class="humanStatusClass(item.human?.status)">{{ item.human?.status || '无人工来源' }}</span>
              </header>
              <template v-if="item.human">
                <p>复核编号：{{ item.human.code }}</p>
                <p>
                  结论：<GradeBadge :level="item.human.raw_level || item.human.level" />
                  <span class="muted">签字人 {{ item.human.actor || '—' }} · {{ formatTime(item.human.signed_at) }}</span>
                </p>
                <p v-if="item.human.opinion" class="opinion-text">{{ item.human.opinion }}</p>
                <ul v-if="item.human.evidence?.length" class="evidence-list">
                  <li v-for="(evidence, index) in item.human.evidence" :key="index">{{ evidenceText(evidence) }}</li>
                </ul>

                <div v-if="item.human.status === '已撤回'" class="withdraw-box" data-testid="withdraw-basis">
                  <strong>撤回依据：</strong>{{ item.human.withdraw_reason || '未填写原因' }}
                  <p class="muted small">
                    撤回人 {{ item.human.withdrawn_by || '—' }} · {{ formatTime(item.human.withdrawn_at) }}
                  </p>
                  <p v-if="item.human.evidence?.length" class="small">证据：{{ item.human.evidence.map(evidenceText).join('；') }}</p>
                </div>

                <div v-if="item.human.status === '已确认' && item.human.level" class="withdraw-form">
                  <input
                    v-model="withdrawForms[item.reference_id].reason"
                    :data-testid="`withdraw-reason-${item.reference_id}`"
                    placeholder="撤回原因（必填，作为依据留存）"
                  />
                  <input
                    v-model="withdrawForms[item.reference_id].evidence"
                    :data-testid="`withdraw-evidence-${item.reference_id}`"
                    placeholder="撤回证据，多项可用换行、逗号或分号分隔"
                  />
                  <button
                    class="btn btn-danger"
                    :data-testid="`withdraw-review-${item.human.id}`"
                    type="button"
                    :disabled="busy === `withdraw-${item.human.id}`"
                    @click="withdrawHuman(item)"
                  >
                    {{ busy === `withdraw-${item.human.id}` ? '撤回办理中…' : '撤回已采纳意见' }}
                  </button>
                </div>
              </template>
              <p v-else class="muted">该争议暂无人工复核记录。</p>

              <button
                v-if="item.resolution_status === 'unresolved' || item.conflict_code"
                class="link followup-link"
                :data-testid="`followup-${item.reference_id}`"
                type="button"
                @click="openFollowup(item)"
              >
                补充新证据并办理新意见
              </button>
            </article>
          </div>

          <div
            v-if="!item.included_in_stats"
            class="callout callout-missing"
            :data-testid="`exclusion-${item.reference_id}`"
          >
            <strong>清楚的缺项处理：</strong>
            {{ item.effective_missing_handling || item.conflict_message || '未提供缺项处理说明' }}
            <span v-if="item.conflict_code" class="error-text">（冲突码：{{ item.conflict_code }}；请通过“补充新证据并办理新意见”入口再次办理）</span>
            <span v-else class="ok-text">该条不进入签发统计。</span>
          </div>
        </article>

        <section v-if="detail.versions.length" class="version-section">
          <h3>签发版历史（快照不可覆盖）</h3>
          <div class="table-scroll">
            <table class="data-table">
              <thead>
                <tr><th>版本</th><th>签发时间</th><th>签发人</th><th>采用统计</th><th>实际引用签字</th><th>操作</th></tr>
              </thead>
              <tbody>
                <tr v-for="version in detail.versions" :key="version.version_no" :data-testid="`version-${version.version_no}`">
                  <td><strong>{{ version.version }}</strong></td>
                  <td>{{ formatTime(version.issued_at) }}</td>
                  <td>{{ version.actor }}</td>
                  <td>{{ gradeSummary(version.statistics.grade_counts) }}（排除 {{ version.statistics.excluded_count }}）</td>
                  <td>{{ citedHumans(version) }}</td>
                  <td>
                    <button class="link" :data-testid="`view-snapshot-${version.version_no}`" type="button" @click="openSnapshot(version)">
                      查看签发版
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <div class="modal-footer">
          <label class="issuer-field">
            <span>签发人</span>
            <input v-model="issueForm.actor" data-testid="issue-actor" />
          </label>
          <label class="issuer-field grow">
            <span>签发说明 / 备注</span>
            <input v-model="issueForm.remark" data-testid="issue-remark" placeholder="统计口径、冲突处理或签发结论" />
          </label>
          <button
            class="btn primary btn-large"
            data-testid="issue-report"
            type="button"
            :disabled="busy === 'issue' || detail.report.status === '已签发'"
            @click="issueSelected"
          >
            {{ detail.report.status === '已签发' ? '已正式签发' : busy === 'issue' ? '签发中…' : '正式签发' }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="snapshot" class="modal-backdrop" data-testid="snapshot-modal" @click.self="snapshot = null">
      <div class="modal wide-modal">
        <div class="modal-head">
          <div>
            <h3>签发版 {{ snapshot.version }} · {{ snapshot.report_no }}</h3>
            <p class="muted">签发时间 {{ formatTime(snapshot.issued_at) }} · {{ snapshot.actor }} · 只读快照</p>
          </div>
          <button class="btn ghost" type="button" @click="snapshot = null">关闭</button>
        </div>
        <div class="callout callout-ok">
          <strong>统计口径：</strong>{{ gradeSummary(snapshot.statistics.grade_counts) }}；
          纳入 {{ snapshot.statistics.included_count }} 条，排除 {{ snapshot.statistics.excluded_count }} 条未决条款。
        </div>
        <div
          v-for="citation in snapshot.citations"
          :key="citation.reference_id"
          class="snapshot-citation"
          :data-testid="`snapshot-citation-${citation.reference_id}`"
        >
          <h4>{{ citation.clause_no }} · {{ citation.clause_name }}</h4>
          <p>
            机器来源：{{ citation.machine_source.source_code }} / 签发时等级
            <GradeBadge :level="citation.machine_source.level_at_issuance" /> /
            分数 {{ citation.machine_source.score ?? '—' }} / 状态 {{ citation.machine_source.status_at_issuance }}
          </p>
          <p v-if="citation.human_signature" data-testid="snapshot-human-citation">
            实际引用签字：{{ citation.human_signature.review_code }} · 签字人 {{ citation.human_signature.signer }} ·
            签发时状态 {{ citation.human_signature.status_at_issuance }} · 当时等级
            <GradeBadge :level="citation.human_signature.conclusion" />
          </p>
          <p v-else class="warn-text">
            该条未引用生效人工签字：{{ citation.exclusion?.handling || citation.exclusion?.reason || '未决排除' }}
          </p>
          <p>最终等级：<GradeBadge :level="citation.final_level" />（{{ citation.grade_source }}）</p>
        </div>
        <details class="snapshot-json">
          <summary>查看冻结统计 JSON</summary>
          <pre>{{ JSON.stringify(snapshot.statistics, null, 2) }}</pre>
        </details>
      </div>
    </div>

    <div v-if="followupOpen" class="modal-backdrop" data-testid="followup-modal" @click.self="followupOpen = false">
      <form class="modal followup-modal" data-testid="followup-form" @submit.prevent="submitFollowup">
        <div class="modal-head">
          <h3>补充新证据 · 办理新人工意见</h3>
          <button class="btn ghost" type="button" @click="followupOpen = false">关闭</button>
        </div>
        <p class="muted">
          争议 {{ followupForm.disputeId }} / {{ followupForm.clauseNo }}。新意见生成新的复核记录，不覆盖原签字；
          原签发版继续指向原意见和当时等级。
        </p>
        <label class="create-field">
          <span>复核编号（可留空自动生成）</span>
          <input v-model="followupForm.reviewNo" data-testid="followup-review-no" />
        </label>
        <label class="create-field">
          <span>复核结论</span>
          <select v-model="followupForm.conclusion" data-testid="followup-conclusion">
            <option value="高">高风险</option>
            <option value="中">中风险</option>
            <option value="低">低风险</option>
          </select>
        </label>
        <label class="create-field">
          <span>复核意见</span>
          <textarea v-model="followupForm.opinion" rows="3" data-testid="followup-opinion"></textarea>
        </label>
        <label class="create-field">
          <span>新证据（每行一项）</span>
          <textarea v-model="followupForm.evidence" rows="3" data-testid="followup-evidence"></textarea>
        </label>
        <label class="create-field">
          <span>办理人</span>
          <input v-model="followupForm.actor" data-testid="followup-actor" />
        </label>
        <label v-if="followupAdopt" class="check-field">
          <input v-model="followupAdoptChecked" type="checkbox" data-testid="followup-adopt" />
          <span>新意见生效后重新引用到当前报告 {{ followupForm.referenceId }}，然后可再次签发</span>
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="followupOpen = false">取消</button>
          <button class="btn primary" data-testid="submit-followup" type="submit" :disabled="busy === 'followup'">
            {{ busy === 'followup' ? '办理中…' : '确认新意见' }}
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import GradeBadge from '@/components/GradeBadge.vue'
import {
  issuanceApi,
  type EvidenceItem,
  type GradeCounts,
  type ReferenceView,
  type ReportDetail,
  type Snapshot,
  type Statistics,
  type Worklist,
} from '@/api/report-issuance'

const grades = ['高', '中', '低'] as const

const worklist = ref<Worklist | null>(null)
const loading = ref(false)
const pageError = ref('')
const notice = ref<{ type: 'success' | 'error'; text: string } | null>(null)
const detail = ref<ReportDetail | null>(null)
const snapshot = ref<Snapshot | null>(null)
const busy = ref('')

const issueForm = reactive({ actor: '沈签发', remark: '' })
const withdrawForms = reactive<Record<string, { reason: string; evidence: string }>>({})

const followupOpen = ref(false)
const followupAdopt = ref(false)
const followupAdoptChecked = ref(true)
const activeFollowupItem = ref<ReferenceView | null>(null)
const followupForm = reactive({
  reportId: 0,
  referenceId: '',
  disputeId: '',
  clauseNo: '',
  reviewNo: '',
  conclusion: '中',
  opinion: '',
  evidence: '',
  actor: '林审',
})

const emptyStatistics: Statistics = {
  included_count: 0,
  excluded_count: 0,
  grade_counts: { 高: 0, 中: 0, 低: 0 },
  source_counts: {},
  raw_machine_grade_counts: { 高: 0, 中: 0, 低: 0 },
  included_items: [],
  excluded_items: [],
}

const preview = computed<Statistics>(() => worklist.value?.stats.preview ?? emptyStatistics)
const issuedLatest = computed<Statistics>(() => worklist.value?.stats.issued_latest ?? emptyStatistics)

let noticeTimer: ReturnType<typeof setTimeout> | undefined

function showNotice(type: 'success' | 'error', text: string) {
  notice.value = { type, text }
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => {
    notice.value = null
  }, 8000)
}

async function loadWorklist() {
  loading.value = true
  pageError.value = ''
  try {
    worklist.value = await issuanceApi.worklist()
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : '签发清单读取失败'
  } finally {
    loading.value = false
  }
}

function ensureWithdrawForms(current: ReportDetail) {
  for (const item of current.items) {
    if (!withdrawForms[item.reference_id]) {
      withdrawForms[item.reference_id] = { reason: '', evidence: '' }
    }
  }
}

async function openDetail(reportId: number) {
  pageError.value = ''
  notice.value = null
  detail.value = null
  snapshot.value = null
  try {
    const current = await issuanceApi.detail(reportId)
    detail.value = current
    ensureWithdrawForms(current)
  } catch (error) {
    showNotice('error', error instanceof Error ? error.message : '报告核对详情读取失败')
  }
}

async function reloadDetail() {
  if (!detail.value) return
  const reportId = detail.value.id
  const current = await issuanceApi.detail(reportId)
  detail.value = current
  ensureWithdrawForms(current)
}

function closeDetail() {
  detail.value = null
  snapshot.value = null
}

async function issueSelected() {
  if (!detail.value || busy.value) return
  busy.value = 'issue'
  try {
    const result = await issuanceApi.issue(detail.value.id, {
      actor: issueForm.actor.trim() || undefined,
      remark: issueForm.remark.trim() || undefined,
    })
    if (!result.ok) {
      showNotice('error', result.message)
      await reloadDetail()
      await loadWorklist()
      return
    }
    showNotice('success', result.message)
    issueForm.remark = ''
    await reloadDetail()
    await loadWorklist()
  } catch (error) {
    showNotice('error', error instanceof Error ? error.message : '签发失败')
  } finally {
    busy.value = ''
  }
}

async function withdrawHuman(item: ReferenceView) {
  const form = withdrawForms[item.reference_id]
  if (!form?.reason.trim()) {
    showNotice('error', '请先填写撤回原因，系统将把原因和证据作为撤回依据留存')
    return
  }
  if (!item.human?.id || busy.value) return

  busy.value = `withdraw-${item.human.id}`
  try {
    const evidence = form.evidence
      .split(/[\n,，;；]/)
      .map((value) => value.trim())
      .filter(Boolean)
    const result = await issuanceApi.withdrawReview(item.human.id, {
      reason: form.reason.trim(),
      evidence,
      actor: issueForm.actor.trim() || item.human.actor || '当前用户',
    })
    if (!result.ok) throw new Error(result.message)
    showNotice('success', result.message)
    form.reason = ''
    form.evidence = ''
    await reloadDetail()
    await loadWorklist()
  } catch (error) {
    showNotice('error', error instanceof Error ? error.message : '意见撤回失败')
  } finally {
    busy.value = ''
  }
}

function openFollowup(item: ReferenceView) {
  if (!detail.value) return
  activeFollowupItem.value = item
  followupForm.reportId = detail.value.id
  followupForm.referenceId = item.reference_id
  followupForm.disputeId = item.dispute_id
  followupForm.clauseNo = item.clause_no
  followupForm.reviewNo = ''
  followupForm.conclusion = item.final_level || item.current_human_level || '中'
  followupForm.opinion = ''
  followupForm.evidence = ''
  followupForm.actor = issueForm.actor.trim() || '林审'
  followupAdopt.value = detail.value.report.status !== '已签发'
  followupAdoptChecked.value = followupAdopt.value
  followupOpen.value = true
}

async function submitFollowup() {
  if (!followupForm.opinion.trim()) {
    showNotice('error', '请填写新的复核意见，便于留存重新核定依据')
    return
  }
  if (busy.value) return
  busy.value = 'followup'
  try {
    const evidence = followupForm.evidence
      .split('\n')
      .map((value) => value.trim())
      .filter(Boolean)
    const values: Record<string, unknown> = {
      复核编号: followupForm.reviewNo.trim(),
      原评估结果: `${followupForm.clauseNo}｜补充新证据后重新核定`,
      复核意见: followupForm.opinion.trim(),
      最终结论: followupForm.conclusion,
      负责人: followupForm.actor.trim() || '林审',
      争议编号: followupForm.disputeId,
      条款编号: followupForm.clauseNo,
      合同编号: detail.value?.report['合同编号'] || '',
      关联风险评估ID: activeFollowupItem.value?.machine?.id || activeFollowupItem.value?.machine_source_id,
      关联风险评估编号: activeFollowupItem.value?.machine?.code || activeFollowupItem.value?.machine_source_code,
      证据: evidence,
    }
    const created = await issuanceApi.createFollowup({
      values,
      evidence,
      actor: followupForm.actor.trim() || undefined,
      confirm: true,
    })
    if (!created.ok || !created.entry) throw new Error(created.message)
    const newReviewId = Number(created.entry.id)

    if (followupAdopt.value && followupAdoptChecked.value) {
      const adopted = await issuanceApi.adoptReview(followupForm.reportId, {
        reference_id: followupForm.referenceId,
        review_id: newReviewId,
        actor: followupForm.actor.trim() || undefined,
        remark: '撤回或补充证据后，改引新的生效人工意见',
      })
      if (!adopted.ok) throw new Error(adopted.message)
      showNotice('success', `${created.message}；已重新引用到报告，可再次正式签发`)
    } else {
      showNotice('success', `${created.message}；新意见另行办理，原签发版指向和等级保持不变`)
    }

    followupOpen.value = false
    activeFollowupItem.value = null
    await reloadDetail()
    await loadWorklist()
  } catch (error) {
    showNotice('error', error instanceof Error ? error.message : '新意见办理失败')
  } finally {
    busy.value = ''
  }
}

function openSnapshot(version: Snapshot) {
  snapshot.value = version
}

function gradeSummary(counts?: GradeCounts | null): string {
  return grades.map((grade) => `${grade} ${counts?.[grade] ?? 0}`).join(' / ')
}

function sourceText(counts?: Record<string, number> | null): string {
  const entries = Object.entries(counts ?? {})
  if (!entries.length) return '暂无'
  return entries.map(([source, count]) => `${source} ${count}`).join('、')
}

function statusClass(status?: string): string {
  switch (status) {
    case '待签发':
    case '待确认':
    case '待处理':
      return 'status-pending'
    case '签发受阻':
      return 'status-blocked'
    case '已签发':
    case '已确认':
      return 'status-issued'
    case '已撤回':
      return 'status-withdrawn'
    default:
      return 'status-default'
  }
}

function humanStatusClass(status?: string): string {
  return `tag-${status === '已确认' ? 'effective' : status === '已撤回' ? 'withdrawn' : 'pending'}`
}

function formatTime(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

function evidenceText(evidence: EvidenceItem | string): string {
  if (typeof evidence === 'string') return evidence
  return [evidence.type, evidence.ref, evidence.summary].filter(Boolean).join(' / ')
}

function citedHumans(version: Snapshot): string {
  const cited = version.citations
    .filter((citation) => citation.human_signature)
    .map((citation) => `${citation.human_signature?.review_code}（${citation.human_signature?.conclusion}）`)
  return cited.length ? cited.join('；') : '无生效人工签字'
}

onMounted(loadWorklist)
</script>

<style scoped>
.issuance-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.router-btn {
  display: inline-flex;
  align-items: center;
  text-decoration: none;
}
.issuance-stats {
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  margin-bottom: 0;
}
.panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.panel-head h3,
.checklist-column h3,
.unresolved-column h3,
.version-section h3 {
  margin: 0;
  font-size: 17px;
}
.muted { color: var(--muted); }
.small { font-size: 12px; }
.ok-text { color: #067647; font-weight: 700; }
.warn-text { color: #b54708; font-weight: 700; }
.error-text { color: #b42318; font-weight: 700; }
.status-loading { color: var(--muted); }
.alert {
  margin: 0;
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #fff;
  font-size: 13px;
}
.alert-success { background: #ecfdf3; border-color: #abefc6; color: #067647; }
.alert-error { background: #fef3f2; border-color: #fecdca; color: #b42318; }
.grade-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
}
.grade-card {
  border-radius: 10px;
  padding: 12px 14px;
  border: 1px solid var(--border);
  background: #fafbfc;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.grade-card span { color: var(--muted); font-size: 12px; }
.grade-card strong { font: 700 26px/1.2 'IBM Plex Mono', monospace; }
.grade-card-高 { border-top: 3px solid #d92d20; }
.grade-card-中 { border-top: 3px solid #dc6803; }
.grade-card-低 { border-top: 3px solid #12b76a; }
.grade-card.machine { border-top: 3px solid #175cd3; }
.grade-card.excluded { border-top: 3px solid #98a2b3; }
.hint-line { margin: 10px 0 0; color: var(--muted); font-size: 12px; line-height: 1.7; }
.status-pill {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  border: 1px solid transparent;
}
.status-pending { background: #fffaeb; color: #b54708; border-color: #fedf89; }
.status-blocked { background: #fef3f2; color: #b42318; border-color: #fecdca; }
.status-issued { background: #ecfdf3; color: #067647; border-color: #abefc6; }
.status-withdrawn { background: #f2f4f7; color: #475467; border-color: #e4e7ec; }
.status-default { background: #f2f4f7; color: #475467; border-color: #e4e7ec; }
.checklist-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(280px, 1fr);
  gap: 18px;
}
.unresolved-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.unresolved-list li {
  border: 1px dashed #d0d5dd;
  border-radius: 10px;
  padding: 12px;
  background: #fffdf5;
}
.unresolved-list p { margin: 6px 0; font-size: 13px; line-height: 1.65; }
.handling-line { color: #7a2e0e; }
.excluded-tag {
  display: inline-block;
  color: #b42318;
  font-size: 12px;
  font-weight: 700;
}
.wide-modal {
  width: min(1160px, 100%);
  padding: 22px;
}
.modal-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
  margin-bottom: 14px;
}
.modal-head h3 { margin: 0 0 4px; font-size: 20px; }
.callout {
  border: 1px solid var(--border);
  background: #f8fafc;
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 13px;
  line-height: 1.7;
  margin: 10px 0;
}
.callout-missing { background: #fff7ed; border-color: #fed7aa; color: #7c2d12; }
.callout-ok { background: #ecfdf3; border-color: #abefc6; color: #067647; }
.detail-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
  margin: 12px 0;
}
.detail-stats div {
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 12px;
  background: #fafbfc;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.detail-stats span { color: var(--muted); font-size: 12px; }
.detail-stats strong { font-size: 16px; }
.evidence-card {
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px;
  margin: 14px 0;
  background: #fff;
}
.evidence-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
  margin-bottom: 12px;
}
.evidence-head h4 { margin: 0 0 4px; font-size: 16px; }
.final-basis {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  min-width: 132px;
}
.final-basis span { color: var(--muted); font-size: 12px; }
.final-basis small { color: var(--muted); }
.source-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 12px;
}
.source-box {
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px;
  background: #fbfdfc;
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.source-box header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.source-box p { margin: 0; font-size: 13px; line-height: 1.6; }
.source-withdrawn { background: #f9fafb; }
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  border: 1px solid var(--border);
  background: #fff;
  color: var(--muted);
  white-space: nowrap;
}
.tag-machine { background: #eff8ff; color: #175cd3; border-color: #b2ddff; }
.tag-effective { background: #ecfdf3; color: #067647; border-color: #abefc6; }
.tag-withdrawn { background: #f2f4f7; color: #475467; border-color: #e4e7ec; }
.tag-pending { background: #fffaeb; color: #b54708; border-color: #fedf89; }
.basis-list,
.evidence-list {
  margin: 0;
  padding-left: 18px;
  font-size: 12px;
  line-height: 1.65;
  color: #344054;
}
.opinion-text {
  background: #f8fafc;
  border-left: 3px solid var(--brand);
  padding: 8px 10px;
  border-radius: 6px;
}
.withdraw-box {
  border: 1px solid #fecdca;
  background: #fef3f2;
  color: #7a271a;
  border-radius: 8px;
  padding: 9px 10px;
  font-size: 12px;
  line-height: 1.6;
}
.withdraw-box p { margin: 3px 0; }
.withdraw-form {
  display: grid;
  grid-template-columns: 1fr 1fr auto;
  gap: 8px;
  align-items: center;
}
.withdraw-form input {
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 8px;
  font: inherit;
  min-width: 0;
}
.btn-danger {
  background: #b42318;
  border-color: #b42318;
  color: #fff;
  white-space: nowrap;
}
.followup-link { align-self: flex-start; margin-top: 4px; }
.version-section { margin-top: 16px; }
.modal-footer {
  display: grid;
  grid-template-columns: 160px minmax(220px, 1fr) auto;
  gap: 12px;
  align-items: end;
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}
.issuer-field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--muted); }
.issuer-field input {
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 9px;
  font: inherit;
}
.btn-large { min-height: 44px; padding: 0 22px; font-size: 15px; }
.snapshot-citation {
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px;
  margin: 10px 0;
  background: #fbfdfc;
}
.snapshot-citation h4 { margin: 0 0 8px; }
.snapshot-citation p { margin: 6px 0; font-size: 13px; line-height: 1.7; }
.snapshot-json summary { cursor: pointer; font-size: 13px; color: var(--brand); margin: 10px 0; }
.json-pre,
.snapshot-json pre {
  background: #101828;
  color: #d1e9ff;
  border-radius: 8px;
  padding: 12px;
  font-size: 12px;
  overflow-x: auto;
}
.followup-modal { width: min(620px, 100%); }
.check-field { display: flex; gap: 8px; align-items: flex-start; font-size: 13px; margin: 10px 0; }
.check-field input { margin-top: 3px; }
@media (max-width: 980px) {
  .checklist-layout { grid-template-columns: 1fr; }
  .modal-footer { grid-template-columns: 1fr; }
  .withdraw-form { grid-template-columns: 1fr; }
}
</style>
