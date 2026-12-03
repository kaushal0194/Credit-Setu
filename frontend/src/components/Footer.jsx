import React from 'react'

export default function Footer() {
  return (
    <footer className="dark-footer">
      <div className="footer-top">
        <div>
          <div className="footer-brand">
            <span style={{ color: '#E53935' }}>● </span>CreditSetu
          </div>
          <p className="footer-desc">
            AI-Powered Alternative Credit Scoring for the Credit-Invisible. Empowering gig workers, micro-entrepreneurs, and informal merchants.
          </p>
        </div>

        <div className="footer-links">
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <span style={{ color: '#FFFFFF', fontWeight: '700', fontSize: '13px', textTransform: 'uppercase' }}>Platform</span>
            <a href="#overview" className="footer-link">Overview</a>
            <a href="#pillars" className="footer-link">Four Pillars</a>
            <a href="#ml" className="footer-link">ML Engine</a>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <span style={{ color: '#FFFFFF', fontWeight: '700', fontSize: '13px', textTransform: 'uppercase' }}>Governance</span>
            <a href="#explainability" className="footer-link">SHAP Attributions</a>
            <a href="#counterfactuals" className="footer-link">Counterfactuals</a>
            <a href="#disclaimer" className="footer-link">Lender Authority</a>
          </div>
        </div>
      </div>

      <div className="footer-bottom">
        <div>&copy; 2026 CreditSetu &bull; Phase 9 Complete Implementation</div>
        <div>
          <span>Decision-Support Prototype &bull; Human-in-the-Loop Underwriting</span>
        </div>
      </div>
    </footer>
  )
}
