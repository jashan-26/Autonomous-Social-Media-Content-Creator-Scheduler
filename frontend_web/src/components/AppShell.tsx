import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  Bell,
  Calendar,
  Command,
  FolderKanban,
  Home,
  LayoutDashboard,
  Menu,
  Moon,
  PenSquare,
  Settings,
  Sun,
  X,
} from 'lucide-react';
import type { AppPage, NotificationItem } from '../types';
import { useTheme } from '../context/ThemeContext';
import { apiRequest } from '../lib/api';

interface AppShellProps {
  activePage: AppPage;
  onNavigate: (page: AppPage) => void;
  onGoHome: () => void;
  onOpenPalette: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: { id: AppPage; label: string; icon: React.ReactNode }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
  { id: 'create', label: 'Studio', icon: <PenSquare className="w-4 h-4" /> },
  { id: 'calendar', label: 'Calendar', icon: <Calendar className="w-4 h-4" /> },
  { id: 'library', label: 'Content Library', icon: <FolderKanban className="w-4 h-4" /> },
  { id: 'analytics', label: 'Analytics', icon: <BarChart3 className="w-4 h-4" /> },
  { id: 'settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
];

export const AppShell: React.FC<AppShellProps> = ({
  activePage,
  onNavigate,
  onGoHome,
  onOpenPalette,
  children,
}) => {
  const { theme, accent, toggleTheme, setAccent } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unread, setUnread] = useState(0);

  const loadNotifications = () => {
    apiRequest<{ notifications: NotificationItem[]; unread_count: number }>('/api/notifications')
      .then((res) => {
        setNotifications(res.notifications || []);
        setUnread(res.unread_count || 0);
      })
      .catch(() => {});
  };

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(loadNotifications, 30000);
    return () => clearInterval(timer);
  }, []);

  const markAllRead = async () => {
    await apiRequest('/api/notifications/read', { method: 'POST' }).catch(() => {});
    setUnread(0);
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: 1 })));
  };

  const sidebarContent = (
    <div className="flex flex-col h-full">
      <div className="px-5 py-5 border-b flex items-center justify-between" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-2.5">
          <div
            className="w-7 h-7 rounded-md flex items-center justify-center font-bold text-xs"
            style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}
          >
            A
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight">ASMCC</div>
            <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Content Creator</div>
          </div>
        </div>
        <button
          className="lg:hidden p-1"
          onClick={() => setMobileOpen(false)}
          aria-label="Close sidebar"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 p-3 space-y-1" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => {
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                onNavigate(item.id);
                setMobileOpen(false);
              }}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-sm transition-colors text-left"
              style={{
                background: active ? 'var(--surface-subtle)' : 'transparent',
                fontWeight: active ? 600 : 500,
                color: active ? 'var(--text)' : 'var(--text-secondary)',
                borderLeft: active ? '3px solid var(--accent)' : '3px solid transparent',
              }}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-3 border-t space-y-2.5" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center justify-between px-2 py-1 text-xs" style={{ color: 'var(--text-muted)' }}>
          <span>Accent</span>
          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setAccent('yellow')}
              title="Mono + Yellow"
              aria-label="Mono + Yellow theme"
              className="w-4 h-4 rounded-full border"
              style={{
                background: '#FACC15',
                borderColor: accent === 'yellow' ? 'var(--text)' : 'transparent',
                transform: accent === 'yellow' ? 'scale(1.15)' : 'scale(1)',
              }}
            />
            <button
              onClick={() => setAccent('green')}
              title="Mono + Green"
              aria-label="Mono + Green theme"
              className="w-4 h-4 rounded-full border"
              style={{
                background: '#16A34A',
                borderColor: accent === 'green' ? 'var(--text)' : 'transparent',
                transform: accent === 'green' ? 'scale(1.15)' : 'scale(1)',
              }}
            />
          </div>
        </div>

        <div className="flex items-center justify-between px-2 pt-1">
          <div className="min-w-0">
            <div className="text-xs font-semibold truncate">ASMCC Workspace</div>
            <div className="text-[11px] font-mono-meta truncate" style={{ color: 'var(--text-muted)' }}>
              Free · Open Access
            </div>
          </div>
          <button
            onClick={onGoHome}
            title="Back to Landing"
            aria-label="Back to Landing"
            className="p-1.5 rounded hover:opacity-75"
            style={{ color: 'var(--text-muted)' }}
          >
            <Home className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex">
      {/* Desktop Sidebar */}
      <aside
        className="hidden lg:block w-60 shrink-0 border-r sticky top-0 h-screen"
        style={{ background: 'var(--surface)', borderColor: 'var(--border)' }}
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0"
            style={{ background: 'rgba(14,14,14,0.45)' }}
            onClick={() => setMobileOpen(false)}
          />
          <aside
            className="relative w-64 h-full border-r z-10"
            style={{ background: 'var(--surface)', borderColor: 'var(--border)' }}
          >
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header
          className="h-14 border-b px-4 sm:px-6 flex items-center justify-between sticky top-0 z-20"
          style={{ background: 'var(--bg)', borderColor: 'var(--border)' }}
        >
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-1.5 rounded border"
              style={{ borderColor: 'var(--border)' }}
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <button
              onClick={onOpenPalette}
              className="btn-ghost px-3 py-1.5 text-xs flex items-center gap-2"
              style={{ color: 'var(--text-muted)' }}
            >
              <Command className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Search or jump to...</span>
              <kbd className="font-mono-meta text-[10px] px-1.5 py-0.5 rounded border" style={{ borderColor: 'var(--border)' }}>
                Ctrl+K
              </kbd>
            </button>
          </div>

          <div className="flex items-center gap-2 relative">
            <button
              onClick={toggleTheme}
              className="btn-ghost p-2"
              aria-label="Toggle light/dark mode"
              title="Toggle light/dark mode"
            >
              {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            </button>

            <button
              onClick={() => setNotifOpen((v) => !v)}
              className="btn-ghost p-2 relative"
              aria-label="Notifications"
              title="Notifications"
            >
              <Bell className="w-4 h-4" />
              {unread > 0 && (
                <span
                  className="absolute -top-1 -right-1 w-4 h-4 rounded-full text-[10px] font-bold flex items-center justify-center"
                  style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}
                >
                  {unread > 9 ? '9+' : unread}
                </span>
              )}
            </button>

            {notifOpen && (
              <div
                className="ed-card absolute right-0 top-12 w-80 max-h-96 overflow-y-auto p-3 shadow-md z-30"
              >
                <div className="flex items-center justify-between pb-2 mb-2 border-b" style={{ borderColor: 'var(--border)' }}>
                  <span className="text-xs font-semibold uppercase tracking-wider">Notifications</span>
                  <button onClick={markAllRead} className="text-xs underline" style={{ color: 'var(--text-muted)' }}>
                    Mark read
                  </button>
                </div>
                {notifications.length === 0 ? (
                  <p className="text-xs py-6 text-center" style={{ color: 'var(--text-muted)' }}>
                    You're all caught up.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {notifications.slice(0, 12).map((n) => (
                      <div
                        key={n.id}
                        className="p-2 rounded border text-xs"
                        style={{
                          borderColor: 'var(--border)',
                          background: n.is_read ? 'transparent' : 'var(--surface-subtle)',
                        }}
                      >
                        <div className="font-semibold">{n.title}</div>
                        <div className="mt-0.5" style={{ color: 'var(--text-muted)' }}>{n.message}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-8 py-6 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
};
