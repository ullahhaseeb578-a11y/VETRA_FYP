import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';

const VARIANT_CONFIG = {
  success: {
    container: 'border-neutral-900 bg-white text-neutral-950 border-l-4 border-l-neutral-950',
    icon: CheckCircle2,
    tagClass: 'bg-neutral-950 text-white',
    defaultTag: 'Accepted',
  },
  warning: {
    container: 'border-dashed border-neutral-500 bg-neutral-50 text-neutral-950 border-l-4 border-l-neutral-600',
    icon: AlertTriangle,
    tagClass: 'border border-neutral-600 bg-white text-neutral-900',
    defaultTag: 'Incomplete',
  },
  error: {
    container: 'border-neutral-400 bg-neutral-100 text-neutral-950 border-l-4 border-l-neutral-950',
    icon: XCircle,
    tagClass: 'border border-neutral-950 bg-neutral-950 text-white',
    defaultTag: 'Rejected',
  },
  info: {
    container: 'border-neutral-200 bg-white text-neutral-800 border-l-4 border-l-neutral-400',
    icon: Info,
    tagClass: 'border border-neutral-300 bg-neutral-100 text-neutral-700',
    defaultTag: 'Info',
  },
};

function StatusAlert({ variant = 'info', tag, title, message, onDismiss, action }) {
  const config = VARIANT_CONFIG[variant] || VARIANT_CONFIG.info;
  const Icon = config.icon;
  const label = tag || config.defaultTag;

  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={`flex items-start gap-3.5 rounded-md border p-4 text-sm ${config.container}`}
    >
      <Icon className="mt-0.5 h-4.5 w-4.5 shrink-0 text-neutral-950" aria-hidden="true" strokeWidth={1.85} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          {label && (
            <span
              className={`inline-flex items-center rounded px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-wider ${config.tagClass}`}
            >
              {label}
            </span>
          )}
          {title && <p className="font-semibold text-neutral-950">{title}</p>}
        </div>
        {message && (
          <p className="mt-1.5 leading-relaxed text-neutral-700">{message}</p>
        )}
        {action && <div className="mt-3.5 flex flex-wrap gap-2">{action}</div>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded p-1 text-neutral-500 transition-colors hover:bg-neutral-200/70 hover:text-neutral-950"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}

export default StatusAlert;
