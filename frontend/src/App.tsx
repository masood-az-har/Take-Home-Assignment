import { Ticket } from 'lucide-react'
import { Link, NavLink, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { AuthPage } from './AuthPage'
import { AuthProvider, useAuth } from './auth'
import { Explore } from './Explore'
import { MyBookings } from './MyBookings'
import './styles.css'

function Shell() {
  const { session, setSession } = useAuth()

  return (
    <>
      <a className="skip-link" href="#content">Skip to content</a>
      <header className="site-header">
        <div className="frame header-content">
          <Link to="/" className="brand">
            <span className="brand-icon"><Ticket size={22} aria-hidden /></span> Doorlight
          </Link>
          {session && (
            <>
              <nav className="site-nav" aria-label="Main">
                <NavLink to="/" end>Explore</NavLink>
                <NavLink to="/bookings">My bookings</NavLink>
              </nav>
              <button className="text-button sign-out" onClick={() => setSession(null)}>Sign out</button>
            </>
          )}
        </div>
      </header>
      <main id="content" className="frame site-main"><Outlet /></main>
    </>
  )
}

function RequireSession() {
  const { session } = useAuth()
  const location = useLocation()
  if (session) return <Outlet />
  return <Navigate to="/sign-in" replace state={{ from: location.pathname + location.search }} />
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route element={<Shell />}>
          <Route path="/sign-in" element={<AuthPage key="sign-in" />} />
          <Route path="/register" element={<AuthPage key="register" register />} />
          <Route element={<RequireSession />}>
            <Route index element={<Explore />} />
            <Route path="/bookings" element={<MyBookings />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </AuthProvider>
  )
}
