// AlertPanel: real-time alert stream from /ws/alerts, per SLICE_FRONT.md
import React from 'react'
import type { Alert } from '../types/gex'

interface Props {
  alerts: Alert[]
}

const AlertPanel: React.FC<Props> = ({ alerts }) => (
  <div className="alert-panel">
    {alerts.map((alert) => (
      <div key={alert.alert_id} className={`alert alert-${alert.priority.toLowerCase()}`}
        style={{ borderLeft: `4px solid ${alert.color}` }}>
        <div className="alert-header">
          <span className="alert-type">{alert.alert_type}</span>
          <span className="alert-time">{new Date(alert.triggered_at).toLocaleTimeString()}</span>
        </div>
        <div className="alert-message">{alert.message}</div>
      </div>
    ))}
  </div>
)

export default AlertPanel
