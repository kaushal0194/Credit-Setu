import { useState, useEffect } from 'react'
import './App.css'
import Navbar from './components/Navbar'
import LandingPage from './components/LandingPage'
import AuthModal from './components/AuthModal'
import UserDashboard from './components/UserDashboard'
import LenderDashboard from './components/LenderDashboard'
import CreditBotWidget from './components/CreditBotWidget'
import Footer from './components/Footer'

import { API_BASE } from './config'

function App() {
  // Navigation & View State
  const [activeTab, setActiveTab] = useState('home') // 'home' | 'dashboard' | 'features' | 'governance' | 'auth'
  const [authInitialTab, setAuthInitialTab] = useState('login')

  // Auth & User State
  const [token, setToken] = useState(localStorage.getItem('creditsetu_token') || '')
  const [currentUser, setCurrentUser] = useState(null)
  const [selectedApplicantIdForBot, setSelectedApplicantIdForBot] = useState(null)

  // Health Check State
  const [healthStatus, setHealthStatus] = useState({ loading: true, connected: false, data: null, error: null })

  const checkHealth = async () => {
    setHealthStatus({ loading: true, connected: false, data: null, error: null })
    try {
      const response = await fetch(`${API_BASE}/health`)
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
      const data = await response.json()
      setHealthStatus({ loading: false, connected: true, data, error: null })
    } catch (err) {
      setHealthStatus({ loading: false, connected: false, data: null, error: err.message })
    }
  }

  const fetchProfile = async (authToken) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/auth/me`, {
        headers: { Authorization: `Bearer ${authToken}` },
      })
      if (!response.ok) throw new Error('Session expired or invalid')
      const userData = await response.json()
      setCurrentUser(userData)
    } catch (err) {
      localStorage.removeItem('creditsetu_token')
      setToken('')
      setCurrentUser(null)
    }
  }

  useEffect(() => {
    checkHealth()
    if (token) {
      fetchProfile(token)
    }
  }, [token])

  const handleAuthSuccess = (newToken, user) => {
    setToken(newToken)
    setCurrentUser(user)
    setActiveTab('dashboard')
  }

  const handleLogout = () => {
    localStorage.removeItem('creditsetu_token')
    setToken('')
    setCurrentUser(null)
    setActiveTab('home')
  }

  const openLogin = () => {
    setAuthInitialTab('login')
    setActiveTab('auth')
  }

  const openRegister = () => {
    setAuthInitialTab('register')
    setActiveTab('auth')
  }

  return (
    <div className="app-wrapper">
      {/* Floating Pill Header */}
      <Navbar
        currentUser={currentUser}
        token={token}
        onLoginClick={openLogin}
        onRegisterClick={openRegister}
        onLogout={handleLogout}
        activeTab={activeTab}
        setActiveTab={setActiveTab}
      />

      {/* Main Content Area */}
      <main style={{ minHeight: '600px' }}>
        {activeTab === 'home' && (
          <LandingPage
            onExploreClick={() => setActiveTab('features')}
            onLoginClick={openLogin}
          />
        )}

        {activeTab === 'auth' && (
          <AuthModal
            initialTab={authInitialTab}
            onAuthSuccess={handleAuthSuccess}
            onClose={() => setActiveTab('home')}
          />
        )}

        {activeTab === 'dashboard' && (
          <>
            {currentUser ? (
              currentUser.role === 'LENDER' ? (
                <LenderDashboard
                  token={token}
                  currentUser={currentUser}
                  onSelectApplicantForBot={(applicantId) => setSelectedApplicantIdForBot(applicantId)}
                />
              ) : (
                <UserDashboard
                  token={token}
                  currentUser={currentUser}
                />
              )
            ) : (
              <AuthModal
                initialTab="login"
                onAuthSuccess={handleAuthSuccess}
              />
            )}
          </>
        )}

        {activeTab === 'features' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <div className="bento-card">
              <span className="eyebrow">Platform Capabilities</span>
              <h2 className="bento-card-title">Comprehensive 9-Phase Architecture</h2>
              <p className="bento-card-desc">
                CreditSetu combines transactional feature engineering, financial network graphs, machine learning anomaly classification, deterministic score engines, SHAP explainability, counterfactual sensitivity analysis, and lender portals.
              </p>
            </div>
            <LandingPage onExploreClick={() => setActiveTab('dashboard')} onLoginClick={openLogin} />
          </div>
        )}

        {activeTab === 'governance' && (
          <div className="bento-card" style={{ maxWidth: '900px', margin: '0 auto' }}>
            <span className="eyebrow">Governance & Ethics</span>
            <h2 className="bento-card-title">CreditSetu Governance Policy</h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', marginTop: '16px' }}>
              <div style={{ background: '#F4F3F0', padding: '16px', borderRadius: '16px' }}>
                <h4 style={{ fontSize: '15px', marginBottom: '4px' }}>1. Human-in-the-Loop Underwriting</h4>
                <p style={{ fontSize: '13px', color: '#666' }}>
                  The Credit Health Score (0–100) is a decision-support metric. CreditSetu does NOT automatically approve or reject loans. All underwriting verdicts are assigned manually by human Lender officers.
                </p>
              </div>

              <div style={{ background: '#F4F3F0', padding: '16px', borderRadius: '16px' }}>
                <h4 style={{ fontSize: '15px', marginBottom: '4px' }}>2. ML Output Separation</h4>
                <p style={{ fontSize: '13px', color: '#666' }}>
                  Phase 6 Machine Learning outputs (XGBoost probabilities & Isolation Forest anomaly flags) validate pipeline capabilities and are strictly EXCLUDED from Phase 7 Credit Health Score math.
                </p>
              </div>

              <div style={{ background: '#F4F3F0', padding: '16px', borderRadius: '16px' }}>
                <h4 style={{ fontSize: '15px', marginBottom: '4px' }}>3. Data Privacy & Grounded CreditBot</h4>
                <p style={{ fontSize: '13px', color: '#666' }}>
                  Single-tenant JWT data isolation guarantees that applicant data is accessible only to the authenticated user and authorized lenders. CreditBot responses are strictly grounded in analytical engine context.
                </p>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Floating CreditBot Assistant */}
      {currentUser && (
        <CreditBotWidget
          token={token}
          currentUser={currentUser}
          selectedApplicantId={selectedApplicantIdForBot}
        />
      )}

      {/* Large Dark Rounded Footer */}
      <Footer />
    </div>
  )
}

export default App
