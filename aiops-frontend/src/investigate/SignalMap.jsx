import { useEffect, useRef, useState } from 'react'
import { Pause, Play, RotateCcw } from 'lucide-react'
import { clock, elapsed } from './model'

const project = ([x, y, z]) => [x - y, (x + y) * 0.48 - z]
const points = (list) => list.map((p) => project(p).join(',')).join(' ')
function Block({ z, active }) {
  const h = 11,
    w = 31
  const top = [
    [-w, -w, z],
    [w, -w, z],
    [w, w, z],
    [-w, w, z],
  ]
  return (
    <g
      stroke="currentColor"
      strokeWidth="1.15"
      strokeOpacity={active ? 0.92 : 0.47}
      strokeLinejoin="round"
    >
      <polygon
        points={points([top[3], top[2], [w, w, z - h], [-w, w, z - h]])}
        fill="url(#leftFace)"
      />
      <polygon
        points={points([top[2], top[1], [w, -w, z - h], [w, w, z - h]])}
        fill="#0c202a"
      />
      <polygon points={points(top)} fill="url(#topFace)" />
      <polygon
        points={points(top)}
        fill="currentColor"
        fillOpacity={active ? 0.18 : 0.035}
      />
      <path
        d={`M-50 ${18 - z}l10 4.8m5 2.4 6 3`}
        strokeWidth="2.5"
        strokeLinecap="round"
      />
    </g>
  )
}

function Machine({ x, y, node, active, origin, picked, index }) {
  const color = !active ? '#718999' : origin ? '#ff906e' : '#a8edcf'
  return (
    <g transform={`translate(${x} ${y})`} style={{ color }}>
      <ellipse rx="97" ry="49" fill="currentColor" opacity=".065" />
      <ellipse
        rx="81"
        ry="39"
        fill="none"
        stroke="currentColor"
        strokeDasharray="3 6"
        strokeOpacity=".55"
      />
      {active && (
        <ellipse
          className="im-radar"
          rx="76"
          ry="36"
          fill="none"
          stroke="currentColor"
        />
      )}
      <g className="im-stack" style={{ animationDelay: -index * 0.87 + 's' }}>
        <Block z={5} active={active} />
        <Block z={23} active={active} />
        <Block z={41} active={active} />
        <g transform="translate(0 -41) scale(1 .5) rotate(45)">
          {[-1, 0, 1].map((i) => (
            <path
              key={i}
              d={`M-13 ${i * 10} h26`}
              stroke="currentColor"
              strokeWidth="5"
              strokeLinecap="round"
            />
          ))}
        </g>
      </g>
      <g transform="translate(0 66)">
        <rect
          x="-87"
          y="-17"
          width="174"
          height="34"
          rx="7"
          fill="#091820"
          stroke={picked ? 'currentColor' : '#2d424b'}
        />
        <circle cx="-72" r="3.5" fill="currentColor" />
        <text
          x="5"
          y="5"
          textAnchor="middle"
          fill={active ? '#ecf9f6' : '#a0b5bd'}
          fontSize="14"
          fontWeight="550"
        >
          {node.name.length > 19 ? node.name.slice(0, 17) + '…' : node.name}
        </text>
        <text
          y="39"
          textAnchor="middle"
          fontSize="13"
          fontFamily="monospace"
          fill="currentColor"
        >
          {elapsed(node.offset)}
        </text>
      </g>
    </g>
  )
}

