// LevelLadderPanel: displays next 5 up/down levels from spot, per SLICE_FRONT.md Section 10.1
import React from 'react'
import type { LevelItem } from '../types/gex'

interface Props {
  levels: LevelItem[]
}

const LevelLadderPanel: React.FC<Props> = ({ levels }) => (
  <table className="level-ladder-panel">
    <thead>
      <tr>
        <th>Level Type</th>
        <th>Price</th>
        <th>Dist</th>
        <th>Conf</th>
        <th>Void</th>
      </tr>
    </thead>
    <tbody>
      {levels.map((lvl, i) => (
        <tr key={i}>
          <td>{lvl.level_type}</td>
          <td>{lvl.price.toFixed(2)}</td>
          <td>{lvl.distance_pts > 0 ? '+' : ''}{lvl.distance_pts.toFixed(2)}</td>
          <td>{lvl.confidence}</td>
          <td>{lvl.void_before ? '●' : ''}</td>
        </tr>
      ))}
    </tbody>
  </table>
)

export default LevelLadderPanel
