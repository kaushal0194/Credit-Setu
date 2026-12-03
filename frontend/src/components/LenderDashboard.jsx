import React, { useState, useEffect } from 'react'
import ApplicantDetailView from './ApplicantDetailView'

import { API_BASE } from '../config'

export default function LenderDashboard({ token, currentUser, onSelectApplicantForBot }) {
  const [applicants, setApplicants] = useState([])
  const [totalCount, setTotalCount] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  // Filters & Search
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('')

  // Selected Applicant for 360 Report View
  const [selectedApplicantId, setSelectedApplicantId] = useState(null)

  const fetchApplicants = async () => {
    setLoading(true)
    setError(null)
    try {
      let url = `${API_BASE}/api/v1/lender/applicants?page=1&page_size=50`
      if (searchQuery.trim()) {
        url += `&search=${encodeURIComponent(searchQuery.trim())}`
      }
      if (statusFilter.trim()) {
        url += `&status=${encodeURIComponent(statusFilter.trim())}`
      }

      const response = await fetch(url, {
        headers: { Authorization: `Bearer ${token}` },
      })

      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Failed to fetch applicants list')

      setApplicants(data.applicants || [])
      setTotalCount(data.total_applicants || 0)

      if (data.applicants && data.applicants.length > 0 && !selectedApplicantId) {
        onSelectApplicantForBot(data.applicants[0].user_id)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchApplicants()
  }, [statusFilter])

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    fetchApplicants()
  }

  const handleSelectApplicant = (applicantId) => {
    setSelectedApplicantId(applicantId)
    onSelectApplicantForBot(applicantId)
  }

  if (selectedApplicantId) {
    return (
      <ApplicantDetailView
        token={token}
        applicantId={selectedApplicantId}
        onBack={() => setSelectedApplicantId(null)}
      />
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Header Card */}
      <div className="bento-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <span className="eyebrow">Phase 9 Lender Portal</span>
            <h2 className="bento-card-title">NBFC Underwriter Portal</h2>
            <p className="bento-card-desc">
              Search applicants, inspect 360° credit reports across Phase 4–8 analytics, and assign human underwriting verdicts.
            </p>
          </div>
          <button className="btn-pill-secondary" onClick={fetchApplicants} disabled={loading}>
            {loading ? 'Refreshing...' : 'Refresh Applicants'}
          </button>
        </div>

        {error && <div className="alert-box alert-error" style={{ marginBottom: '16px' }}>{error}</div>}

        {/* Search & Filter Controls */}
        <form onSubmit={handleSearchSubmit} style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'flex-end', marginTop: '16px' }}>
          <div style={{ flex: '1', minWidth: '240px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '12px', fontWeight: '700', textTransform: 'uppercase', color: '#666' }}>Search Applicant</label>
            <input
              type="text"
              placeholder="Search by name, email, or user_id..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <div style={{ width: '220px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '12px', fontWeight: '700', textTransform: 'uppercase', color: '#666' }}>Application Status</label>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">ALL STATUSES</option>
              <option value="SUBMITTED">SUBMITTED</option>
              <option value="UNDER_REVIEW">UNDER_REVIEW</option>
              <option value="APPROVED">APPROVED</option>
              <option value="REJECTED">REJECTED</option>
              <option value="INFO_REQUIRED">INFO_REQUIRED</option>
            </select>
          </div>

          <button type="submit" className="btn-pill-primary" style={{ padding: '12px 24px' }} disabled={loading}>
            Filter Applicants
          </button>
        </form>
      </div>

      {/* Applicant Listing Table */}
      <div className="bento-card">
        <h3 className="bento-card-title" style={{ fontSize: '20px', marginBottom: '16px' }}>
          Registered Credit Applicants ({totalCount})
        </h3>

        {applicants.length === 0 ? (
          <p className="bento-card-desc">No applicants found matching the search criteria.</p>
        ) : (
          <div className="table-container-card" style={{ padding: 0, border: 'none' }}>
            <table className="tx-table-editorial">
              <thead>
                <tr>
                  <th>Applicant ID</th>
                  <th>Full Name</th>
                  <th>Email</th>
                  <th>Tx Count</th>
                  <th>Credit Health Score</th>
                  <th>Review Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {applicants.map((app) => (
                  <tr key={app.user_id}>
                    <td><code>{app.user_id}</code></td>
                    <td style={{ fontWeight: '700' }}>{app.full_name}</td>
                    <td>{app.email}</td>
                    <td><strong>{app.transaction_count}</strong> txs</td>
                    <td>
                      {app.credit_health_score !== null ? (
                        <span style={{ fontWeight: '800', color: '#E53935' }}>
                          {app.credit_health_score.toFixed(1)} / 100
                        </span>
                      ) : (
                        <span style={{ color: '#777777', fontSize: '12px' }}>INSUFFICIENT_DATA</span>
                      )}
                    </td>
                    <td>
                      <span className={`status-tag ${app.latest_application_status.toLowerCase()}`}>
                        {app.latest_application_status}
                      </span>
                    </td>
                    <td>
                      <button
                        className="btn-pill-secondary"
                        style={{ padding: '6px 14px', fontSize: '12px' }}
                        onClick={() => handleSelectApplicant(app.user_id)}
                      >
                        Inspect 360° Report →
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
