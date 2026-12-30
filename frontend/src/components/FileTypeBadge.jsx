function FileTypeBadge({ type }) {
  const normalized = (type || 'FILE').toUpperCase();
  const isPdf = normalized === 'PDF';

  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider ${
        isPdf
          ? 'border-neutral-950 bg-white text-neutral-950'
          : 'border-neutral-300 bg-neutral-100 text-neutral-800'
      }`}
    >
      {normalized}
    </span>
  );
}

export default FileTypeBadge;
