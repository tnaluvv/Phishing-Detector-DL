import { useState } from 'react'

const parts = [
  { name: 'Scheme', text: 'https://', detail: 'The protocol used to request the page.' },
  { name: 'Hostname', text: 'example.test', detail: 'The server named in the address.' },
  { name: 'Path', text: '/learn', detail: 'The location of a resource on that server.' },
]

export function Anatomy() {
  const [active, setActive] = useState(parts[1])
  return <section className="plate" aria-label="Interactive URL anatomy">
    <div className="plate-top"><h2>URL anatomy</h2><span aria-hidden="true" className="scan-mark" /></div>
    <div className="specimen">
      <div className="lens">{active.text}</div>
      <code className="specimen-url">{parts.map(part =>
        <span key={part.name} className={part === active ? 'highlight' : undefined}>{part.text}</span>)}</code>
    </div>
    <div className="parts" role="group" aria-label="Inspect part of the example URL">
      {parts.map(part => <button type="button" key={part.name} onClick={() => setActive(part)}
        aria-pressed={part === active}>{part.name}</button>)}
    </div>
    <p aria-live="polite">{active.detail}</p>
  </section>
}
