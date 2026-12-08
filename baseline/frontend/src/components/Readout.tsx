export const count = (value: number) => value.toLocaleString('en-US')

export function Readout({ value, total, label }: { value: number; total: number; label: string }) {
  return <dl className="readout">
    <dt>{label}</dt>
    <dd>{count(value)} <span>/ {count(total)}</span></dd>
  </dl>
}
