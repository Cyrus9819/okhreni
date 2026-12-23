import React from 'react'
import ReactDOM from 'react-dom/client'

async function mount() {
  const admin = /^\/admin\/?$/.test(location.pathname)
  const { default: Page } = admin ? await import('./admin/Admin')
    : /^\/account\/?$/.test(location.pathname) ? await import('./Account') : await import('./Storefront')
  ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><Page /></React.StrictMode>)
}

void mount()
