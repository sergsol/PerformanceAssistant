import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Home from './pages/Home'
import Assess from './pages/Assess'
import Privacy from './pages/Privacy'
import Feedback from './pages/Feedback'
import WakeBanner from './components/WakeBanner'
import { SelectionProvider } from './context/SelectionContext'

export default function App() {
  return (
    <SelectionProvider>
      <BrowserRouter>
        <WakeBanner />
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/assess" element={<Assess />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/feedback" element={<Feedback />} />
          {/* Accounts were removed: send old /login, /register, /profile, /history links to the start. */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </SelectionProvider>
  )
}
