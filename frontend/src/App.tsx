import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Home from './pages/Home'
import Assess from './pages/Assess'
import Privacy from './pages/Privacy'
import Pricing from './pages/Pricing'
import Terms from './pages/Terms'
import Refund from './pages/Refund'
import Feedback from './pages/Feedback'
import SignIn from './pages/SignIn'
import AuthConfirm from './pages/AuthConfirm'
import History from './pages/History'
import Company from './pages/Company'
import Achievements from './pages/Achievements'
import Growth from './pages/Growth'
import ReminderUnsubscribe from './pages/ReminderUnsubscribe'
import AchievementsPrompt from './components/AchievementsPrompt'
import BillingReturn from './pages/BillingReturn'
import Footer from './components/Footer'
import WakeBanner from './components/WakeBanner'
import { SelectionProvider } from './context/SelectionContext'
import { AuthProvider } from './context/AuthContext'

export default function App() {
  return (
    <AuthProvider>
    <SelectionProvider>
      <BrowserRouter>
        <WakeBanner />
        <AchievementsPrompt />
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/assess" element={<Assess />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/pricing" element={<Pricing />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/refund" element={<Refund />} />
          <Route path="/billing/return" element={<BillingReturn />} />
          <Route path="/feedback" element={<Feedback />} />
          <Route path="/history" element={<History />} />
          <Route path="/growth" element={<Growth />} />
          <Route path="/achievements" element={<Achievements />} />
          <Route path="/company" element={<Company />} />
          <Route path="/reminders/unsubscribe" element={<ReminderUnsubscribe />} />
          <Route path="/signin" element={<SignIn />} />
          <Route path="/auth/confirm" element={<AuthConfirm />} />
          {/* Unknown paths (including old /login, /register, /profile, /history) go to the start. */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <Footer />
      </BrowserRouter>
    </SelectionProvider>
    </AuthProvider>
  )
}
