import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Home from './pages/Home'
import Assess from './pages/Assess'
import WakeBanner from './components/WakeBanner'
import { SelectionProvider } from './context/SelectionContext'
import { I18nProvider } from './i18n'

export default function App() {
  return (
    <I18nProvider>
    <SelectionProvider>
      <BrowserRouter>
        <WakeBanner />
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/assess" element={<Assess />} />
          {/* Accounts were removed: send old /login, /register, /profile, /history links to the start. */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </SelectionProvider>
    </I18nProvider>
  )
}
