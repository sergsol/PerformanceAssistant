import { Link } from 'react-router-dom'

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white" data-testid="footer">
      <div className="max-w-3xl mx-auto px-4 h-16 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-slate-500">
        <Link to="/feedback" data-testid="footer-feedback" className="hover:text-slate-900">Feedback</Link>
        <Link to="/pricing" data-testid="footer-pricing" className="hover:text-slate-900">Pricing</Link>
        <Link to="/terms" data-testid="footer-terms" className="hover:text-slate-900">Terms</Link>
        <Link to="/refund" data-testid="footer-refund" className="hover:text-slate-900">Refund policy</Link>
        <Link to="/privacy" data-testid="footer-privacy" className="hover:text-slate-900">Privacy</Link>
        <span className="ml-auto">Perform Compass</span>
      </div>
    </footer>
  )
}
