import React, { useEffect, useState } from 'react';
import { LogOut, User, UtensilsCrossed } from 'lucide-react';
import { api } from './api';
import { auth, firebaseEnabled, onIdTokenChanged, signOut } from './firebase';
import HomePage from './components/HomePage';
import AuthPanel from './components/AuthPanel';
import PredictionWorkspace from './components/PredictionWorkspace';

export default function App() {
  const [page, setPage] = useState('home'); // 'home' | 'predict' | 'auth'
  const [token, setToken] = useState(() => localStorage.getItem('sc_token') || '');
  const [user, setUser] = useState(null);
  const [isFirebaseUser, setIsFirebaseUser] = useState(false);
  const [authNotice, setAuthNotice] = useState('');

  useEffect(() => {
    if (!firebaseEnabled || !auth) return undefined;
    const unsub = onIdTokenChanged(auth, async (fbUser) => {
      if (fbUser) {
        const idToken = await fbUser.getIdToken();
        localStorage.setItem('sc_token', idToken);
        setToken(idToken);
        setIsFirebaseUser(true);
        try {
          const res = await api.firebaseSession(idToken);
          setUser(res.user);
        } catch {
          // silent token refresh
        }
      }
    });
    return () => unsub();
  }, []);

  useEffect(() => {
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
  }, [token, user]);

  const handleAuthSuccess = (u, tok, viaFirebase = false) => {
    localStorage.setItem('sc_token', tok);
    setToken(tok);
    setUser(u);
    setIsFirebaseUser(viaFirebase);
    setAuthNotice('');
    setPage('predict');
  };

  const handleLogout = async () => {
    if (isFirebaseUser && auth) {
      await signOut(auth).catch(() => {});
    }
    localStorage.removeItem('sc_token');
    setToken('');
    setUser(null);
    setIsFirebaseUser(false);
    setPage('home');
  };

  const handleLaunchPredictor = () => {
    if (!user) {
      setAuthNotice('Please sign in or create an account first to open the predictor and save your canteen data.');
      setPage('auth');
      return;
    }
    setAuthNotice('');
    setPage('predict');
  };

  const jumpToSection = (id) => {
    if (page !== 'home') {
      setPage('home');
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
            <button className="brand" onClick={() => setPage('home')}>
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
                <button className="btn btn-secondary" onClick={() => { setAuthNotice(''); setPage('auth'); }}>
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
            onOpenAuth={() => { setAuthNotice(''); setPage('auth'); }}
          />
        )}
        {(page === 'auth' || (page === 'predict' && !user)) && (
          <div className="container">
            <AuthPanel notice={authNotice} onSuccess={handleAuthSuccess} onCancel={() => setPage('home')} />
          </div>
        )}
        {page === 'predict' && user && (
          <PredictionWorkspace
            user={user}
            token={token}
            onRequestAuth={() => setPage('auth')}
          />
        )}
      </main>
    </div>
  );
}
