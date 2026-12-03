import React from 'react'

export default function LandingPage({ onExploreClick, onLoginClick }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      {/* 1. ASYMMETRIC BENTO HERO GRID */}
      <section className="bento-hero-grid">
        {/* LEFT LARGE CARD: Statement & CTA */}
        <div className="bento-card hero-large-statement">
          <div>
            <span className="eyebrow">Alternative Credit Scoring</span>
            <h1 className="hero-headline">
              Credit access,<br />
              without the<br />
              traditional<br />
              <span className="accent">history.</span>
            </h1>
            <p className="hero-supporting-text">
              CreditSetu analyzes real transaction behavior to build explainable Credit Health Scores for street vendors, gig workers, and informally employed individuals underserved by credit bureaus.
            </p>
          </div>

          <div className="hero-cta-group">
            <button className="btn-pill-primary" onClick={onExploreClick}>
              Explore Platform →
            </button>
            <button className="btn-pill-secondary" onClick={onLoginClick}>
              Sign In
            </button>
          </div>
        </div>

        {/* CENTER CARD: Credit Health Score Visual */}
        <div className="bento-card hero-score-card">
          <div>
            <span className="eyebrow">Analytical Engine</span>
            <h3 className="bento-card-title">Credit Health Score</h3>
            <p style={{ fontSize: '13px', color: '#9CA3AF' }}>
              Deterministic 0–100 score aggregated across four equal 25% weighted pillars.
            </p>

            <div className="score-hero-display">
              <span className="score-big-num">82</span>
              <span className="score-max-num">/ 100</span>
            </div>
          </div>

          <div className="hero-pillar-mini-grid">
            <div className="mini-pillar-item">
              <div className="mini-pillar-name">Income Stability</div>
              <div className="mini-pillar-val">84.0</div>
            </div>
            <div className="mini-pillar-item">
              <div className="mini-pillar-name">Expense Risk</div>
              <div className="mini-pillar-val">76.5</div>
            </div>
            <div className="mini-pillar-item">
              <div className="mini-pillar-name">Repayment Cap.</div>
              <div className="mini-pillar-val">88.2</div>
            </div>
            <div className="mini-pillar-item">
              <div className="mini-pillar-name">Business Growth</div>
              <div className="mini-pillar-val">79.0</div>
            </div>
          </div>
        </div>

        {/* RIGHT CARD: Behavioral Signals */}
        <div className="bento-card hero-behavior-card">
          <div>
            <span className="eyebrow">Real Behavioral Signals</span>
            <h3 className="bento-card-title">Built from real financial activity</h3>
            <p className="bento-card-desc">
              Evaluates cash flow consistency, expense-to-income ratios, and transaction network centrality without relying on debt history.
            </p>

            <div className="behavior-indicator-list">
              <div className="behavior-item">
                <span className="behavior-label">Active Inflow Months</span>
                <span className="behavior-val">3 / 3 Months</span>
              </div>
              <div className="behavior-item">
                <span className="behavior-label">Expense-to-Income</span>
                <span className="behavior-val">0.42 (Low Risk)</span>
              </div>
              <div className="behavior-item">
                <span className="behavior-label">Unique Counterparties</span>
                <span className="behavior-val">14 Network Nodes</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 2. ASYMMETRIC SECONDARY BENTO GRID */}
      <section className="bento-features-grid" id="features">
        <div className="bento-card">
          <span className="eyebrow">Phase 4 Engine</span>
          <h3 className="bento-card-title">Behavioral Feature Extraction</h3>
          <p className="bento-card-desc">
            Computes 22 deterministic features measuring income coefficient of variation, cash buffer ratios, and inflow volume growth trends.
          </p>
        </div>

        <div className="bento-card" style={{ background: '#F4F3F0' }}>
          <span className="eyebrow">Phase 5 Engine</span>
          <h3 className="bento-card-title">Transaction Network Graph</h3>
          <p className="bento-card-desc">
            Maps banking and UPI transaction networks to derive degree centrality metrics, bi-directional counterparty relationships, and financial volume flow totals.
          </p>
        </div>

        <div className="bento-card">
          <span className="eyebrow">Phase 6 Engine</span>
          <h3 className="bento-card-title">Machine Learning Classification</h3>
          <p className="bento-card-desc">
            Dual XGBoost prototype classifier and Isolation Forest anomaly detector. Evaluated separately from the mathematical Credit Health Score.
          </p>
        </div>
      </section>

      {/* 3. DARK EDITORIAL SECTION */}
      <section className="dark-editorial-section">
        <div>
          <span className="eyebrow" style={{ color: '#F87171' }}>Governance & Transparency</span>
          <h2 className="dark-headline">
            Financial behavior<br />
            should speak<br />
            for itself.
          </h2>
        </div>

        <p className="dark-subtext">
          CreditSetu provides human underwriters with clear SHAP feature attributions and counterfactual sensitivity insights. Models describe behavioral data without making autonomous lending decisions.
        </p>

        <button className="dark-cta-btn" onClick={onLoginClick}>
          Get Started as Lender or Applicant →
        </button>
      </section>

      {/* 4. EXPLAINABILITY & COUNTERFACTUAL BENTO */}
      <section className="bento-features-grid" id="explainability">
        <div className="bento-card" style={{ gridColumn: 'span 2' }}>
          <span className="eyebrow">Phase 8 Engine</span>
          <h3 className="bento-card-title">SHAP Feature Explanations</h3>
          <p className="bento-card-desc">
            Uses tree explainer attributions to rank exact positive and negative feature contributions driving prototype model predictions, giving underwriters total visibility.
          </p>
        </div>

        <div className="bento-card">
          <span className="eyebrow">Phase 8 Engine</span>
          <h3 className="bento-card-title">Counterfactual Sensitivity</h3>
          <p className="bento-card-desc">
            Provides bounded, actionable feature change suggestions showing how specific financial improvements increase the calculated Credit Health Score.
          </p>
        </div>
      </section>
    </div>
  )
}
