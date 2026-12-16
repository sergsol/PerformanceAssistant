import { Link, useLocation } from 'react-router-dom'
import { useSelection } from '../context/SelectionContext'
import { findRole } from '../data/roles'
import { ACCOUNTS_ENABLED } from '../api/auth'
import { useAuth } from '../context/AuthContext'

export default function Nav() {
  const { pathname } = useLocation()
  const { selection } = useSelection()
  const { user, loading, signOut } = useAuth()
  const role = selection ? findRole(selection.scorecardKey) : null

  return (
    <nav className="border-b border-slate-200 bg-white">
      <div className="max-w-3xl mx-auto px-4 py-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
        <Link to="/" className="font-medium">Performance Assistant</Link>
        {role && pathname !== '/' && (
          <>
            <span className="text-slate-500" data-testid="current-role">{role.level.title}</span>
            <Link to="/" className="ml-auto text-slate-500 hover:text-slate-900">Change role</Link>
          </>
        )}
        <Link to="/feedback" data-testid="nav-feedback"
          className={`${role && pathname !== '/' ? '' : 'ml-auto '}text-slate-500 hover:text-slate-900`}>Feedback</Link>
        {ACCOUNTS_ENABLED && user && (
          <>
            <Link to="/history" data-testid="nav-history" className="text-slate-500 hover:text-slate-900">History</Link>
            <Link to="/growth" data-testid="nav-growth" className="text-slate-500 hover:text-slate-900">Growth</Link>
            <Link to="/achievements" data-testid="nav-achievements" className="text-slate-500 hover:text-slate-900">Achievements</Link>
            <Link to="/company" data-testid="nav-company" className="text-slate-500 hover:text-slate-900">Company</Link>
          </>
        )}
        {ACCOUNTS_ENABLED && !loading && (user ? (
          <button onClick={() => void signOut()} data-testid="nav-signout"
            className="text-slate-500 hover:text-slate-900" title={user.email}>Sign out</button>
        ) : (
          <Link to="/signin" data-testid="nav-signin" className="text-slate-500 hover:text-slate-900">Sign in</Link>
        ))}
      </div>
    </nav>
  )
}
