import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import { LogOut, User, UtensilsCrossed } from 'lucide-react';
import { api } from './api';
import { auth, firebaseEnabled, onIdTokenChanged, signOut } from './firebase';
import HomePage from './components/HomePage';

const AuthPanel = lazy(() => import('./components/AuthPanel'));
const PredictionWorkspace = lazy(() => import('./components/PredictionWorkspace'));

function pageFromPathname(pathname) {
  if (pathname === '/predict') return 'predict';
  if (pathname === '/auth' || pathname === '/login') return 'auth';
  return 'home';
}

function pathForPage(nextPage) {
  if (nextPage === 'predict') return '/predict';
  if (nextPage === 'auth') return '/auth';
  return '/';
}

export default function App() {
  const [page, setPage] = useState(() => pageFromPathname(window.location.pathname));
  const [token, setToken] = useState(() => localStorage.getItem('sc_token') || '');
  const [user, setUser] = useState(null);
  const [isFirebaseUser, setIsFirebaseUser] = useState(false);
  const [authReady, setAuthReady] = useState(() => !firebaseEnabled || !auth);
  const [authNotice, setAuthNotice] = useState('');

  const navigateTo = useCallback((nextPage) => {
    setPage(nextPage);
    const targetPath = pathForPage(nextPage);
    if (window.location.pathname !== targetPath) {
      window.history.pushState({}, '', targetPath);
    }
  }, []);

  useEffect(() => {
    const onPopState = () => {
      setPage(pageFromPathname(window.location.pathname));
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  useEffect(() => {
    if (!firebaseEnabled || !auth) return undefined;
    const unsub = onIdTokenChanged(auth, async (fbUser) => {
      if (fbUser) {
        try {
          const idToken = await fbUser.getIdToken();
          localStorage.setItem('sc_token', idToken);
          setToken(idToken);
          setIsFirebaseUser(true);
          const res = await api.firebaseSession(idToken);
          setUser(res.user);
        } catch (err) {
          setAuthNotice(err.message || 'Could not verify session with backend.');
        }
      } else {
        localStorage.removeItem('sc_token');
        setToken('');
        setUser(null);
        setIsFirebaseUser(false);
      }
      setAuthReady(true);
    });
    return () => unsub();
  }, []);

  useEffect(() => {
    if (!authReady || firebaseEnabled) return;
    if (token && !user) {
      api
        .getMe(token)
        .then((res) => setUser(res.user))
        .catch(() => {
          localStorage.removeItem('sc_token');
          setToken('');
          setUser(null);
        });
    }
  }, [authReady, token, user]);

  const handleAuthSuccess = (u, tok, viaFirebase = false) => {
    localStorage.setItem('sc_token', tok);
    setToken(tok);
    setUser(u);
    setIsFirebaseUser(viaFirebase);
    setAuthNotice('');
    navigateTo('predict');
  };

  const handleLogout = async () => {
    if (isFirebaseUser && auth) {
      await signOut(auth).catch(() => {});
    }
    localStorage.removeItem('sc_token');
    setToken('');
    setUser(null);
    setIsFirebaseUser(false);
    navigateTo('home');
  };

  const handleLaunchPredictor = () => {
    if (!user) {
      setAuthNotice('Please sign in or create an account first to open the predictor and save your canteen data.');
      navigateTo('auth');
      return;
    }
    setAuthNotice('');
    navigateTo('predict');
  };

  const jumpToSection = (id) => {
    if (page !== 'home') {
      navigateTo('home');
      setTimeout(() => {
        document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
      }, 80);
    } else {
      document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
    }
  };

  return (
    <div>
      <div className="navbar-shell">
        <header className="navbar">
          <div className="navbar-inner">
            <button className="brand" onClick={() => navigateTo('home')}>
              <span className="brand-mark">
                <UtensilsCrossed size={17} />
              </span>
              <span>Smart Canteen Planner</span>
            </button>

            <div className="nav-links">
              <button className="nav-link" onClick={() => jumpToSection('overview')}>Overview</button>
              <button className="nav-link" onClick={() => jumpToSection('intelligence')}>How It Plans</button>
              <button className="nav-link" onClick={() => jumpToSection('analytics')}>Visual Reports</button>
              <button className="nav-link" onClick={() => jumpToSection('workflow')}>Workflow</button>
            </div>

            <nav className="nav-actions">
              <button
                className={`btn ${page === 'predict' && user ? 'btn-dark' : 'btn-primary'}`}
                onClick={handleLaunchPredictor}
              >
                Launch Predictor
              </button>
              {user ? (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <span className="pill pill-yellow">
                    <User size={13} /> {user.full_name}
                  </span>
                  <button className="btn btn-ghost" onClick={handleLogout} title="Sign Out">
                    <LogOut size={16} />
                  </button>
                </div>
              ) : (
                <button className="btn btn-secondary" onClick={() => { setAuthNotice(''); navigateTo('auth'); }}>
                  Sign In
                </button>
              )}
            </nav>
          </div>
        </header>
      </div>

      <main>
        {page === 'home' && (
          <HomePage
            user={user}
            onGoPredict={handleLaunchPredictor}
            onOpenAuth={() => { setAuthNotice(''); navigateTo('auth'); }}
          />
        )}
        <Suspense
          fallback={
            <div className="container" style={{ padding: '3rem 1.5rem' }}>
              <div className="card">Loading workspace...</div>
            </div>
          }
        >
          {(page === 'auth' || (page === 'predict' && authReady && !user)) && (
            <div className="container">
              <AuthPanel notice={authNotice} onSuccess={handleAuthSuccess} onCancel={() => navigateTo('home')} />
            </div>
          )}
          {page === 'predict' && !authReady && (
            <div className="container" style={{ padding: '3rem 1.5rem' }}>
              <div className="card">Checking your session...</div>
            </div>
          )}
          {page === 'predict' && user && (
            <PredictionWorkspace
              user={user}
              token={token}
              onRequestAuth={() => navigateTo('auth')}
            />
          )}
        </Suspense>
      </main>
    </div>
  );
}
