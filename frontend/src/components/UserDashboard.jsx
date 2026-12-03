import React, { useState, useEffect } from 'react'

import { API_BASE } from '../config'

export default function UserDashboard({ token, currentUser }) {
  // Ingestion State
  const [ingestionTab, setIngestionTab] = useState('csv')
  const [selectedFile, setSelectedFile] = useState(null)
  const [ingestionLoading, setIngestionLoading] = useState(false)
  const [ingestionResult, setIngestionResult] = useState(null)
  const [ingestionMessage, setIngestionMessage] = useState({ type: '', text: '' })
  const [userTransactions, setUserTransactions] = useState([])
  const [txLoading, setTxLoading] = useState(false)

  // Features State (Phase 4)
  const [featuresData, setFeaturesData] = useState(null)
  const [featuresLoading, setFeaturesLoading] = useState(false)
  const [featuresError, setFeaturesError] = useState(null)

  // Graph State (Phase 5)
  const [graphData, setGraphData] = useState(null)
  const [graphLoading, setGraphLoading] = useState(false)

  // ML State (Phase 6)
  const [mlData, setMlData] = useState(null)
  const [mlLoading, setMlLoading] = useState(false)

  // Score State (Phase 7)
  const [scoreData, setScoreData] = useState(null)
  const [scoreLoading, setScoreLoading] = useState(false)

  // SHAP State (Phase 8)
  const [shapData, setShapData] = useState(null)
  const [shapLoading, setShapLoading] = useState(false)

  // Counterfactual State (Phase 8)
  const [cfData, setCfData] = useState(null)
  const [cfLoading, setCfLoading] = useState(false)

  const fetchTransactions = async () => {
    setTxLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/v1/transactions`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setUserTransactions(data)
      }
    } catch (err) {
      console.error(err)
    } finally {
      setTxLoading(false)
    }
  }

  const fetchFeatures = async () => {
    setFeaturesLoading(true)
    setFeaturesError(null)
    try {
      const response = await fetch(`${API_BASE}/api/v1/features`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setFeaturesData(data)
      } else {
        const errData = await response.json()
        setFeaturesError(errData.detail || 'Failed to fetch features')
      }
    } catch (err) {
      setFeaturesError(err.message)
    } finally {
      setFeaturesLoading(false)
    }
  }

  const fetchGraph = async () => {
    setGraphLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/v1/graph-features`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setGraphData(data)
      }
    } catch (err) {
      console.error(err)
    } finally {
      setGraphLoading(false)
    }
  }

  const fetchML = async () => {
    setMlLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/v1/ml/predict`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setMlData(data)
      }
    } catch (err) {
      console.error(err)
    } finally {
      setMlLoading(false)
    }
  }

  const fetchScore = async () => {
    setScoreLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/v1/score`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setScoreData(data)
      }
    } catch (err) {
      console.error(err)
    } finally {
      setScoreLoading(false)
    }
  }

  const fetchShap = async () => {
    setShapLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/v1/explain/shap`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setShapData(data)
      }
    } catch (err) {
      console.error(err)
    } finally {
      setShapLoading(false)
    }
  }

  const fetchCounterfactuals = async () => {
    setCfLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/v1/explain/counterfactuals`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setCfData(data)
      }
    } catch (err) {
      console.error(err)
    } finally {
      setCfLoading(false)
    }
  }

  const reloadAllData = () => {
    fetchTransactions()
    fetchFeatures()
    fetchGraph()
    fetchML()
    fetchScore()
    fetchShap()
    fetchCounterfactuals()
  }

  useEffect(() => {
    if (token) {
      reloadAllData()
    }
  }, [token])

  const handleCSVUpload = async (e) => {
    e.preventDefault()
    if (!selectedFile) {
      setIngestionMessage({ type: 'error', text: 'Please select a .csv file to upload.' })
      return
    }

    setIngestionLoading(true)
    setIngestionMessage({ type: '', text: '' })
    setIngestionResult(null)

    const formData = new FormData()
    formData.append('file', selectedFile)

    try {
      const response = await fetch(`${API_BASE}/api/v1/transactions/upload-csv`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      })

      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'CSV upload failed')

      setIngestionResult(data)
      setIngestionMessage({
        type: 'success',
        text: `Ingestion Complete! ${data.accepted_rows} of ${data.total_rows} rows accepted.`,
      })
      reloadAllData()
    } catch (err) {
      setIngestionMessage({ type: 'error', text: err.message })
    } finally {
      setIngestionLoading(false)
    }
  }

  const handleMockAAIngest = async () => {
    setIngestionLoading(true)
    setIngestionMessage({ type: '', text: '' })
    setIngestionResult(null)

    const sampleTxId = `TXN_AA_${Math.floor(100000 + Math.random() * 900000)}`
    const mockPayload = {
      consent_handle: 'MOCK_CONSENT_SANDBOX_2026',
      aa_provider: 'MOCK_AA_INTEGRATION_GATEWAY',
      transactions: [
        {
          transaction_id: sampleTxId,
          transaction_date: new Date().toISOString(),
          transaction_type: 'CREDIT',
          amount: 18500.0,
          description: 'MOCK AA: Digital Payment Merchant Settlement',
          balance_after_transaction: 42500.0,
        },
        {
          transaction_id: `${sampleTxId}_2`,
          transaction_date: new Date().toISOString(),
          transaction_type: 'DEBIT',
          amount: 3200.0,
          description: 'MOCK AA: Wholesale Stock Purchase',
          balance_after_transaction: 39300.0,
        },
      ],
    }

    try {
      const response = await fetch(`${API_BASE}/api/v1/transactions/mock-account-aggregator`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(mockPayload),
      })

      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Mock AA Ingestion failed')

      setIngestionResult(data)
      setIngestionMessage({
        type: 'success',
        text: `Mock AA Ingestion Complete! ${data.accepted_rows} transaction records ingested.`,
      })
      reloadAllData()
    } catch (err) {
      setIngestionMessage({ type: 'error', text: err.message })
    } finally {
      setIngestionLoading(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* 1. CREDIT HEALTH SCORE HERO BENTO CARD */}
      <div className="bento-card" style={{ background: 'linear-gradient(135deg, #151515 0%, #262626 100%)', color: '#FFFFFF' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <span className="eyebrow" style={{ color: '#F87171' }}>Phase 7 Engine</span>
            <h2 className="bento-card-title" style={{ color: '#FFFFFF', fontSize: '32px' }}>Your Credit Health Score</h2>
            <p style={{ color: '#A3A3A3', fontSize: '14px' }}>
              Deterministic 0–100 score aggregated across four equal 25% weighted pillars.
            </p>
          </div>
          <button className="btn-pill-secondary" style={{ background: 'rgba(255, 255, 255, 0.1)', color: '#FFFFFF', borderColor: 'rgba(255, 255, 255, 0.2)' }} onClick={fetchScore} disabled={scoreLoading}>
            {scoreLoading ? 'Calculating...' : 'Recalculate Score'}
          </button>
        </div>

        {scoreData && (
          <div>
            <div className="score-hero-display" style={{ margin: '24px 0' }}>
              <span className="score-big-num" style={{ color: '#FFFFFF', fontSize: '84px' }}>
                {scoreData.credit_health_score !== null ? scoreData.credit_health_score.toFixed(1) : 'N/A'}
              </span>
              <span className="score-max-num">/ 100</span>
            </div>

            {scoreData.pillar_scores && (
              <div className="pillar-bento-grid">
                <div className="pillar-card">
                  <div className="pillar-name">Income Stability</div>
                  <div className="pillar-score">{scoreData.pillar_scores.income_stability.toFixed(1)}</div>
                  <div className="pillar-weight">25.0% Weight</div>
                </div>
                <div className="pillar-card">
                  <div className="pillar-name">Expense Risk</div>
                  <div className="pillar-score">{scoreData.pillar_scores.expense_risk.toFixed(1)}</div>
                  <div className="pillar-weight">25.0% Weight</div>
                </div>
                <div className="pillar-card">
                  <div className="pillar-name">Repayment Capacity</div>
                  <div className="pillar-score">{scoreData.pillar_scores.repayment_capacity.toFixed(1)}</div>
                  <div className="pillar-weight">25.0% Weight</div>
                </div>
                <div className="pillar-card">
                  <div className="pillar-name">Business Growth</div>
                  <div className="pillar-score">{scoreData.pillar_scores.business_growth.toFixed(1)}</div>
                  <div className="pillar-weight">25.0% Weight</div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* 2. TRANSACTION INGESTION BENTO CARD */}
      <div className="bento-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
          <div>
            <span className="eyebrow">Phase 3 Engine</span>
            <h3 className="bento-card-title">Bank Transaction Ingestion</h3>
          </div>

          <div style={{ display: 'flex', gap: '8px' }}>
            <button className={`btn-pill-secondary ${ingestionTab === 'csv' ? 'active' : ''}`} onClick={() => setIngestionTab('csv')}>
              Manual CSV Upload
            </button>
            <button className={`btn-pill-secondary ${ingestionTab === 'mock_aa' ? 'active' : ''}`} onClick={() => setIngestionTab('mock_aa')}>
              Mock Account Aggregator
            </button>
          </div>
        </div>

        {ingestionMessage.text && (
          <div className={`alert-box alert-${ingestionMessage.type}`} style={{ marginBottom: '16px' }}>
            {ingestionMessage.text}
          </div>
        )}

        {ingestionTab === 'csv' ? (
          <form onSubmit={handleCSVUpload} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <label style={{ fontSize: '13px', fontWeight: '700' }}>Select Bank/UPI Transaction CSV File</label>
              <input type="file" accept=".csv" onChange={(e) => setSelectedFile(e.target.files[0] || null)} />
            </div>
            <button type="submit" className="btn-pill-primary" style={{ alignSelf: 'flex-start' }} disabled={ingestionLoading || !selectedFile}>
              {ingestionLoading ? 'Ingesting...' : 'Upload & Ingest CSV'}
            </button>
          </form>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <p className="bento-card-desc">
              Simulate automated transaction ingestion via RBI Account Aggregator consent pipeline.
            </p>
            <button onClick={handleMockAAIngest} className="btn-pill-primary" style={{ alignSelf: 'flex-start' }} disabled={ingestionLoading}>
              {ingestionLoading ? 'Ingesting Stream...' : 'Simulate Mock AA Data Stream'}
            </button>
          </div>
        )}

        {/* Stored Transactions Table */}
        <div style={{ marginTop: '28px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
            <h4 style={{ fontSize: '16px', fontWeight: '700' }}>Stored Transactions ({userTransactions.length})</h4>
            <button className="btn-pill-secondary" style={{ padding: '6px 14px', fontSize: '12px' }} onClick={fetchTransactions} disabled={txLoading}>
              Refresh Table
            </button>
          </div>

          {userTransactions.length === 0 ? (
            <p className="no-tx-text">No transaction records stored yet. Use CSV upload or Mock AA simulation.</p>
          ) : (
            <div className="table-container-card">
              <table className="tx-table-editorial">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Date</th>
                    <th>Type</th>
                    <th>Amount (₹)</th>
                    <th>Description</th>
                    <th>Source</th>
                  </tr>
                </thead>
                <tbody>
                  {userTransactions.slice(0, 10).map((tx) => (
                    <tr key={tx.transaction_id}>
                      <td><code>{tx.transaction_id}</code></td>
                      <td>{new Date(tx.transaction_date).toLocaleDateString()}</td>
                      <td>
                        <span className={`status-tag ${tx.transaction_type.toLowerCase()}`}>
                          {tx.transaction_type}
                        </span>
                      </td>
                      <td style={{ fontWeight: '700', fontFamily: 'monospace' }}>
                        ₹{tx.amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </td>
                      <td>{tx.description || '-'}</td>
                      <td><span style={{ fontSize: '11px', color: '#666' }}>{tx.source}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* 3. PHASE 4 BEHAVIORAL FEATURES BENTO CARD */}
      {featuresData && (
        <div className="bento-card">
          <span className="eyebrow">Phase 4 Engine</span>
          <h3 className="bento-card-title">Deterministic Financial Behavior</h3>

          <div className="pillar-bento-grid" style={{ marginTop: '16px' }}>
            <div className="pillar-card">
              <div className="pillar-name">1. Income Stability</div>
              <div style={{ fontSize: '13px', marginTop: '8px' }}>
                <div>Total: <strong>₹{featuresData.income_stability.total_income.toFixed(2)}</strong></div>
                <div>Monthly: <strong>₹{featuresData.income_stability.average_monthly_income.toFixed(2)}</strong></div>
                <div>Active: <strong>{featuresData.income_stability.active_inflow_months} / 3 mos</strong></div>
              </div>
            </div>

            <div className="pillar-card">
              <div className="pillar-name">2. Expense Risk</div>
              <div style={{ fontSize: '13px', marginTop: '8px' }}>
                <div>Total: <strong>₹{featuresData.expense_risk.total_expense.toFixed(2)}</strong></div>
                <div>Monthly: <strong>₹{featuresData.expense_risk.average_monthly_expense.toFixed(2)}</strong></div>
                <div>ETI Ratio: <strong>{featuresData.expense_risk.expense_to_income_ratio ? featuresData.expense_risk.expense_to_income_ratio.toFixed(4) : 'N/A'}</strong></div>
              </div>
            </div>

            <div className="pillar-card">
              <div className="pillar-name">3. Repayment Capacity</div>
              <div style={{ fontSize: '13px', marginTop: '8px' }}>
                <div>Avg Bal: <strong>{featuresData.repayment_capacity.average_balance ? `₹${featuresData.repayment_capacity.average_balance.toFixed(2)}` : 'N/A'}</strong></div>
                <div>Min Bal: <strong>{featuresData.repayment_capacity.minimum_balance ? `₹${featuresData.repayment_capacity.minimum_balance.toFixed(2)}` : 'N/A'}</strong></div>
                <div>Buffer Ratio: <strong>{featuresData.repayment_capacity.cash_buffer_ratio ? featuresData.repayment_capacity.cash_buffer_ratio.toFixed(4) : 'N/A'}</strong></div>
              </div>
            </div>

            <div className="pillar-card">
              <div className="pillar-name">4. Business Growth</div>
              <div style={{ fontSize: '13px', marginTop: '8px' }}>
                <div>Inflow Growth: <strong>{featuresData.business_growth.inflow_volume_growth_rate ? `${(featuresData.business_growth.inflow_volume_growth_rate * 100).toFixed(1)}%` : 'N/A'}</strong></div>
                <div>Cash Trend: <strong>{featuresData.business_growth.net_cash_flow_trend}</strong></div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 4. PHASE 5 GRAPH & PHASE 6 ML BENTO GRID */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
        {graphData && (
          <div className="bento-card">
            <span className="eyebrow">Phase 5 Engine</span>
            <h3 className="bento-card-title">Transaction Graph</h3>
            <div style={{ fontSize: '13px', display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Unique Counterparties:</span>
                <strong>{graphData.counterparty_features.unique_counterparty_count}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Incoming (Credit) CPs:</span>
                <strong>{graphData.counterparty_features.incoming_counterparty_count}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Outgoing (Debit) CPs:</span>
                <strong>{graphData.counterparty_features.outgoing_counterparty_count}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Normalized Centrality:</span>
                <strong>{graphData.degree_features.normalized_degree_centrality.toFixed(4)}</strong>
              </div>
            </div>
          </div>
        )}

        {mlData && (
          <div className="bento-card" style={{ borderLeft: '4px solid #E53935' }}>
            <span className="eyebrow" style={{ color: '#E53935' }}>Phase 6 ML Engine</span>
            <h3 className="bento-card-title">Machine Learning Outputs</h3>
            <p className="bento-card-desc" style={{ fontSize: '12px', marginBottom: '12px' }}>
              ML outputs validate pipeline capability and are strictly EXCLUDED from Credit Health Score math.
            </p>

            <div style={{ fontSize: '13px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>XGBoost Probability:</span>
                <strong>{(mlData.xgboost_output.probability * 100).toFixed(2)}%</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Isolation Forest Flag:</span>
                <strong className={mlData.isolation_forest_output.is_anomaly ? 'text-warning' : 'text-success'}>
                  {mlData.isolation_forest_output.is_anomaly ? 'YES (Anomaly)' : 'NO (Normal)'}
                </strong>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 5. PHASE 8 SHAP & COUNTERFACTUAL BENTO GRID */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
        {shapData && (
          <div className="bento-card">
            <span className="eyebrow">Phase 8 Engine</span>
            <h3 className="bento-card-title">Top SHAP Contributors</h3>
            <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
              {shapData.top_positive_contributors.slice(0, 3).map((item) => (
                <div key={item.feature_name} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px' }}>
                  <span><code>{item.feature_name}</code></span>
                  <span style={{ color: '#16a34a', fontWeight: '700' }}>+{item.shap_value.toFixed(4)}</span>
                </div>
              ))}
              {shapData.top_negative_contributors.slice(0, 3).map((item) => (
                <div key={item.feature_name} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px' }}>
                  <span><code>{item.feature_name}</code></span>
                  <span style={{ color: '#b91c1c', fontWeight: '700' }}>{item.shap_value.toFixed(4)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {cfData && (
          <div className="bento-card">
            <span className="eyebrow">Phase 8 Engine</span>
            <h3 className="bento-card-title">Counterfactual Suggestions</h3>
            <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {cfData.counterfactuals.slice(0, 2).map((cf, idx) => (
                <div key={idx} style={{ background: '#F4F3F0', padding: '10px 14px', borderRadius: '16px', fontSize: '12px' }}>
                  <span style={{ color: '#16a34a', fontWeight: '800' }}>+{cf.score_improvement.toFixed(1)} pts: </span>
                  {cf.actionable_suggestion}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