export default function SignalMap({
  data,
  rows,
  selected,
  pick,
  still,
  player,
}) {
  const duration = rows.at(-1)?.offset || 0
  const [t, setTime] = useState(duration)
  const [playing, play] = useState(false)
  const [start, setStart] = useState(0)
  const art = useRef(null)
  const nodes = rows.filter(
    (r, i) => rows.findIndex((n) => n.service_id === r.service_id) === i,
  )
  const visible = nodes
    .slice(start, start + 3)
    .map((n, i) => ({
      ...n,
      x: 340 + (i - (Math.min(nodes.length - start, 3) - 1) / 2) * 213,
      y: 165 + (i === 1 ? -49 : 19),
    }))
  useEffect(() => {
    if (!playing) return
    let last = performance.now()
    const timer = setInterval(() => {
      const now = performance.now()
      const delta = now - last
      last = now
      if (!document.hidden)
        setTime((p) => Math.min(duration, p + (delta * duration) / 9000))
    }, 50)
    return () => clearInterval(timer)
  }, [playing, duration])
  useEffect(() => {
    if (!playing) return
    const index = rows.findLastIndex((r) => r.offset <= t)
    if (index >= 0) {
      pick(rows[index].id)
      setStart(
        3 *
          Math.floor(
            nodes.findIndex((n) => n.service_id === rows[index].service_id) / 3,
          ),
      )
    }
    if (t >= duration) play(false)
  }, [t, playing])
  useEffect(() => {
    if (!playing) {
      const idx = nodes.findIndex((n) => n.service_id === selected?.service_id)
      if (idx >= 0) {
        setStart(3 * Math.floor(idx / 3))
        setTime((p) => Math.max(selected.offset, p))
      }
    }
  }, [selected?.id])
  useEffect(() => {
    player.current = (row) => {
      play(false)
      pick(row.id)
      setTime(row.offset)
    }
    return () => {
      player.current = null
    }
  }, [player, pick])
  function seek(value) {
    play(false)
    setTime(value)
    const item = rows.findLast((r) => r.offset <= value)
    if (item) pick(item.id)
  }
  function tilt(e) {
    if (still || e.pointerType !== 'mouse') return
    const r = e.currentTarget.getBoundingClientRect()
    art.current.style.transform = `perspective(1100px) rotateY(${((e.clientX - r.left) / r.width - 0.5) * 9}deg) rotateX(${(0.5 - (e.clientY - r.top) / r.height) * 7}deg)`
  }
  if (!rows.length)
    return (
      <p className="im-empty">
        No timestamped alerts are linked to this incident.
      </p>
    )
  return (
    <div className="im-map">
      <div
        className="im-art"
        onPointerMove={tilt}
        onPointerLeave={() => (art.current.style.transform = '')}
      >
        <svg
          ref={art}
          viewBox="0 0 680 310"
          role="img"
          aria-label="Alert propagation. Dashed paths follow registered dependencies from a dependency to its caller."
        >
          <defs>
            <pattern
              id="isoGrid"
              width="72"
              height="36"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M0 18L36 0L72 18L36 36Z"
                stroke="#80cece"
                strokeOpacity=".13"
                fill="none"
              />
              <circle cy="18" r="1.4" fill="#8dcabb" opacity=".36" />
            </pattern>
            <linearGradient id="topFace" x2=".9" y2=".45">
              <stop stopColor="#365160" />
              <stop offset="1" stopColor="#0e202b" />
            </linearGradient>
            <linearGradient id="leftFace">
              <stop stopColor="#12252c" />
              <stop offset="1" stopColor="#284552" />
            </linearGradient>
          </defs>
          <rect width="680" height="310" fill="url(#isoGrid)" />
          {data.assessment.edges.map((edge, i) => {
            const a = visible.find((n) => n.service_id === edge.to),
              b = visible.find((n) => n.service_id === edge.from)
            if (!a || !b || a === b) return null
            const d = `M${a.x} ${a.y} Q${(a.x + b.x) / 2} ${Math.min(a.y, b.y) - 75} ${b.x} ${b.y}`
            const on = a.offset <= t
            return (
              <g key={i} fill="none" stroke={on ? '#8df2d3' : '#587481'}>
                <path d={d} strokeWidth="9" opacity=".07" />
                <path d={d} strokeDasharray="4 6" strokeWidth="1.6" />
                {on && !still && (
                  <circle r="3.8" fill="#ddfff2">
                    <animateMotion
                      path={d}
                      dur="2.4s"
                      repeatCount="indefinite"
                    />
                  </circle>
                )}
              </g>
            )
          })}
          {visible.map((node, i) => (
            <g
              key={node.id}
              style={{ cursor: 'pointer' }}
              onClick={() => {
                player.current?.(node)
              }}
            >
              <Machine
                {...node}
                node={node}
                index={i}
                active={node.offset <= t}
                picked={node.service_id === selected?.service_id}
                origin={node.service_id === data.incident.root_cause_service_id}
              />
            </g>
          ))}
        </svg>
      </div>
      <div className="im-mapkey">
        <span>Dependency → caller{duration > 0 ? ' · 9s playback' : ''}</span>
        <span>
          {nodes.length > 3
            ? `Services ${start + 1}–${start + visible.length} of ${nodes.length}`
            : 'Alert time · UTC'}
        </span>
      </div>
      <div className="im-player">
        <button
          disabled={!duration}
          aria-label={playing ? 'Pause replay' : 'Play replay'}
          onClick={() => {
            if (t >= duration) setTime(0)
            play(!playing)
          }}
        >
          {playing ? <Pause /> : <Play />}
        </button>
        <button aria-label="Restart replay" onClick={() => seek(0)}>
          <RotateCcw />
        </button>
        <time>{clock(new Date(rows[0].time + t * 1000).toISOString())}</time>
        <input
          type="range"
          aria-label="Incident time"
          min="0"
          max={duration || 1}
          disabled={!duration}
          step="any"
          value={t}
          onChange={(e) => seek(Number(e.target.value))}
        />
        <time>
          {elapsed(t)} / {duration.toFixed(1)}s
        </time>
      </div>
    </div>
  )
}
