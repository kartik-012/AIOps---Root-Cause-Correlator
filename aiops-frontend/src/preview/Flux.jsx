import { useEffect, useRef } from 'react'

// Perspective projection of helical line bundles. Canvas keeps the preview usable
// without a GPU or WebGL context (including headless interview screen shares).
export default function Flux({ still }) {
  const ref = useRef(null)
  useEffect(() => {
    const el = ref.current,
      ctx = el.getContext('2d')
    if (!ctx) return
    let w,
      h,
      frame,
      last = -100,
      phase = 0,
      mx = 0,
      my = 0,
      ax = 0,
      ay = 0,
      visible = true
    const size = () => {
      const dpr = Math.min(
        devicePixelRatio || 1,
        el.clientWidth < 600 ? 1.25 : 1.65,
      )
      w = el.clientWidth
      h = el.clientHeight
      el.width = w * dpr
      el.height = h * dpr
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      if (still) paint()
    }
    function paint() {
      if (!w || !h) return
      ctx.clearRect(0, 0, w, h)
      const x0 = w * 0.55 + ax * w * 0.045,
        y0 = h * 0.5 + ay * h * 0.07,
        R = Math.min(w * 0.36, h * 0.42)
      ctx.globalCompositeOperation = 'lighter'
      const light = ctx.createRadialGradient(x0, y0, 0, x0, y0, R * 0.61)
      light.addColorStop(0, '#ff9938aa')
      light.addColorStop(0.2, '#ff672046')
      light.addColorStop(1, '#ff572000')
      ctx.fillStyle = light
      ctx.fillRect(0, 0, w, h)
      const count = w < 550 ? 86 : 162
      for (let side of [-1, 1]) {
        const rgb = side < 0 ? '92,236,219' : '255,113,72'
        for (let j = 0; j < count; j++) {
          const angle = j * 2.399963 + phase * 0.32,
            radius = 0.26 + 0.74 * Math.sqrt((j + 1) / count)
          const u0 = (j * 0.61803 + side * phase * 0.146) % 1
          let px, py
          ctx.beginPath()
          for (let k = 0; k <= 52; k++) {
            const u = k / 52,
              theta =
                angle +
                side * u * 4.9 +
                Math.sin(phase * 0.58 + u * 4) * 0.32 +
                ax * 0.36
            const radial =
              radius *
              R *
              (0.084 +
                Math.sin(1.95 * u) *
                  (0.78 + 0.17 * Math.sin(angle * 3 + phase * 0.6)))
            const z = radial * Math.cos(theta)
            const depth = 1 / (1 - z / (R * 3.8))
            const x =
              x0 + depth * (side * u * w * 0.67 + z * (0.15 + ax * 0.26))
            const y =
              y0 +
              depth *
                (radial * Math.sin(theta) +
                  z * ay * 0.32 +
                  side * R * 0.22 * Math.sin(u * 5.7))
            ctx.lineTo(x, y)
            if (k === Math.floor(((1 - u0) % 1) * 52)) {
              px = x
              py = y
            }
          }
          const a = 0.085 + 0.34 * Math.pow(0.5 + 0.5 * Math.sin(angle * 2), 4)
          ctx.strokeStyle = 'rgba(' + rgb + ',' + a + ')'
          ctx.lineWidth = 0.45 + a
          ctx.stroke()
          if (px) {
            ctx.fillStyle = 'rgba(' + rgb + ',.93)'
            ctx.beginPath()
            ctx.arc(px, py, 0.65 + 1.15 * a, 0, 7)
            ctx.fill()
          }
        }
      }
      for (let i = 0; i < 4; i++) {
        ctx.beginPath()
        ctx.ellipse(
          x0,
          y0,
          R * (0.063 + i * 0.034),
          R * (0.14 + i * 0.052),
          -0.12 + ax * 0.14 + Math.sin(phase * 0.7 + i) * 0.09,
          0,
          7,
        )
        ctx.strokeStyle = 'rgba(255,210,145,' + (0.7 - i * 0.14) + ')'
        ctx.stroke()
      }
      ctx.globalCompositeOperation = 'source-over'
    }
    function loop(now) {
      if (visible && !document.hidden && now - last >= (w < 550 ? 32 : 21)) {
        phase += Math.min(60, now - last) / 1000
        last = now
        ax += (mx - ax) * 0.068
        ay += (my - ay) * 0.068
        paint()
      }
      frame = requestAnimationFrame(loop)
    }
    function move(e) {
      const rect = el.getBoundingClientRect()
      mx = Math.max(-1, Math.min(1, ((e.clientX - rect.left) / w) * 2 - 1))
      my = ((e.clientY - rect.top) / h) * 2 - 1
    }
    const observer = new ResizeObserver(size),
      view = new IntersectionObserver(([v]) => {
        visible = v.isIntersecting
      })
    observer.observe(el)
    view.observe(el)
    size()
    if (!still) {
      window.addEventListener('pointermove', move)
      frame = requestAnimationFrame(loop)
    }
    return () => {
      observer.disconnect()
      view.disconnect()
      cancelAnimationFrame(frame)
      window.removeEventListener('pointermove', move)
    }
  }, [still])
  return (
    <canvas
      className="flux"
      ref={ref}
      role="img"
      aria-label="Teal request streams converge into a saturated payment pool and emerge as delayed red requests."
    />
  )
}
