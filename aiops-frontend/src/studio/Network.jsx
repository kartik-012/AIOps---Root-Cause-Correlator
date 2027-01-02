import { useState, useRef } from 'react'
import { RotateCcw, Table2, Box, Minus, Plus } from 'lucide-react'

export default function Network({
  nodes,
  edges,
  rows,
  selected,
  pick,
  motion,
}) {
  const [angle, turn] = useState(-0.26),
    [scale, zoom] = useState(1),
    [table, list] = useState(false)
  const drag = useRef()
  const pos = nodes.map((name, i) => {
    const [x, z] =
      nodes.length <= 7
        ? [
            [-250, -20],
            [-126, -40],
            [8, -137],
            [0, 88],
            [170, -210],
            [193, -13],
            [172, 179],
          ][i]
        : [
            223 * Math.cos((i * 6.28) / nodes.length),
            211 * Math.sin((i * 6.28) / nodes.length),
          ]
    const depth = z * Math.cos(angle) + x * Math.sin(angle),
      k = 800 / (800 - depth * 0.28)
    return {
      name,
      x: 345 + k * (x * Math.cos(angle) - z * Math.sin(angle)),
      y: 191 + depth * 0.55,
      k,
      active: rows.some((r) => r.name === name && r.z),
    }
  })
  const map = new Map(pos.map((p) => [p.name, p]))
  return (
    <>
      <div className="st-tools">
        <button onClick={() => list(!table)}>
          {table ? <Box /> : <Table2 />}
          {table ? 'Map' : 'List'}
        </button>
        {!table && (
          <>
            <button
              aria-label="Zoom out"
              onClick={() => zoom(Math.max(0.6, scale - 0.1))}
            >
              <Minus />
            </button>
            <button
              aria-label="Zoom in"
              onClick={() => zoom(Math.min(1.6, scale + 0.1))}
            >
              <Plus />
            </button>
            <button
              aria-label="Reset camera"
              onClick={() => {
                zoom(1)
                turn(-0.26)
              }}
            >
              <RotateCcw />
            </button>
          </>
        )}
      </div>
      {table ? (
        <div className="st-list">
          {pos.map((p) => (
            <button key={p.name} onClick={() => pick(p.name)}>
              {p.name} · {p.active ? 'Alert' : 'No alert'} · Calls{' '}
              {edges
                .filter((e) => e[0] === p.name)
                .map((e) => e[1])
                .join(', ') || '—'}
            </button>
          ))}
        </div>
      ) : (
        <svg
          className="st-map"
          role="group"
          aria-label="Service graph. Drag to rotate or switch to list."
          viewBox="0 0 690 384"
          onPointerDown={(e) => {
            drag.current = [e.clientX, angle]
          }}
          onPointerMove={(e) => {
            if (drag.current && e.buttons)
              turn(drag.current[1] + (e.clientX - drag.current[0]) / 170)
          }}
          onPointerUp={() => (drag.current = null)}
          onPointerLeave={() => (drag.current = null)}
        >
          <defs>
            <pattern
              id="sgrid"
              width="30"
              height="18"
              patternUnits="userSpaceOnUse"
              patternTransform="skewX(-35)"
            >
              <circle cx="2" cy="2" r="1" fill="#284150" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#sgrid)" />
          <g
            transform={
              'translate(345 191) scale(' + scale + ') translate(-345 -191)'
            }
          >
            {edges.map(([a, b], i) => {
              const p = map.get(a),
                q = map.get(b)
              if (!p || !q) return null
              const alert = p.active && q.active
              const path = 'M' + p.x + ' ' + p.y + ' L' + q.x + ' ' + q.y
              return (
                <g key={i}>
                  <path
                    d={path}
                    stroke={alert ? '#fa8366' : '#456071'}
                    strokeWidth="2"
                    strokeDasharray={alert ? '' : '5 4'}
                  />
                  {alert && motion && (
                    <circle r="3.4" fill="#fff3c5">
                      <animateMotion
                        dur="2.1s"
                        repeatCount="indefinite"
                        path={path}
                      />
                    </circle>
                  )}
                </g>
              )
            })}
            {pos
              .sort((a, b) => a.y - b.y)
              .map(({ name, x, y, k, active }) => {
                const color = active ? '#ff856b' : '#54dec1'
                return (
                  <g
                    key={name}
                    role="button"
                    aria-label={name}
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') pick(name)
                    }}
                    onClick={() => pick(name)}
                    transform={
                      'translate(' + x + ' ' + y + ') scale(' + k + ')'
                    }
                    style={{ cursor: 'pointer', color }}
                  >
                    <title>{name}</title>
                    {selected === name && (
                      <ellipse
                        rx="49"
                        ry="25"
                        cy="10"
                        stroke={color}
                        fill={color}
                        fillOpacity=".07"
                        strokeDasharray="4 4"
                      />
                    )}
                    {[12, 5, -2].map((d) => (
                      <g
                        key={d}
                        transform={'translate(0 ' + d + ')'}
                        stroke={color}
                        strokeWidth="1.25"
                        strokeLinejoin="round"
                      >
                        <path
                          d="M-32 0 L0 15 32 0 V7 L0 22 -32 7Z"
                          fill="#112735"
                        />
                        <path
                          d="M-32 0L0 -15 32 0 0 15Z"
                          fill={active ? '#512b2a' : '#17433f'}
                        />
                      </g>
                    ))}
                    <circle r="5" cy="-3" fill={color} />
                    <text
                      textAnchor="middle"
                      y="53"
                      fontSize="14"
                      fontWeight="600"
                      stroke="#0a121b"
                      strokeWidth="5"
                      paintOrder="stroke"
                      fill={selected === name ? '#fff' : color}
                    >
                      {name.length > 17 ? name.slice(0, 15) + '…' : name}
                    </text>
                  </g>
                )
              })}
          </g>
        </svg>
      )}
    </>
  )
}
