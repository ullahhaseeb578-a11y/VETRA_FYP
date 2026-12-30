import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, Eye, List, Loader2, RefreshCw, Search } from 'lucide-react';
import EmptyState from '../components/EmptyState';
import StatusAlert from '../components/StatusAlert';
import {
  extractApiError,
  getAllRequirements,
  getDocumentById,
  getDocumentRequirements,
} from '../services/api';

function RequirementsPage({ documentId = null, onNavigate }) {
  const [requirements, setRequirements] = useState([]);
  const [sourceDoc, setSourceDoc] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const loadData = useCallback(
    async (signal) => {
      setLoading(true);
      setError('');
      const filters = { q: debouncedSearch || undefined };

      try {
        if (documentId) {
          const [doc, reqs] = await Promise.all([
            getDocumentById(documentId),
            getDocumentRequirements(documentId, filters, signal),
          ]);
          setSourceDoc(doc);
          setRequirements(Array.isArray(reqs) ? reqs : []);
        } else {
          setSourceDoc(null);
          const reqs = await getAllRequirements(filters, signal);
          setRequirements(Array.isArray(reqs) ? reqs : []);
        }
      } catch (err) {
        if (err?.code === 'ERR_CANCELED') return;
        setError(extractApiError(err, 'Could not load extracted requirements.').message);
      } finally {
        setLoading(false);
      }
    },
    [documentId, debouncedSearch]
  );

  useEffect(() => {
    const controller = new AbortController();
    loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  return (
    <div className="space-y-6">
      {documentId && (
        <button
          type="button"
          onClick={() => onNavigate(`/documents/${documentId}`)}
          className="inline-flex items-center gap-2 rounded-md px-2 py-1 text-sm font-medium text-neutral-600 transition-colors hover:bg-neutral-200/60 hover:text-neutral-950"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Document Details
        </button>
      )}

      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-neutral-500">
            Extracted Output
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-neutral-950 sm:text-3xl">
              {sourceDoc ? sourceDoc.original_filename : 'Requirements'}
            </h1>
            {!loading && !error && (
              <span className="inline-flex items-center rounded border border-neutral-300 bg-white px-2 py-0.5 font-mono text-xs tabular-nums text-neutral-700">
                {requirements.length}
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-neutral-600">
            Read-only list of extracted requirement statements with preserved source identifiers and
            document locations.
          </p>
        </div>

        <button
          type="button"
          onClick={() => loadData()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-3.5 py-2 text-sm font-medium text-neutral-800 transition-colors hover:border-neutral-950 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
          Refresh
        </button>
      </div>

      {error && (
        <StatusAlert
          variant="error"
          title="Error loading requirements"
          message={error}
          onDismiss={() => setError('')}
          action={
            <button
              type="button"
              onClick={() => loadData()}
              className="rounded-md bg-neutral-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
            >
              Retry
            </button>
          }
        />
      )}

      {/* Search */}
      <section className="rounded-md border border-neutral-200 bg-white p-4">
        <div className="relative max-w-md">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-neutral-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Search internal ID, source ID, text, or location..."
            className="w-full rounded-md border border-neutral-300 bg-white py-2 pr-3 pl-9 text-sm text-neutral-950 placeholder:text-neutral-400 focus:border-neutral-950 focus:outline-none"
          />
        </div>
      </section>

      {/* Table */}
      <section className="overflow-hidden rounded-md border border-neutral-200 bg-white">
        {loading ? (
          <div className="flex items-center justify-center gap-2.5 px-6 py-16 text-sm text-neutral-500">
            <Loader2 className="h-4 w-4 animate-spin text-neutral-950" aria-hidden="true" />
            Loading requirements...
          </div>
        ) : requirements.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={List}
              title="No requirements found"
              description={
                debouncedSearch
                  ? 'No extracted requirements match your search query.'
                  : documentId
                    ? 'Run Extract Requirements on this document to populate requirement statements.'
                    : 'Upload a valid SRS document and run Extract Requirements on its details page.'
              }
              actionLabel={
                debouncedSearch
                  ? 'Clear Search'
                  : documentId
                    ? 'Back to Document'
                    : 'Go to Documents'
              }
              onAction={() => {
                if (debouncedSearch) {
                  setSearchInput('');
                } else {
                  onNavigate(documentId ? `/documents/${documentId}` : '/documents');
                }
              }}
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-neutral-200 text-left text-sm">
              <thead className="bg-neutral-50">
                <tr>
                  <th className="px-5 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                    Internal ID
                  </th>
                  <th className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                    Source ID
                  </th>
                  <th className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                    Requirement Statement
                  </th>
                  {!documentId && (
                    <th className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                      Document
                    </th>
                  )}
                  <th className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                    Location
                  </th>
                  <th className="px-5 py-3 text-right font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200 bg-white">
                {requirements.map((req) => (
                  <tr key={req.id} className="transition-colors hover:bg-neutral-50">
                    <td className="whitespace-nowrap px-5 py-3.5 font-mono text-xs font-semibold text-neutral-950">
                      {req.internal_id}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 font-mono text-xs text-neutral-600">
                      {req.source_id || '—'}
                    </td>
                    <td className="max-w-md px-4 py-3.5">
                      <button
                        type="button"
                        onClick={() => onNavigate(`/requirements/${req.id}`)}
                        className="line-clamp-2 text-left text-xs font-medium text-neutral-950 hover:underline sm:text-sm"
                      >
                        {req.title}
                      </button>
                    </td>
                    {!documentId && (
                      <td className="max-w-[160px] truncate px-4 py-3.5 text-xs text-neutral-600">
                        <button
                          type="button"
                          onClick={() => onNavigate(`/documents/${req.document_id}`)}
                          className="truncate hover:text-neutral-950 hover:underline"
                          title={req.document_filename || `Document #${req.document_id}`}
                        >
                          {req.document_filename || `Document #${req.document_id}`}
                        </button>
                      </td>
                    )}
                    <td className="whitespace-nowrap px-4 py-3.5 font-mono text-[11px] text-neutral-500">
                      {req.source_location}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => onNavigate(`/requirements/${req.id}`)}
                        className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-2.5 py-1.5 text-xs font-medium text-neutral-900 transition-colors hover:border-neutral-950 hover:bg-neutral-950 hover:text-white"
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export default RequirementsPage;
