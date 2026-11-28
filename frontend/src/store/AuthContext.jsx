import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, authToken, setUnauthorizedHandler } from '../lib/api';

/**
 * AuthProvider owns the session: the token (persisted in localStorage), the
 * signed-in user, and that user's saved financial profile.
 * Everything else in the app reads from here, so a login/logout instantly
 * re-points the whole UI at the right account's data.
 */
const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => authToken.get());
  const [user, setUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [booting, setBooting] = useState(() => Boolean(authToken.get()));
  const [notice, setNotice] = useState('');

  const clearSession = useCallback((message = '') => {
    authToken.clear();
    setToken('');
    setUser(null);
    setProfile(null);
    if (message) setNotice(message);
  }, []);

  // Any 401 from any endpoint drops the local session immediately.
  useEffect(() => {
    setUnauthorizedHandler(() => clearSession('Your session ended. Please sign in again.'));
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  // Restore the session on first paint (refresh / reopened tab).
  useEffect(() => {
    let alive = true;
    if (!authToken.get()) {
      setBooting(false);
      return () => { alive = false; };
    }
    (async () => {
      try {
        const data = await api.session();
        if (!alive) return;
        setUser(data.user);
        setProfile(data.profile);
        setToken(authToken.get());
      } catch {
        if (alive) clearSession();
      } finally {
        if (alive) setBooting(false);
      }
    })();
    return () => { alive = false; };
  }, [clearSession]);

  const adopt = useCallback((data) => {
    authToken.set(data.token);
    setToken(data.token);
    setUser(data.user);
    setProfile(data.profile);
    setNotice('');
  }, []);

  const login = useCallback(
    async (email, password) => {
      const data = await api.login({ email, password });
      adopt(data);
      return data;
    },
    [adopt]
  );

  const register = useCallback(
    async ({ name, email, password, currency = 'INR' }) => {
      const data = await api.register({ name, email, password, currency });
      adopt(data);
      return data;
    },
    [adopt]
  );

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      /* even if the call fails, drop the local session */
    }
    clearSession('You have been signed out.');
  }, [clearSession]);

  const refreshProfile = useCallback(async () => {
    const fresh = await api.profile();
    setProfile(fresh);
    return fresh;
  }, []);

  const value = useMemo(
    () => ({
      token,
      user,
      profile,
      booting,
      notice,
      setNotice,
      setProfile,
      login,
      register,
      logout,
      refreshProfile,
      isAuthed: Boolean(token && user),
    }),
    [token, user, profile, booting, notice, login, register, logout, refreshProfile]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}
