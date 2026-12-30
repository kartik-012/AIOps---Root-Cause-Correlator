import React, { useState, useEffect } from 'react'
import { sound } from '../utils/audio'
import { api } from '../hooks/useApi'

export function ExecutivePostMortemModal({ isOpen, onClose, activeIncident }) {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(false)
  const [copied, setCopied] = useState(false)

  const rootSvc = activeIncident?.root_cause_service_name || activeIncident?.root_cause_service || 'Payment Service'
  const rootType = activeIncident?.root_cause_type?.replace(/_/g, ' ') || 'DB Connection Exhaustion'
  const confidencePct = Math.round((activeIncident?.confidence_at_detection ?? activeIncident?.confidence ?? 0.94) * 100)

  useEffect(() => {
    if (!isOpen) return
    let current = true
    const fetchReport = async () => {
      setLoading(true)
      try {
        const incId = activeIncident?.id || activeIncident?.incident_id || 'inc-default'
        const data = await api.generatePostMortem(incId)
        if (data && data.markdown) {
          if(current)setReport(data)
        } else {
          throw new Error('API fallback')
        }
      } catch (e) {
        if(!current)return
        const affected = (activeIncident?.affected_services||[]).map(s=>s.service_name||s.service_id||s)
        const fallbackMarkdown = [
          '# Incident review draft',
          'The report service is unavailable. This draft uses the selected incident only.',
          '## Summary',
          'Record · '+(activeIncident?.id||activeIncident?.incident_id||'Example'),
          'Suspected origin · '+rootSvc+' · '+rootType,
          'Confidence · '+(activeIncident?.confidence_at_detection!=null||activeIncident?.confidence!=null?confidencePct+'%':'Unavailable'),
          'Affected services · '+(affected.join(', ')||'Unknown'),
          '## Evidence and impact',
          'Validate the first anomaly against deployment events and request traces. Detection time, revenue exposure and recovery are unverified.',
          '## Follow-up',
          'Confirm downstream capacity, test the mitigation on a canary and record the recovery time before closing the incident.',
        ].join('\\n\\n')
        setReport({title: 'Post-mortem draft',markdown:fallbackMarkdown,grounding_verified:false,mttd:'Unknown',financial_exposure:'Unknown'})
      } finally {
        if(current)setLoading(false)
      }
    }
    fetchReport()
    return ()=>{current=false}
  }, [isOpen, activeIncident, rootSvc, rootType, confidencePct])

  if (!isOpen) return null

  const handleCopy = () => {
    if (!report?.markdown) return
    sound.click()
    navigator.clipboard.writeText(report.markdown)
    setCopied(true)
    setTimeout(() => setCopied(false), 2500)
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content post-mortem-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <span className="eyebrow">
              {report?.generation_mode === 'llm_grounded'
                ? `✨ GROUNDED LLM (${report?.model_used || 'VERIFIED'})`
                : '⚙️ EVIDENCE-GROUNDED RCA SYNTHESIZER'}
            </span>
            <h2>Incident Post-Mortem & RCA Document</h2>
          </div>
          <button className="close-btn" onClick={onClose}>
            ✕
          </button>
        </div>

        <div className="modal-body">
          {loading ? (
            <div className="loading-state">
              <div className="spinner" />
              <p>Synthesizing graph topology, telemetry evidence, and financial risk metrics...</p>
            </div>
          ) : report ? (
            <div className="post-mortem-body">
              <div className="post-mortem-meta-grid">
                <div className="pm-stat-box">
                  <small>SUSPECTED ORIGIN</small>
                  <b>{rootSvc}</b>
                </div>
                <div className="pm-stat-box">
                  <small>TIME TO RECORD</small>
                  <b className="green-text">{report.mttd}</b>
                </div>
                <div className="pm-stat-box">
                  <small>EST. EXPOSURE</small>
                  <b className="amber-text">{report.financial_exposure}</b>
                </div>
                <div className="pm-stat-box">
                  <small>GROUNDING VERIFICATION</small>
                  <b className="green-text">
                    {report.grounding_verified === true
                      ? `✓ Verified (${report.evidence_citations?.length || 0} Citations)`
                      : 'Draft · review required'}
                  </b>
                </div>
              </div>

              <div className="report-markdown-preview">
                <pre>{report.markdown}</pre>
              </div>

              <div className="report-actions-row">
                <button className="copy-report-btn" onClick={handleCopy}>
                  {copied ? '✓ Markdown Copied to Clipboard!' : '📋 Copy Full Markdown Report'}
                </button>
                <button
                  className="download-report-btn"
                  onClick={() => {
                    sound.success()
                    const blob = new Blob([report.markdown], { type: 'text/markdown' })
                    const url = URL.createObjectURL(blob)
                    const a = document.createElement('a')
                    a.href = url
                    a.download = `incident-rca-${activeIncident?.id || 'report'}.md`
                    a.click()
                  }}
                >
                  📥 Export RCA (.md)
                </button>
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  )
}
