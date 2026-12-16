import React, { useState } from 'react';
import { LogIn, UserPlus } from 'lucide-react';
import { api } from '../api';
import {
  auth,
  firebaseEnabled,
  googleProvider,
  signInWithPopup,
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
} from '../firebase';

export default function AuthPanel({ notice, onSuccess, onCancel }) {
  const [tab, setTab] = useState('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [canteenName, setCanteenName] = useState('');
  const [canteenType, setCanteenType] = useState('College / University Campus Canteen');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleGoogleSignIn = async () => {
    if (!firebaseEnabled || !auth) {
      setError('Google Sign-In is unavailable right now.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const cred = await signInWithPopup(auth, googleProvider);
      const idToken = await cred.user.getIdToken();
      const res = await api.firebaseSession(idToken, {
        canteen_name: canteenName || undefined,
        canteen_type: canteenType || undefined,
      });
      onSuccess(res.user, idToken, true);
    } catch (err) {
      if (err.code === 'auth/unauthorized-domain') {
        const host = window.location.hostname;
        setError(
          `Google Sign-In is not authorized for "${host}" yet. Add "${host}" under Firebase Console → Authentication → Settings → Authorized domains.`
        );
      } else {
        setError(err.message || 'Google Sign-In failed');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      if (firebaseEnabled && auth) {
        let cred;
        if (tab === 'login') {
          cred = await signInWithEmailAndPassword(auth, email, password);
        } else {
          cred = await createUserWithEmailAndPassword(auth, email, password);
        }
        const idToken = await cred.user.getIdToken();
        const res = await api.firebaseSession(idToken, {
          canteen_name: canteenName || 'My Canteen',
          canteen_type: canteenType,
        });
        onSuccess(res.user, idToken, true);
      } else if (import.meta.env.DEV) {
        if (tab === 'login') {
          const res = await api.login(email, password);
          onSuccess(res.user, res.token, false);
        } else {
          const res = await api.register({
            email,
            password,
            full_name: fullName || 'Canteen Manager',
            canteen_name: canteenName || 'Campus Canteen',
            canteen_type: canteenType,
          });
          onSuccess(res.user, res.token, false);
        }
      } else {
        throw new Error(
          'Firebase client authentication is not configured. Set VITE_FIREBASE_* environment variables in Vercel Project Settings and redeploy.'
        );
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card" style={{ maxWidth: 460, margin: '3rem auto', border: '1.5px solid var(--ink-primary)', boxShadow: '8px 8px 0 var(--yellow)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
        <h2 style={{ margin: 0, fontSize: '1.3rem', fontWeight: 800 }}>Sign In to Your Canteen</h2>
        {onCancel && (
          <button className="btn btn-ghost" onClick={onCancel}>
            Back
          </button>
        )}
      </div>

      {notice && <div className="alert alert-info">{notice}</div>}

      <p style={{ margin: '0 0 1.15rem', fontSize: '0.88rem', color: 'var(--ink-secondary)' }}>
        Sign in or create an account to unlock the predictor, save your canteen records, and view past plans.
      </p>

      {firebaseEnabled && (
        <button
          type="button"
          className="btn btn-primary"
          style={{ width: '100%', marginBottom: '1.15rem' }}
          onClick={handleGoogleSignIn}
          disabled={loading}
        >
          <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
            <path fill="#FFC107" d="M43.6 20.1H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 8 3l5.7-5.7C34 6.1 29.3 4 24 4 13 4 4 13 4 24s9 20 20 20 20-9 20-20c0-1.3-.1-2.6-.4-3.9z"/>
            <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 8 3l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>
            <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.3 0-9.7-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z"/>
            <path fill="#1976D2" d="M43.6 20.1H42V20H24v8h11.3c-.8 2.3-2.3 4.3-4.2 5.6l6.2 5.2C40.9 35.5 44 30.2 44 24c0-1.3-.1-2.6-.4-3.9z"/>
          </svg>
          Continue with Google
        </button>
      )}

      <div className="tab-bar" style={{ width: '100%', justifyContent: 'center' }}>
        <button type="button" className={`tab-btn ${tab === 'login' ? 'active' : ''}`} onClick={() => setTab('login')}>
          Email Sign In
        </button>
        <button type="button" className={`tab-btn ${tab === 'register' ? 'active' : ''}`} onClick={() => setTab('register')}>
          Create Account
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <form onSubmit={handleSubmit}>
        {tab === 'register' && (
          <>
            <div className="field">
              <label>Full Name</label>
              <input className="input" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Kishor Bala G" required />
            </div>
            <div className="field">
              <label>Canteen Name</label>
              <input className="input" value={canteenName} onChange={(e) => setCanteenName(e.target.value)} placeholder="Campus Main Canteen" required />
            </div>
            <div className="field">
              <label>Canteen Type</label>
              <select className="select" value={canteenType} onChange={(e) => setCanteenType(e.target.value)}>
                <option>College / University Campus Canteen</option>
                <option>Hostel Mess / Residential Dining</option>
                <option>Corporate / IT Park Cafeteria</option>
                <option>Hospital / School Canteen</option>
              </select>
            </div>
          </>
        )}

        <div className="field">
          <label>Email</label>
          <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="manager@institution.edu" required />
        </div>
        <div className="field">
          <label>Password</label>
          <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Minimum 6 characters" required />
        </div>

        <button className="btn btn-dark" type="submit" style={{ width: '100%' }} disabled={loading}>
          {tab === 'login' ? <><LogIn size={16} /> Sign In with Email</> : <><UserPlus size={16} /> Create Account</>}
        </button>
      </form>
    </div>
  );
}
