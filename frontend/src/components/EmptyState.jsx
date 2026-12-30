function EmptyState({ icon: Icon, title, description, actionLabel, onAction }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-neutral-300 bg-neutral-50 px-6 py-14 text-center">
      {Icon && (
        <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-md border border-neutral-200 bg-white text-neutral-700">
          <Icon className="h-5 w-5" aria-hidden="true" strokeWidth={1.75} />
        </div>
      )}
      <h3 className="text-sm font-semibold text-neutral-950">{title}</h3>
      <p className="mt-1.5 max-w-md text-xs leading-relaxed text-neutral-600">{description}</p>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-5 inline-flex items-center justify-center rounded-md bg-neutral-950 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-neutral-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-neutral-950"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

export default EmptyState;
