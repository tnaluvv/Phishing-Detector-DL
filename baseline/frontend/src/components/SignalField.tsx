import { useEffect, useRef } from 'react'

type Field = 'horizon' | 'mesh'
type Point = { x: number; y: number; z: number; ink: string; size: number }

// Fixed coordinates keep the same landscape when navigating back to the page.
function seedPoints(variant: Field) {
  let seed = 982451653
  const random = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
  const points: Point[] = []
  function add(x: number, y: number, z: number, brightness: number, size = 1, beacon = false) {
    const rgb = beacon ? '255,116,84' : random() < .24 ? '167,196,211' : '225,246,232'
    points.push({ x, y, z, size, ink: `rgba(${rgb},${brightness.toFixed(2)})` })
  }

  if (variant === 'horizon') {
    // Sample the roofs, corners and occasional floor plates of an abstract point-cloud city.
    for (let x = -4; x <= 4; x++) {
      for (let z = -2; z <= 2; z++) {
        if (random() < .23) continue
        const radius = .16 + random() * .23
        const height = .25 + random() * 1.45 + 2.1 * Math.exp(-((x - 1) ** 2 + z * z) / 3.5)
        const steps = Math.ceil(height * 13)
        for (let row = 0; row <= steps; row++) {
          const roof = row === steps
          for (let side = 0; side < 4; side++) {
            const direction = side % 2 ? -1 : 1
            for (let col = 0; col <= 7; col++) {
              const corner = col === 0
              if (random() > (roof ? .95 : corner ? .46 : row % 5 === 0 ? .44 : .075)) continue
              const along = (col / 7 * 2 - 1) * radius
              add(x + (side < 2 ? radius * direction : along), row / steps * height,
                z + (side < 2 ? along : radius * direction), (roof ? .54 : .14) + random() * .44,
                roof ? 1.32 : .94)
            }
          }
        }
        if (height > 2.1) add(x + radius, height + .05, z - radius, .94, 2, true)
      }
    }
  }

  // Fine parallel traces rise over the point cloud or fill the entire secondary landscape.
  const traces = variant === 'mesh' ? 52 : 16
  for (let j = 0; j < traces; j++) {
    const v = j / (traces - 1)
    for (let i = 0; i < 175; i++) {
      if (random() < (variant === 'mesh' ? .045 : .18)) continue
      const u = i / 174
      const x = (u - .5) * 15
      const wave = Math.sin(u * 9 + v * 2) + .45 * Math.sin(u * 17 - v)
      const y = variant === 'mesh' ? .5 + wave * (1.5 - .6 * v)
        : .8 + .7 * wave + 2.9 * Math.exp(-((u - .69) ** 2) / .035)
      const z = variant === 'mesh' ? (v - .5) * 6 : -1.9 + v * 1.45
      const fade = Math.min(1, u * 8, (1 - u) * 10)
      add(x, y, z, fade * (.13 + .5 * Math.abs(wave) / 1.45) * (.55 + random() * .45), .82)
    }
  }
  return points.sort((a, b) => a.z - b.z)
}

export function SignalField({ variant = 'horizon', className = '' }: { variant?: Field; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    const points = seedPoints(variant)
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
    let width = 0, height = 0, scroll = 0, visible = false, frame = 0, last = 0
    let elapsed = 0

    function paint() {
      if (!ctx || !width || !height) return
      ctx.clearRect(0, 0, width, height)
      const phase = motion.matches ? 0 : elapsed * .00014
      const turn = -.48 + .045 * Math.sin(phase) + .075 * scroll
      const cos = Math.cos(turn), sin = Math.sin(turn)
      const scale = Math.min(width * (width < 650 ? .155 : .087), height * .18)
      const originX = width * (variant === 'mesh' ? .55 : width < 650 ? .87 : .72)
      const originY = height * (variant === 'mesh' ? .63 : .67) - scroll * height * .045
      for (const point of points) {
        const depth = point.x * sin + point.z * cos
        const x = originX + (point.x * cos - point.z * sin) * scale
        const y = originY + (depth * .28 - point.y) * scale
        if (x < 0 || x > width || y < 0 || y > height) continue
        const radius = point.size * Math.max(.75, Math.min(1.5, width / 1100)) * (1 + depth * .035)
        ctx.fillStyle = point.ink
        ctx.fillRect(x, y, radius, radius)
        if (point.size === 2) {
          ctx.fillRect(x - radius, y + radius / 3, radius * 3, .65)
          ctx.fillRect(x + radius / 3, y - radius, .65, radius * 3)
        }
      }
    }
    function updateScroll() {
      if (motion.matches) { scroll = 0; return }
      const top = canvas!.getBoundingClientRect().top
      scroll = Math.max(-1, Math.min(1, -top / Math.max(height, 1)))
    }
    function animate(now: number) {
      if (now - last >= 42) {
        elapsed += Math.min(now - last, 65)
        last = now
        paint()
      }
      frame = requestAnimationFrame(animate)
    }
    function sync() {
      cancelAnimationFrame(frame)
      if (!visible || document.hidden) return
      updateScroll()
      paint()
      last = performance.now()
      if (!motion.matches) frame = requestAnimationFrame(animate)
    }
    const resize = new ResizeObserver(([entry]) => {
      width = entry.contentRect.width
      height = entry.contentRect.height
      const density = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.round(width * density)
      canvas.height = Math.round(height * density)
      ctx.setTransform(density, 0, 0, density, 0, 0)
      sync()
    })
    const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync() })
    resize.observe(canvas)
    observer.observe(canvas)
    const onScroll = () => { if (visible && !motion.matches) updateScroll() }
    window.addEventListener('scroll', onScroll, { passive: true })
    document.addEventListener('visibilitychange', sync)
    motion.addEventListener('change', sync)
    return () => {
      cancelAnimationFrame(frame)
      resize.disconnect()
      observer.disconnect()
      window.removeEventListener('scroll', onScroll)
      document.removeEventListener('visibilitychange', sync)
      motion.removeEventListener('change', sync)
    }
  }, [variant])
  return <canvas ref={ref} className={`signal-field ${className}`.trim()} aria-hidden="true"
    style={{ display: 'block', width: '100%', height: '100%', pointerEvents: 'none' }} />
}
