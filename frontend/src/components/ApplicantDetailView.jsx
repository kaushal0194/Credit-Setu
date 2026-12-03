import React, { useState, useEffect } from 'react'

import { API_BASE } from '../config'

export default function ApplicantDetailView({ token, applicantId, onBack }) {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Underwriting Verdict Form State
  const [verdictStatus, setVerdictStatus] = useState('SUBMITTED')
  const [creditLimit, setCreditLimit] = useState('')
  const [underwriterNotes, setUnderwriterNotes] = useState('')
  const [verdictLoading, setVerdictLoading] = useState(false)
  const [verdictMsg, setVerdictMsg] = useState({ type: '', text: '' })

  const fetch360View = async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await fetch(`${API_BASE}/api/v1/lender/applicants/${applicantId}`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!response.ok) {
        const errData = await response.json()
        throw new Error(errData.detail || 'Failed to fetch applicant 360° credit view')
      }
      const data = await response.json()
      setReport(data)

      if (data.loan_application) {
        setVerdictStatus(data.loan_application.status || 'SUBMITTED')
        setCreditLimit(data.loan_application.assigned_credit_limit != null ? data.loan_application.assigned_credit_limit : '')
        setUnderwriterNotes(data.loan_application.underwriter_notes || '')
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (applicantId) {
      fetch360View()
    }
  }, [applicantId])

  const handleVerdictSubmit = async (e) => {
    e.preventDefault()
    if (!report?.loan_application?.application_id) return

    setVerdictLoading(true)
    setVerdictMsg({ type: '', text: '' })

    try {
      const payload = {
        status: verdictStatus,
        assigned_credit_limit: creditLimit !== '' ? parseFloat(creditLimit) : null,
        underwriter_notes: underwriterNotes.trim() || null,
      }

      const response = await fetch(`${API_BASE}/api/v1/lender/applications/${report.loan_application.application_id}/verdict`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      })

      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Failed to update verdict')

      setVerdictMsg({ type: 'success', text: `Verdict updated successfully to ${data.status}!` })
      fetch360View()
    } catch (err) {
      setVerdictMsg({ type: 'error', text: err.message })
    } finally {
      setVerdictLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="bento-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2>Applicant 360° Credit Assessment Report</h2>
          <button className="btn-pill-secondary" onClick={onBack}>← Back to Applicants List</button>
        </div>
        <p className="bento-card-desc" style={{ marginTop: '16px' }}>Loading applicant analytical metrics across Phases 4–8...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bento-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2>Applicant 360° Credit Assessment Report</h2>
          <button className="btn-pill-secondary" onClick={onBack}>← Back to Applicants List</button>
        </div>
        <div className="alert-box alert-error" style={{ marginTop: '16px' }}>{error}</div>
      </div>
    )
  }

  const {
    full_name,
    email,
    user_id,
    transaction_summary,
    behavioral_features,
    graph_features,
    ml_outputs,
    credit_health_score,
    shap_explanation,
    counterfactual_analysis,
    loan_application,
    governance_disclosure,
  } = report

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Header Bar */}
      <div className="bento-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <span className="eyebrow">Phase 9 Lender Assessment Portal</span>
            <h1 style={{ fontSize: '32px', margin: '4px 0 8px 0', letterSpacing: '-0.03em' }}>{full_name}</h1>
            <p className="bento-card-desc">ID: <code>{user_id}</code> &bull; Email: {email}</p>
          </div>
          <button className="btn-pill-secondary" onClick={onBack}>← Back to Applicants List</button>
        </div>
      </div>

      {/* Governance Notice */}
      <div style={{ background: '#FDE8E7', border: '1px solid #FCA5A5', borderRadius: '20px', padding: '16px 20px' }}>
        <p style={{ fontSize: '13px', color: '#B91C1C', margin: 0, fontWeight: '500' }}>
          <strong>Lender Underwriting Governance Notice:</strong> {governance_disclosure}
        </p>
      </div>

      {/* 1. CREDIT HEALTH SCORE HERO BENTO */}
      <div className="bento-card" style={{ background: 'linear-gradient(135deg, #151515 0%, #262626 100%)', color: '#FFFFFF' }}>
        <span className="eyebrow" style={{ color: '#F87171' }}>Phase 7 Score Engine</span>
        <h2 className="bento-card-title" style={{ color: '#FFFFFF', fontSize: '28px' }}>Credit Health Score</h2>

        <div className="score-hero-display" style={{ margin: '20px 0' }}>
          <span className="score-big-num" style={{ fontSize: '80px' }}>
            {credit_health_score.credit_health_score !== null ? credit_health_score.credit_health_score.toFixed(1) : 'N/A'}
          </span>
          <span className="score-max-num">/ 100</span>
        </div>

        {credit_health_score.pillar_scores && (
          <div className="pillar-bento-grid">
            <div className="pillar-card">
              <div className="pillar-name">Income Stability</div>
              <div className="pillar-score">{credit_health_score.pillar_scores.income_stability.toFixed(1)}</div>
              <div className="pillar-weight">25.0% Weight</div>
            </div>
            <div className="pillar-card">
              <div className="pillar-name">Expense Risk</div>
              <div className="pillar-score">{credit_health_score.pillar_scores.expense_risk.toFixed(1)}</div>
              <div className="pillar-weight">25.0% Weight</div>
            </div>
            <div className="pillar-card">
              <div className="pillar-name">Repayment Capacity</div>
              <div className="pillar-score">{credit_health_score.pillar_scores.repayment_capacity.toFixed(1)}</div>
              <div className="pillar-weight">25.0% Weight</div>
            </div>
            <div className="pillar-card">
              <div className="pillar-name">Business Growth</div>
              <div className="pillar-score">{credit_health_score.pillar_scores.business_growth.toFixed(1)}</div>
              <div className="pillar-weight">25.0% Weight</div>
            </div>
          </div>
        )}
      </div>

      {/* 2. LENDER UNDERWRITING REVIEW VERDICT FORM */}
      <div className="bento-card" style={{ border: '2px solid #E53935' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
          <div>
            <span className="eyebrow" style={{ color: '#E53935' }}>Human Underwriter Action</span>
            <h3 className="bento-card-title">Assign Underwriting Decision Verdict</h3>
          </div>
          {loan_application && (
            <span className={`status-tag ${loan_application.status.toLowerCase()}`}>
              Current: {loan_application.status}
            </span>
          )}
        </div>

        {verdictMsg.text && (
          <div className={`alert-box alert-${verdictMsg.type}`} style={{ marginBottom: '16px' }}>{verdictMsg.text}</div>
        )}

        <form onSubmit={handleVerdictSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Underwriting Verdict Status</label>
            <select value={verdictStatus} onChange={(e) => setVerdictStatus(e.target.value)}>
              <option value="SUBMITTED">SUBMITTED (Initial Receipt)</option>
              <option value="UNDER_REVIEW">UNDER_REVIEW (Active Underwriter Review)</option>
              <option value="APPROVED">APPROVED (Credit Facility Authorized)</option>
              <option value="REJECTED">REJECTED (Declined by Underwriter)</option>
              <option value="INFO_REQUIRED">INFO_REQUIRED (Additional Docs Requested)</option>
            </select>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Assigned Credit Limit (₹)</label>
            <input
              type="number"
              step="1000"
              placeholder="e.g. 50000"
              value={creditLimit}
              onChange={(e) => setCreditLimit(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Underwriter Rationale & Notes</label>
            <textarea
              rows={3}
              placeholder="Record decision rationale or documentation requests..."
              value={underwriterNotes}
              onChange={(e) => setUnderwriterNotes(e.target.value)}
            />
          </div>

          <button type="submit" className="btn-pill-primary" style={{ alignSelf: 'flex-start' }} disabled={verdictLoading}>
            {verdictLoading ? 'Saving Verdict...' : 'Submit Underwriting Verdict'}
          </button>
        </form>
      </div>

      {/* 3. PHASE 4 FINANCIAL BEHAVIOR */}
      <div className="bento-card">
        <span className="eyebrow">Phase 4 Behavioral Analytics</span>
        <h3 className="bento-card-title">Financial Activity Summary</h3>

        <div className="pillar-bento-grid" style={{ marginTop: '16px' }}>
          <div className="pillar-card">
            <div className="pillar-name">Income Stability</div>
            <div style={{ fontSize: '13px', marginTop: '8px' }}>
              <div>Total: <strong>₹{behavioral_features.income_stability.total_income.toFixed(2)}</strong></div>
              <div>Monthly: <strong>₹{behavioral_features.income_stability.average_monthly_income.toFixed(2)}</strong></div>
              <div>Active: <strong>{behavioral_features.income_stability.active_inflow_months} / 3 mos</strong></div>
            </div>
          </div>

          <div className="pillar-card">
            <div className="pillar-name">Expense Risk</div>
            <div style={{ fontSize: '13px', marginTop: '8px' }}>
              <div>Total: <strong>₹{behavioral_features.expense_risk.total_expense.toFixed(2)}</strong></div>
              <div>Monthly: <strong>₹{behavioral_features.expense_risk.average_monthly_expense.toFixed(2)}</strong></div>
              <div>ETI Ratio: <strong>{behavioral_features.expense_risk.expense_to_income_ratio ? behavioral_features.expense_risk.expense_to_income_ratio.toFixed(4) : 'N/A'}</strong></div>
            </div>
          </div>

          <div className="pillar-card">
            <div className="pillar-name">Repayment Capacity</div>
            <div style={{ fontSize: '13px', marginTop: '8px' }}>
              <div>Avg Bal: <strong>{behavioral_features.repayment_capacity.average_balance ? `₹${behavioral_features.repayment_capacity.average_balance.toFixed(2)}` : 'N/A'}</strong></div>
              <div>Min Bal: <strong>{behavioral_features.repayment_capacity.minimum_balance ? `₹${behavioral_features.repayment_capacity.minimum_balance.toFixed(2)}` : 'N/A'}</strong></div>
              <div>Buffer Ratio: <strong>{behavioral_features.repayment_capacity.cash_buffer_ratio ? behavioral_features.repayment_capacity.cash_buffer_ratio.toFixed(4) : 'N/A'}</strong></div>
            </div>
          </div>

          <div className="pillar-card">
            <div className="pillar-name">Business Growth</div>
            <div style={{ fontSize: '13px', marginTop: '8px' }}>
              <div>Inflow Growth: <strong>{behavioral_features.business_growth.inflow_volume_growth_rate ? `${(behavioral_features.business_growth.inflow_volume_growth_rate * 100).toFixed(1)}%` : 'N/A'}</strong></div>
              <div>Cash Trend: <strong>{behavioral_features.business_growth.net_cash_flow_trend}</strong></div>
            </div>
          </div>
        </div>
      </div>

      {/* 4. PHASE 5 GRAPH & PHASE 6 ML */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
        <div className="bento-card">
          <span className="eyebrow">Phase 5 Graph Engine</span>
          <h3 className="bento-card-title">Transaction Network Topology</h3>
          <div style={{ fontSize: '13px', display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '12px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Unique Counterparties:</span>
              <strong>{graph_features.counterparty_features.unique_counterparty_count}</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Bi-directional CPs:</span>
              <strong>{graph_features.counterparty_features.bi_directional_counterparty_count}</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Normalized Centrality:</span>
              <strong>{graph_features.degree_features.normalized_degree_centrality.toFixed(4)}</strong>
            </div>
          </div>
        </div>

        <div className="bento-card" style={{ borderLeft: '4px solid #E53935' }}>
          <span className="eyebrow" style={{ color: '#E53935' }}>Phase 6 ML Engine</span>
          <h3 className="bento-card-title">ML Model Outputs</h3>
          <p className="bento-card-desc" style={{ fontSize: '12px', marginBottom: '8px' }}>
            EXCLUDED from Credit Health Score math.
          </p>
          <div style={{ fontSize: '13px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>XGBoost Probability:</span>
              <strong>{(ml_outputs.xgboost_output.probability * 100).toFixed(2)}%</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Isolation Forest Flag:</span>
              <strong className={ml_outputs.isolation_forest_output.is_anomaly ? 'status-tag debit' : 'status-tag credit'}>
                {ml_outputs.isolation_forest_output.is_anomaly ? 'YES (Anomaly)' : 'NO (Normal)'}
              </strong>
            </div>
          </div>
        </div>
      </div>

      {/* 5. PHASE 8 SHAP & COUNTERFACTUALS */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
        <div className="bento-card">
          <span className="eyebrow">Phase 8 SHAP</span>
          <h3 className="bento-card-title">SHAP Feature Contributions</h3>
          <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
            {shap_explanation.top_negative_contributors.slice(0, 3).map((item) => (
              <div key={item.feature_name} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px' }}>
                <span><code>{item.feature_name}</code></span>
                <span style={{ color: '#B91C1C', fontWeight: '700' }}>{item.shap_value.toFixed(4)}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bento-card">
          <span className="eyebrow">Phase 8 Counterfactuals</span>
          <h3 className="bento-card-title">Score Improvement Suggestions</h3>
          <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {counterfactual_analysis.counterfactuals.slice(0, 2).map((cf, idx) => (
              <div key={idx} style={{ background: '#F4F3F0', padding: '10px 14px', borderRadius: '16px', fontSize: '12px' }}>
                <span style={{ color: '#15803D', fontWeight: '800' }}>+{cf.score_improvement.toFixed(1)} pts: </span>
                {cf.actionable_suggestion}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
