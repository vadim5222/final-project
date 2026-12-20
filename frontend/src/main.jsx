import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './styles.css'
import './features.css'

const root = createRoot(document.getElementById('root'))
root.render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
)

// При возврате из кеша браузера страница продолжает использовать прежнее дерево.
window.addEventListener('pagehide', event => {
  if (!event.persisted) root.unmount()
})
