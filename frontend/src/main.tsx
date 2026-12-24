import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { runEntrance } from './entrance'
import { holdListUntil } from './ranking'
import { installInteractions } from './ui'

// turns on the press pulse, magnetic buttons and the other kit bits once for the whole page
installInteractions()

// plays over the page on the first visit, the page renders underneath at the same time
holdListUntil(runEntrance())

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
