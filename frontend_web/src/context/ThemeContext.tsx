import React, { createContext, useContext, useEffect, useState } from 'react';
import type { AccentTheme, ThemeMode } from '../types';
import { apiRequest, getStoredToken } from '../lib/api';

interface ThemeContextValue {
  theme: ThemeMode;
  accent: AccentTheme;
  setTheme: (mode: ThemeMode) => void;
  setAccent: (accent: AccentTheme) => void;
  toggleTheme: () => void;
  syncFromUser: (mode?: ThemeMode, accent?: AccentTheme) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setThemeState] = useState<ThemeMode>(
    () => (localStorage.getItem('cadence_theme') as ThemeMode) || 'light'
  );
  const [accent, setAccentState] = useState<AccentTheme>(
    () => (localStorage.getItem('cadence_accent') as AccentTheme) || 'yellow'
  );

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('cadence_theme', theme);
  }, [theme]);

  useEffect(() => {
    document.documentElement.setAttribute('data-accent', accent);
    localStorage.setItem('cadence_accent', accent);
  }, [accent]);

  const persist = (nextTheme: ThemeMode, nextAccent: AccentTheme) => {
    if (getStoredToken()) {
      apiRequest('/api/auth/preferences', {
        method: 'PUT',
        body: JSON.stringify({ theme_mode: nextTheme, accent_theme: nextAccent }),
      }).catch(() => {});
    }
  };

  const setTheme = (mode: ThemeMode) => {
    setThemeState(mode);
    persist(mode, accent);
  };

  const setAccent = (nextAccent: AccentTheme) => {
    setAccentState(nextAccent);
    persist(theme, nextAccent);
  };

  const toggleTheme = () => {
    const next = theme === 'light' ? 'dark' : 'light';
    setTheme(next);
  };

  const syncFromUser = (mode?: ThemeMode, userAccent?: AccentTheme) => {
    if (mode === 'light' || mode === 'dark') setThemeState(mode);
    if (userAccent === 'yellow' || userAccent === 'green') setAccentState(userAccent);
  };

  return (
    <ThemeContext.Provider value={{ theme, accent, setTheme, setAccent, toggleTheme, syncFromUser }}>
      {children}
    </ThemeContext.Provider>
  );
};

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider');
  return ctx;
}
