import React, { useState } from 'react'

import { API_BASE } from '../config'

export default function AuthModal({ initialTab = 'login', onAuthSuccess, onClose }) {
  const [authTab, setAuthTab] = useState(initialTab) // 'login' | 'register'
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState({ type: '', text: '' })

  // Form Inputs
  const [loginEmail, setLoginEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')

  const [regName, setRegName] = useState('')
  const [regEmail, setRegEmail] = useState('')
  const [regPassword, setRegPassword] = useState('')
  const [regRole, setRegRole] = useState('END_USER')

  const handleLogin = async (e) => {
    e.preventDefault()
    setLoading(true)
    setMessage({ type: '', text: '' })

    try {
      const response = await fetch(`${API_BASE}/api/v1/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: loginEmail, password: loginPassword }),
      })

      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Login failed')

      localStorage.setItem('creditsetu_token', data.access_token)
      onAuthSuccess(data.access_token, data.user)
    } catch (err) {
      setMessage({ type: 'error', text: err.message })
    } finally {
      setLoading(false)
    }
  }

  const handleRegister = async (e) => {
    e.preventDefault()
    setLoading(true)
    setMessage({ type: '', text: '' })

    try {
      const response = await fetch(`${API_BASE}/api/v1/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: regEmail,
          full_name: regName,
          password: regPassword,
          role: regRole,
        }),
      })

      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Registration failed')

      setMessage({
        type: 'success',
        text: `Account created successfully! ID: ${data.user_id}. You can now sign in.`,
      })
      setAuthTab('login')
      setLoginEmail(regEmail)
      setRegPassword('')
    } catch (err) {
      setMessage({ type: 'error', text: err.message })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bento-card" style={{ maxWidth: '520px', margin: '0 auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
        <div>
          <span className="eyebrow">Authentication</span>
          <h2 className="bento-card-title">{authTab === 'login' ? 'Sign In to CreditSetu' : 'Register Account'}</h2>
        </div>
        {onClose && (
          <button className="btn-pill-secondary" style={{ padding: '6px 12px', fontSize: '12px' }} onClick={onClose}>
            ✕
          </button>
        )}
      </div>

      <div style={{ display: 'flex', gap: '8px', marginBottom: '20px', background: '#F4F3F0', padding: '4px', borderRadius: '999px' }}>
        <button
          className={`btn-pill-secondary ${authTab === 'login' ? 'active' : ''}`}
          style={{ flex: 1, border: 'none', background: authTab === 'login' ? '#FFFFFF' : 'transparent' }}
          onClick={() => setAuthTab('login')}
        >
          Sign In
        </button>
        <button
          className={`btn-pill-secondary ${authTab === 'register' ? 'active' : ''}`}
          style={{ flex: 1, border: 'none', background: authTab === 'register' ? '#FFFFFF' : 'transparent' }}
          onClick={() => setAuthTab('register')}
        >
          Register Account
        </button>
      </div>

      {message.text && (
        <div className={`alert-box alert-${message.type}`} style={{ marginBottom: '16px' }}>
          {message.text}
        </div>
      )}

      {authTab === 'login' ? (
        <form onSubmit={handleLogin} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Email Address</label>
            <input
              type="email"
              required
              placeholder="vendor@creditsetu.org"
              value={loginEmail}
              onChange={(e) => setLoginEmail(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Password</label>
            <input
              type="password"
              required
              placeholder="••••••••"
              value={loginPassword}
              onChange={(e) => setLoginPassword(e.target.value)}
            />
          </div>

          <button type="submit" className="btn-pill-primary" style={{ marginTop: '8px' }} disabled={loading}>
            {loading ? 'Authenticating...' : 'Sign In'}
          </button>
        </form>
      ) : (
        <form onSubmit={handleRegister} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Full Name</label>
            <input
              type="text"
              required
              placeholder="Ramesh Kumar"
              value={regName}
              onChange={(e) => setRegName(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Email Address</label>
            <input
              type="email"
              required
              placeholder="ramesh.vendor@creditsetu.org"
              value={regEmail}
              onChange={(e) => setRegEmail(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Password</label>
            <input
              type="password"
              required
              minLength={6}
              placeholder="••••••••"
              value={regPassword}
              onChange={(e) => setRegPassword(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '13px', fontWeight: '700' }}>Account Role</label>
            <input type="text" value="END_USER (Vendor / Gig Worker)" disabled />
            <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
              Lender accounts are provisioned by an administrator.
            </span>
          </div>

          <button type="submit" className="btn-pill-primary" style={{ marginTop: '8px' }} disabled={loading}>
            {loading ? 'Creating Account...' : 'Register Account'}
          </button>
        </form>
      )}
    </div>
  )
}
