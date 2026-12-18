import React, { createContext, useCallback, useContext, useState } from 'react';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';

export interface ToastItem {
  id: number;
  title: string;
  kind: 'success' | 'error' | 'info';
}

interface ToastContextValue {
  pushToast: (title: string, kind?: 'success' | 'error' | 'info') => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((title: string, kind: 'success' | 'error' | 'info' = 'info') => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-3), { id, title, kind }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  const dismiss = (id: number) => setToasts((prev) => prev.filter((t) => t.id !== id));

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            className="pointer-events-auto ed-card px-3.5 py-2.5 flex items-center justify-between gap-3 text-sm shadow-md"
            style={{
              borderColor:
                t.kind === 'error'
                  ? 'var(--danger)'
                  : t.kind === 'success'
                  ? 'var(--success)'
                  : 'var(--border-strong)',
            }}
          >
            <div className="flex items-center gap-2.5 min-w-0">
              {t.kind === 'success' && <CheckCircle2 className="w-4 h-4 shrink-0" style={{ color: 'var(--success)' }} />}
              {t.kind === 'error' && <AlertCircle className="w-4 h-4 shrink-0" style={{ color: 'var(--danger)' }} />}
              {t.kind === 'info' && <Info className="w-4 h-4 shrink-0" style={{ color: 'var(--text)' }} />}
              <span className="truncate font-medium">{t.title}</span>
            </div>
            <button
              onClick={() => dismiss(t.id)}
              aria-label="Dismiss notification"
              className="p-1 rounded hover:opacity-70"
              style={{ color: 'var(--text-muted)' }}
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside ToastProvider');
  return ctx;
}
