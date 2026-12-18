import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  Calendar,
  FolderKanban,
  LayoutDashboard,
  Moon,
  Palette,
  PenSquare,
  Search,
  Settings,
  Sun,
} from 'lucide-react';
import type { AppPage } from '../types';
import { useTheme } from '../context/ThemeContext';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (page: AppPage) => void;
}

interface CommandItem {
  id: string;
  label: string;
  hint: string;
  icon: React.ReactNode;
  action: () => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({ open, onClose, onNavigate }) => {
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState(0);
  const { theme, accent, toggleTheme, setAccent } = useTheme();

  const items: CommandItem[] = [
    { id: 'dash', label: 'Go to Dashboard', hint: 'G then D', icon: <LayoutDashboard className="w-4 h-4" />, action: () => onNavigate('dashboard') },
    { id: 'create', label: 'Open Studio', hint: 'G then C', icon: <PenSquare className="w-4 h-4" />, action: () => onNavigate('create') },
    { id: 'cal', label: 'Open Content Calendar', hint: 'G then K', icon: <Calendar className="w-4 h-4" />, action: () => onNavigate('calendar') },
    { id: 'lib', label: 'Open Content Library', hint: 'G then L', icon: <FolderKanban className="w-4 h-4" />, action: () => onNavigate('library') },
    { id: 'ana', label: 'Open Analytics', hint: 'G then A', icon: <BarChart3 className="w-4 h-4" />, action: () => onNavigate('analytics') },
    { id: 'set', label: 'Open Settings & Brand Voice', hint: 'G then S', icon: <Settings className="w-4 h-4" />, action: () => onNavigate('settings') },
    {
      id: 'theme',
      label: `Switch to ${theme === 'light' ? 'Dark' : 'Light'} Mode`,
      hint: 'Theme',
      icon: theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />,
      action: toggleTheme,
    },
    {
      id: 'accent',
      label: `Switch Accent to ${accent === 'yellow' ? 'Mono + Green' : 'Mono + Yellow'}`,
      hint: 'Accent',
      icon: <Palette className="w-4 h-4" />,
      action: () => setAccent(accent === 'yellow' ? 'green' : 'yellow'),
    },
  ];

  const filtered = items.filter((it) => it.label.toLowerCase().includes(query.toLowerCase()));

  useEffect(() => {
    setSelected(0);
  }, [query, open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setSelected((s) => (filtered.length ? (s + 1) % filtered.length : 0));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setSelected((s) => (filtered.length ? (s - 1 + filtered.length) % filtered.length : 0));
      } else if (e.key === 'Enter' && filtered[selected]) {
        e.preventDefault();
        filtered[selected].action();
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, filtered, selected, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-24 px-4"
      style={{ background: 'rgba(14, 14, 14, 0.5)' }}
      onClick={onClose}
    >
      <div
        className="ed-card w-full max-w-lg overflow-hidden shadow-md"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Command Palette"
      >
        <div className="flex items-center gap-2.5 px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
          <Search className="w-4 h-4 shrink-0" style={{ color: 'var(--text-muted)' }} />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to page, switch theme, or run command..."
            className="w-full bg-transparent text-sm focus:outline-none"
          />
          <span className="font-mono-meta text-[11px] px-1.5 py-0.5 border rounded" style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
            ESC
          </span>
        </div>
        <div className="max-h-72 overflow-y-auto p-1.5">
          {filtered.length === 0 ? (
            <div className="py-8 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
              No matching commands
            </div>
          ) : (
            filtered.map((item, idx) => (
              <button
                key={item.id}
                onClick={() => {
                  item.action();
                  onClose();
                }}
                className="w-full flex items-center justify-between px-3 py-2.5 rounded-md text-sm text-left transition-colors"
                style={{
                  background: idx === selected ? 'var(--surface-subtle)' : 'transparent',
                }}
              >
                <span className="flex items-center gap-2.5 font-medium">
                  {item.icon}
                  {item.label}
                </span>
                <span className="font-mono-meta text-[11px]" style={{ color: 'var(--text-muted)' }}>
                  {item.hint}
                </span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
