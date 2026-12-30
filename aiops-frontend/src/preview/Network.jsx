import { useState } from 'react'
import { offsets } from './model'
const nodes = [
  [
    'API gateway',
    15,
    58,
    offsets[2],
    'Checkout waits on Orders. Gateway p95 rises to 1.9 s.',
  ],
  [
    'Orders',
    43,
    42,
    offsets[1],
    'Orders blocks on Payments. Its p95 rises to 1.6 s.',
  ],
  [
    'Payments',
    70,
    24,
    0,
    'All 40 connections are busy. The first latency alert is here.',
  ],
  [
    'Postgres',
    88,
    51,
    null,
    'Query duration stayed near 12 ms in the sampled request.',
  ],
  [
    'Inventory',
    71,
    70,
    null,
    'Inventory remained within its usual range at 18 ms.',
  ],
  [
    'Identity',
    16,
    17,
    null,
    'Authentication stayed at 9 ms. No alert was recorded.',
  ],
  ['Shipping', 41, 79, null, 'Shipping stayed within its baseline at 26 ms.'],
]
export default function Network({ time, setTime, still }) {
  const [selected, pick] = useState(2)
  const [angle, rotate] = useState([0, 0])
  const [name, , , delay, note] = nodes[selected]
  function tilt(e) {
    if (still || e.pointerType === 'touch') return
    const b = e.currentTarget.getBoundingClientRect()
    rotate([
      ((e.clientX - b.left) / b.width - 0.5) * 22,
      ((e.clientY - b.top) / b.height - 0.5) * -16,
    ])
  }
  return (
    <div className="atlas">
      <div
        className="map"
        onPointerMove={tilt}
        onPointerLeave={() => rotate([0, 0])}
      >
        <div
          className="world"
          style={{
            transform:
              'perspective(1050px) rotateX(' +
              angle[1] +
              'deg) rotateY(' +
              angle[0] +
              'deg)',
          }}
        >
          <svg width="100%" height="100%" aria-hidden="true">
            {[
              [2, 1],
              [1, 0],
              [3, 2],
              [4, 1],
              [5, 0],
              [6, 1],
            ].map(([a, b], i) => (
              <g
                key={i}
                className={i < 2 && time >= nodes[b][3] ? 'affected' : ''}
              >
                {[0, 1].map((d) => (
                  <line
                    key={d}
                    x1={nodes[a][1] + '%'}
                    x2={nodes[b][1] + '%'}
                    y1={nodes[a][2] + '%'}
                    y2={nodes[b][2] + '%'}
                    className={d ? 'moving' : 'link'}
                  />
                ))}
              </g>
            ))}
          </svg>
          {nodes.map(([n, x, y, s], i) => {
            const hot = s != null && time >= s
            return (
              <button
                key={n}
                className={'station ' + (hot ? 'hot' : '')}
                aria-pressed={selected === i}
                style={{ left: x + '%', top: y + '%' }}
                onClick={() => pick(i)}
              >
                <span className="block">
                  <i />
                  <i />
                  <i />
                  {Array.from({ length: 9 }, (_, j) => (
                    <b
                      key={j}
                      style={{ '--h': (hot ? 17 : 4) + ((j * 7) % 11) + 'px' }}
                    />
                  ))}
                </span>
                <strong>{n}</strong>
                <small>
                  {hot ? (s ? '+' + s + 's' : 'First alert') : 'Normal'}
                </small>
              </button>
            )
          })}
        </div>
      </div>
      <div className="node-info">
        <b>{name}</b> {delay != null && time < delay ? 'No alert yet.' : note}
      </div>
      <div className="replay-slider">
        <span>Before</span>
        <input
          type="range"
          aria-label="Alert timeline in seconds"
          min="-6"
          max="25"
          value={time}
          onChange={(e) => setTime(+e.target.value)}
        />
        <span>
          {time > 0 ? '+' : ''}
          {time}s
        </span>
      </div>
    </div>
  )
}
