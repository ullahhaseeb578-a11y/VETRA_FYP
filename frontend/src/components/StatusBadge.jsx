import { EXTRACTION_STATUS_LABELS } from '../utils/formatters';

const STATUS_STYLES = {
  extracted: 'border-neutral-950 bg-neutral-950 text-white',
  partial: 'border-dashed border-neutral-600 bg-neutral-100 text-neutral-950',
  no_text: 'border-neutral-300 bg-white text-neutral-600',
  failed: 'border-neutral-950 bg-white text-neutral-950',
};

function StatusBadge({ status }) {
  const normalized = (status || 'extracted').toLowerCase();
  const classes = STATUS_STYLES[normalized] || STATUS_STYLES.extracted;
  const label = EXTRACTION_STATUS_LABELS[normalized] || status || 'Unknown';

  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 font-mono text-[10px] font-medium uppercase tracking-wider ${classes}`}
    >
      {label}
    </span>
  );
}

export default StatusBadge;
