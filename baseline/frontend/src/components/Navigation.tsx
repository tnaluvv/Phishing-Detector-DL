import { createContext, useContext } from 'react'
import type { ComponentProps } from 'react'

export const Navigate = createContext<(path: string) => void>(() => {})
type LinkProps = Omit<ComponentProps<'a'>, 'href' | 'onClick'> & { href: string }

export function Link({ href, children, ...props }: LinkProps) {
  const navigate = useContext(Navigate)
  return <a {...props} href={href} onClick={event => {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    navigate(href)
  }}>{children}</a>
}

export function Brand() {
  return <Link href="/" className="brand" aria-label="Phishing Detector home">
    <span className="brand-mark" aria-hidden="true" />
    <span className="brand-name">Phishing Detector</span>
  </Link>
}

export function Header({ path }: { path: string }) {
  return <header className="masthead"><div className="container masthead-inner">
    <Brand />
    <nav aria-label="Main navigation">
      {([['/', 'Home'], ['/research', 'Research'], ['/checker', 'URL Checker']] as const).map(([url, label]) =>
        <Link key={url} href={url} aria-current={path === url ? 'page' : undefined}>{label}</Link>)}
    </nav>
  </div></header>
}
