import { useCallback, useEffect, useState } from 'react';
import { FileStack, Loader2, RefreshCw, Search, Upload } from 'lucide-react';
import ConfirmDeleteDialog from '../components/ConfirmDeleteDialog';
import DocumentTable from '../components/DocumentTable';
import EmptyState from '../components/EmptyState';
import StatusAlert from '../components/StatusAlert';
import { deleteDocument, extractApiError, getDocuments } from '../services/api';

function DocumentsPage({ onNavigate, flashNotice, onClearFlash }) {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState(null);
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [targetDoc, setTargetDoc] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const loadDocuments = useCallback(async (signal) => {
    setLoading(true);
    setError('');
    try {
      const data = await getDocuments(
        {
          q: debouncedSearch || undefined,
          file_type: typeFilter || undefined,
          extraction_status: statusFilter || undefined,
        },
        signal
      );
      setDocuments(Array.isArray(data) ? data : []);
    } catch (err) {
      if (err?.code === 'ERR_CANCELED') return;
      setError(extractApiError(err, 'Could not load uploaded documents.').message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, typeFilter, statusFilter]);

  useEffect(() => {
    const controller = new AbortController();
    loadDocuments(controller.signal);
    return () => controller.abort();
  }, [loadDocuments]);

  useEffect(() => {
    if (flashNotice) {
      setNotice(flashNotice);
      onClearFlash();
    }
  }, [flashNotice, onClearFlash]);

  async function handleConfirmDelete() {
    if (!targetDoc || deleting) return;

    setDeleting(true);
    setError('');
    setNotice(null);

    try {
      const result = await deleteDocument(targetDoc.id);
      setDocuments((prev) => prev.filter((item) => item.id !== targetDoc.id));
      setNotice({
        variant: 'success',
        tag: 'Deleted',
        title: 'Document deleted',
        message: result.message || `"${targetDoc.original_filename}" was removed.`,
      });
      setTargetDoc(null);
    } catch (err) {
      setError(extractApiError(err, 'Failed to delete the selected document.').message);
      setTargetDoc(null);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-neutral-500">
            Repository
          </p>
          <div className="mt-1 flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-neutral-950 sm:text-3xl">
              Documents
            </h1>
            {!loading && !error && (
              <span className="inline-flex items-center rounded border border-neutral-300 bg-white px-2 py-0.5 font-mono text-xs tabular-nums text-neutral-700">
                {documents.length}
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-neutral-600">
            Inspect validation outcomes, extracted text, or remove stored SRS documents.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => loadDocuments()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-3.5 py-2 text-sm font-medium text-neutral-800 transition-colors hover:border-neutral-950 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => onNavigate('/upload')}
            className="inline-flex items-center gap-2 rounded-md bg-neutral-950 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-neutral-800"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Upload SRS
          </button>
        </div>
      </div>

      {notice && (
        <StatusAlert
          variant={notice.variant || 'success'}
          tag={notice.tag}
          title={notice.title}
          message={notice.message}
          onDismiss={() => setNotice(null)}
        />
      )}

      {error && (
        <StatusAlert
          variant="error"
          title="Unable to load documents"
          message={error}
          onDismiss={() => setError('')}
          action={
            <button
              type="button"
              onClick={() => loadDocuments()}
              className="inline-flex items-center gap-1.5 rounded-md bg-neutral-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry
            </button>
          }
        />
      )}

      {/* Filters */}
      <section className="grid grid-cols-1 gap-3 rounded-md border border-neutral-200 bg-white p-4 sm:grid-cols-3">
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-neutral-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Search filename..."
            className="w-full rounded-md border border-neutral-300 bg-white py-2 pr-3 pl-9 text-sm text-neutral-950 placeholder:text-neutral-400 focus:border-neutral-950 focus:outline-none"
          />
        </div>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          aria-label="Filter by document format"
          className="rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-950 focus:border-neutral-950 focus:outline-none"
        >
          <option value="">All Formats</option>
          <option value="PDF">PDF</option>
          <option value="DOCX">DOCX</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by extraction status"
          className="rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-950 focus:border-neutral-950 focus:outline-none"
        >
          <option value="">All Extraction Statuses</option>
          <option value="extracted">Extracted</option>
          <option value="partial">Partial</option>
          <option value="no_text">No Text</option>
          <option value="failed">Failed</option>
        </select>
      </section>

      <section className="overflow-hidden rounded-md border border-neutral-200 bg-white">
        {loading ? (
          <div className="flex items-center justify-center gap-2.5 px-6 py-16 text-sm text-neutral-500">
            <Loader2 className="h-4 w-4 animate-spin text-neutral-950" aria-hidden="true" />
            Loading uploaded documents...
          </div>
        ) : documents.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={FileStack}
              title="No documents found"
              description={
                debouncedSearch || typeFilter || statusFilter
                  ? 'No stored documents match your active filters.'
                  : 'Upload a valid PDF or DOCX SRS document to get started.'
              }
              actionLabel={
                debouncedSearch || typeFilter || statusFilter
                  ? 'Clear Filters'
                  : 'Upload SRS Document'
              }
              onAction={() => {
                if (debouncedSearch || typeFilter || statusFilter) {
                  setSearchInput('');
                  setTypeFilter('');
                  setStatusFilter('');
                } else {
                  onNavigate('/upload');
                }
              }}
            />
          </div>
        ) : (
          <DocumentTable
            documents={documents}
            onView={(docId) => onNavigate(`/documents/${docId}`)}
            onDelete={(doc) => setTargetDoc(doc)}
          />
        )}
      </section>

      <ConfirmDeleteDialog
        open={Boolean(targetDoc)}
        documentName={targetDoc?.original_filename || ''}
        isDeleting={deleting}
        onCancel={() => setTargetDoc(null)}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}

export default DocumentsPage;
