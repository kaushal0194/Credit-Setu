import React from 'react'

export default function Navbar({ currentUser, token, onLoginClick, onRegisterClick, onLogout, activeTab, setActiveTab }) {
  return (
    <header className="navbar-pill">
      <div className="brand-area" onClick={() => setActiveTab('home')}>
        <span className="brand-dot"></span>
        <span className="brand-text">CreditSetu</span>
        <span className="brand-tag">AI Platform</span>
      </div>

      <nav className="nav-links">
        <button
          className={`nav-item ${activeTab === 'home' ? 'active' : ''}`}
          onClick={() => setActiveTab('home')}
        >
          Overview
        </button>
        {currentUser && (
          <button
            className={`nav-item ${activeTab === 'dashboard' ? 'active' : ''}`}
            onClick={() => setActiveTab('dashboard')}
          >
            {currentUser.role === 'LENDER' ? 'Lender Portal' : 'My Dashboard'}
          </button>
        )}
        <button
          className={`nav-item ${activeTab === 'features' ? 'active' : ''}`}
          onClick={() => setActiveTab('features')}
        >
          Features
        </button>
        <button
          className={`nav-item ${activeTab === 'governance' ? 'active' : ''}`}
          onClick={() => setActiveTab('governance')}
        >
          Governance
        </button>
      </nav>

      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
        {currentUser ? (
          <>
            <span className={`status-tag ${currentUser.role === 'LENDER' ? 'under_review' : 'approved'}`}>
              {currentUser.role === 'LENDER' ? 'LENDER' : 'END USER'}
            </span>
            <button className="nav-secondary-btn" onClick={onLogout}>
              Sign Out
            </button>
          </>
        ) : (
          <>
            <button className="nav-secondary-btn" onClick={onLoginClick}>
              Sign In
            </button>
            <button className="nav-cta-btn" onClick={onRegisterClick}>
              Get Started →
            </button>
          </>
        )}
      </div>
    </header>
  )
}
