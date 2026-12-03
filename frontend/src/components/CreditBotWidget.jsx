import React, { useState, useEffect, useRef } from 'react'

import { API_BASE } from '../config'

export default function CreditBotWidget({ token, currentUser, selectedApplicantId }) {
  const [isOpen, setIsOpen] = useState(false)
  const [messages, setMessages] = useState([
    {
      sender: 'bot',
      text: `Hello ${currentUser?.full_name || 'there'}! I am CreditBot, your AI analytical assistant. Ask me questions about Credit Health Scores, 4 Pillars, SHAP feature contributors, counterfactual suggestions, or ML outputs.`,
      category: 'WELCOME',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ])
  const [inputMessage, setInputMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const chatEndRef = useRef(null)

  const scrollToBottom = () => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    if (isOpen) {
      scrollToBottom()
    }
  }, [messages, isOpen])

  const sendMessage = async (textToSend) => {
    const queryText = textToSend || inputMessage
    if (!queryText || !queryText.trim()) return

    const userMsg = {
      sender: 'user',
      text: queryText.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    }

    setMessages((prev) => [...prev, userMsg])
    if (!textToSend) setInputMessage('')
    setLoading(true)
    setError(null)

    try {
      const payload = {
        message: queryText.trim(),
        applicant_id: currentUser?.role === 'LENDER' ? selectedApplicantId : undefined,
      }

      const response = await fetch(`${API_BASE}/api/v1/creditbot/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      })

      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'CreditBot failed to respond')

      const botMsg = {
        sender: 'bot',
        text: data.answer,
        category: data.category,
        disclosure: data.governance_disclosure,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }

      setMessages((prev) => [...prev, botMsg])
    } catch (err) {
      setError(err.message)
      setMessages((prev) => [
        ...prev,
        {
          sender: 'bot',
          text: `Error: ${err.message}`,
          category: 'ERROR',
          isError: true,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  const handleQuickQuestion = (qText) => {
    sendMessage(qText)
  }

  const handleClearChat = () => {
    setMessages([
      {
        sender: 'bot',
        text: `Chat history cleared. Ask CreditBot any analytical question.`,
        category: 'SYSTEM',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      },
    ])
    setError(null)
  }

  return (
    <div className="creditbot-container">
      {/* Floating Circular Launcher Button */}
      <button
        className="creditbot-launcher"
        onClick={() => setIsOpen(!isOpen)}
        title="Open CreditBot Assistant"
      >
        <span className="bot-icon" style={{ fontSize: '18px' }}>🤖</span>
        <span className="bot-label">CreditBot</span>
      </button>

      {/* Chat Drawer Window */}
      {isOpen && (
        <div className="creditbot-window">
          <div className="creditbot-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span style={{ fontSize: '22px' }}>🤖</span>
              <div>
                <h3 className="bot-title">CreditBot AI Assistant</h3>
                <p className="bot-subtitle">
                  {currentUser?.role === 'LENDER'
                    ? `Context: Applicant ${selectedApplicantId || 'Default'}`
                    : `Context: ${currentUser?.full_name}`}
                </p>
              </div>
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button className="clear-btn" onClick={handleClearChat} title="Clear Chat">
                Clear
              </button>
              <button className="close-btn" onClick={() => setIsOpen(false)} title="Close Drawer">
                ✕
              </button>
            </div>
          </div>

          <div className="creditbot-body">
            {/* Messages Feed */}
            {messages.map((msg, idx) => (
              <div key={idx} className={`chat-bubble-row ${msg.sender}`}>
                <div className={`chat-bubble ${msg.sender} ${msg.isError ? 'error-bubble' : ''}`}>
                  <p className="bubble-text">{msg.text}</p>
                  {msg.category && msg.category !== 'WELCOME' && msg.category !== 'SYSTEM' && (
                    <span className="category-tag">Topic: {msg.category}</span>
                  )}
                  <span className="timestamp">{msg.timestamp}</span>
                </div>
              </div>
            ))}
            {loading && (
              <div className="chat-bubble-row bot">
                <div className="chat-bubble bot loading-bubble">
                  <span style={{ fontSize: '12px', color: '#666' }}>Analyzing analytical engine context...</span>
                </div>
              </div>
            )}
            <div ref={chatEndRef} />
          </div>

          {/* Quick Question Suggestions */}
          <div className="quick-questions-bar">
            <span className="quick-label">Suggested:</span>
            <button className="q-pill" onClick={() => handleQuickQuestion("What is the Credit Health Score?")}>
              Credit Health Score
            </button>
            <button className="q-pill" onClick={() => handleQuickQuestion("What are the strongest negative contributors?")}>
              Negative SHAP
            </button>
            <button className="q-pill" onClick={() => handleQuickQuestion("What do counterfactual suggestions indicate?")}>
              Counterfactuals
            </button>
            <button className="q-pill" onClick={() => handleQuickQuestion("Is ML output included in the score?")}>
              Is ML in Score?
            </button>
            <button className="q-pill" onClick={() => handleQuickQuestion("Is loan approved?")}>
              Loan Status
            </button>
          </div>

          {/* Input Box with MANDATORY VISIBLE TEXT */}
          <form
            className="creditbot-input-form"
            onSubmit={(e) => {
              e.preventDefault()
              sendMessage()
            }}
          >
            <input
              type="text"
              className="chat-input"
              placeholder="Ask CreditBot a question..."
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              disabled={loading}
              style={{ color: '#151515 !important', backgroundColor: '#FFFFFF !important' }}
            />
            <button type="submit" className="btn-pill-primary" style={{ padding: '8px 16px', fontSize: '13px' }} disabled={loading || !inputMessage.trim()}>
              Send
            </button>
          </form>
        </div>
      )}
    </div>
  )
}
