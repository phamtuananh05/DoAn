import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Phông Be Vietnam Pro tự host; mỗi file gồm cả subset vietnamese, latin-ext, latin
import '@fontsource/be-vietnam-pro/400.css'
import '@fontsource/be-vietnam-pro/500.css'
import '@fontsource/be-vietnam-pro/600.css'
import '@fontsource/be-vietnam-pro/700.css'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
