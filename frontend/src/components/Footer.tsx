import { Link } from 'react-router-dom'

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white" data-testid="footer">
      <div className="max-w-3xl mx-auto px-4 py-4 min-h-16 flex flex-col justify-center gap-2 sm:flex-row sm:items-center sm:justify-between text-sm text-slate-500">
        <nav className="flex flex-wrap gap-x-5 gap-y-1" aria-label="Footer">
          <Link to="/pricing" data-testid="footer-pricing" className="hover:text-slate-900">Pricing</Link>
          <Link to="/terms" data-testid="footer-terms" className="hover:text-slate-900">Terms</Link>
          <Link to="/refund" data-testid="footer-refund" className="hover:text-slate-900">Refund policy</Link>
          <Link to="/privacy" data-testid="footer-privacy" className="hover:text-slate-900">Privacy</Link>
          <Link to="/feedback" data-testid="footer-feedback" className="hover:text-slate-900">Feedback</Link>
        </nav>
        <span>Perform Compass</span>
      </div>
    </footer>
  )
}
