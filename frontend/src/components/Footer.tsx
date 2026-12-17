import { Link } from 'react-router-dom'

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white mt-8" data-testid="footer">
      <div className="max-w-3xl mx-auto px-4 py-4 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
        <Link to="/pricing" data-testid="footer-pricing" className="hover:text-slate-900">Pricing</Link>
        <Link to="/terms" data-testid="footer-terms" className="hover:text-slate-900">Terms</Link>
        <Link to="/refund" data-testid="footer-refund" className="hover:text-slate-900">Refund policy</Link>
        <Link to="/privacy" data-testid="footer-privacy" className="hover:text-slate-900">Privacy</Link>
        <a href="mailto:hello@performcompass.com" className="hover:text-slate-900">hello@performcompass.com</a>
      </div>
    </footer>
  )
}
