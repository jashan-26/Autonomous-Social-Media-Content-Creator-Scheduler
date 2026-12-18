import React, { useEffect, useState } from 'react';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AppShell } from './components/AppShell';
import { CommandPalette } from './components/CommandPalette';
import { LandingPage } from './pages/LandingPage';
import { DashboardPage } from './pages/DashboardPage';
import { CreateStudioPage } from './pages/CreateStudioPage';
import { CalendarPage } from './pages/CalendarPage';
import { ContentLibraryPage } from './pages/ContentLibraryPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { SettingsPage } from './pages/SettingsPage';
import type { AppPage, Post } from './types';

const PAGE_TO_PATH: Record<AppPage, string> = {
  dashboard: '/dashboard',
  create: '/studio',
  calendar: '/calendar',
  library: '/library',
  analytics: '/analytics',
  settings: '/settings',
};

function pathToPage(pathname: string): AppPage | null {
  const clean = pathname.toLowerCase().replace(/\/+$/, '') || '/';
  if (clean === '/dashboard') return 'dashboard';
  if (clean === '/studio') return 'create';
  if (clean === '/calendar') return 'calendar';
  if (clean === '/library') return 'library';
  if (clean === '/analytics') return 'analytics';
  if (clean === '/settings') return 'settings';
  return null;
}

const RootApp: React.FC = () => {
  const [pathname, setPathname] = useState<string>(() => window.location.pathname || '/');
  const [paletteOpen, setPaletteOpen] = useState(false);

  const [studioTopic, setStudioTopic] = useState('');
  const [editingPost, setEditingPost] = useState<Post | null>(null);

  const navigatePath = (nextPath: string, replace = false) => {
    if (window.location.pathname !== nextPath) {
      if (replace) window.history.replaceState({}, '', nextPath);
      else window.history.pushState({}, '', nextPath);
    }
    setPathname(nextPath);
  };

  const navigatePage = (page: AppPage) => {
    navigatePath(PAGE_TO_PATH[page]);
  };

  // Sync browser back/forward
  useEffect(() => {
    const onPop = () => setPathname(window.location.pathname || '/');
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  // Global Ctrl+K / Cmd+K shortcut inside the workspace
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (pathname !== '/') setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [pathname]);

  const cleanPath = pathname.toLowerCase().replace(/\/+$/, '') || '/';
  if (cleanPath === '/') {
    return <LandingPage onGetStarted={() => navigatePath('/dashboard')} />;
  }

  const activePage: AppPage = pathToPage(cleanPath) || 'dashboard';

  return (
    <>
      <AppShell
        activePage={activePage}
        onNavigate={(p) => {
          navigatePage(p);
          if (p !== 'create') {
            setEditingPost(null);
            setStudioTopic('');
          }
        }}
        onGoHome={() => navigatePath('/')}
        onOpenPalette={() => setPaletteOpen(true)}
      >
        {activePage === 'dashboard' && (
          <DashboardPage
            onNavigate={navigatePage}
            onQuickCreate={(t) => {
              setEditingPost(null);
              setStudioTopic(t);
              navigatePage('create');
            }}
            onEditPost={(p) => {
              setEditingPost(p);
              navigatePage('create');
            }}
          />
        )}

        {activePage === 'create' && (
          <CreateStudioPage
            initialTopic={studioTopic}
            editingPost={editingPost}
            onClearEditing={() => {
              setEditingPost(null);
              setStudioTopic('');
            }}
            onSaved={() => navigatePage('library')}
          />
        )}

        {activePage === 'calendar' && (
          <CalendarPage
            onEditPost={(p) => {
              setEditingPost(p);
              navigatePage('create');
            }}
          />
        )}

        {activePage === 'library' && (
          <ContentLibraryPage
            onEditPost={(p) => {
              setEditingPost(p);
              navigatePage('create');
            }}
          />
        )}

        {activePage === 'analytics' && <AnalyticsPage />}

        {activePage === 'settings' && <SettingsPage />}
      </AppShell>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={navigatePage}
      />
    </>
  );
};

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <RootApp />
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;
