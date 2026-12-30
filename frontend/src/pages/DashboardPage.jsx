import { useCallback, useEffect, useState } from 'react';
import {
  ArrowRight,
  FileStack,
  HardDrive,
  List,
  Loader2,
  RefreshCw,
  Upload,
} from 'lucide-react';
import DocumentTable from '../components/DocumentTable';
import EmptyState from '../components/EmptyState';
import StatusAlert from '../components/StatusAlert';
import { extractApiError, getDashboardStats } from '../services/api';

function MetricCard({ label, value, caption, icon: Icon }) {
  return (
    <div className="rounded-md border border-neutral-200 bg-white p-5">
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
          {label}
        </span>
        {Icon && <Icon className="h-4 w-4 text-neutral-400" aria-hidden="true" strokeWidth={1.75} />}
      </div>
      <p className="mt-3 text-2xl font-semibold tracking-tight tabular-nums text-neutral-950">
        {value}
      </p>
      <p className="mt-1 text-xs text-neutral-500">{caption}</p>
    </div>
  );
}

function DashboardPage({ onNavigate, onRetryHealth }) {
  const [stats, setStats] = useState({
    total_documents: 0,
    total_requirements: 0,
    max_file_size_mb: 50,
    counts_by_type: { PDF: 0, DOCX: 0 },
    counts_by_extraction_status: { extracted: 0, partial: 0 },
    recent_documents: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadStats = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getDashboardStats(5);
      setStats({
        total_documents: data.total_documents ?? 0,
        total_requirements: data.total_requirements ?? 0,
        max_file_size_mb: data.max_file_size_mb ?? 50,
        counts_by_type: data.counts_by_type ?? { PDF: 0, DOCX: 0 },
        counts_by_extraction_status: data.counts_by_extraction_status ?? {
          extracted: 0,
          partial: 0,
        },
        recent_documents: Array.isArray(data.recent_documents) ? data.recent_documents : [],
      });
    } catch (err) {
      setError(extractApiError(err, 'Could not load dashboard statistics.').message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  function handleRetry() {
    loadStats();
    if (onRetryHealth) {
      onRetryHealth();
    }
  }

  const pdfCount = stats.counts_by_type?.PDF ?? 0;
  const docxCount = stats.counts_by_type?.DOCX ?? 0;
  const partialCount = stats.counts_by_extraction_status?.partial ?? 0;

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-neutral-500">
            Overview
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-neutral-950 sm:text-3xl">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-neutral-600">
            SRS document handling, validation, text extraction, and requirement identification.
          </p>
        </div>

        <button
          type="button"
          onClick={() => onNavigate('/upload')}
          className="inline-flex items-center justify-center gap-2 rounded-md bg-neutral-950 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-neutral-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-neutral-950"
        >
          <Upload className="h-4 w-4" aria-hidden="true" />
          Upload SRS
        </button>
      </div>

      {/* Architectural Intro Panel */}
      <section className="rounded-md border border-neutral-950 bg-neutral-950 p-6 text-white sm:p-8">
        <span className="inline-flex items-center rounded border border-neutral-700 px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest text-neutral-300">
          FYP-I · Iterations 1 &amp; 2
        </span>
        <h2 className="mt-4 text-xl font-semibold tracking-tight sm:text-2xl">
          VETRA Workspace
        </h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-neutral-300">
          Upload PDF or DOCX Software Requirements Specifications. Each file is verified for format,
          integrity, and SRS content before its readable text and identifiable requirement
          statements are stored in PostgreSQL.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => onNavigate('/upload')}
            className="inline-flex items-center gap-2 rounded-md bg-white px-4 py-2 text-sm font-medium text-neutral-950 transition-colors hover:bg-neutral-200"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Upload Document
          </button>
          <button
            type="button"
            onClick={() => onNavigate('/documents')}
            className="inline-flex items-center gap-2 rounded-md border border-neutral-700 bg-transparent px-4 py-2 text-sm font-medium text-white transition-colors hover:border-neutral-400"
          >
            Browse Documents
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </section>

      {error && (
        <StatusAlert
          variant="error"
          tag="Connection"
          title="Unable to load dashboard data"
          message={error}
          action={
            <button
              type="button"
              onClick={handleRetry}
              className="inline-flex items-center gap-1.5 rounded-md bg-neutral-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry
            </button>
          }
        />
      )}

      {/* KPI Metrics */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Total Documents"
          value={loading || error ? '—' : stats.total_documents}
          caption={
            loading || error
              ? 'Stored in PostgreSQL'
              : partialCount > 0
                ? `${partialCount} with partial extraction`
                : 'Validated SRS files'
          }
          icon={FileStack}
        />
        <MetricCard
          label="Extracted Reqs"
          value={loading || error ? '—' : stats.total_requirements}
          caption="Identified with unique internal IDs"
          icon={List}
        />
        <MetricCard
          label="Format Breakdown"
          value={loading || error ? '—' : `${pdfCount} PDF · ${docxCount} DOCX`}
          caption="Accepted formats: PDF & DOCX"
          icon={FileStack}
        />
        <MetricCard
          label="Max Upload Size"
          value={`${stats.max_file_size_mb} MB`}
          caption="Server-side enforced limit"
          icon={HardDrive}
        />
      </section>

      {/* Recent Uploads */}
      <section className="overflow-hidden rounded-md border border-neutral-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-neutral-950">Recent Uploads</h2>
            <p className="text-xs text-neutral-500">Up to the 5 most recently validated documents</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleRetry}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-xs font-medium text-neutral-800 transition-colors hover:border-neutral-950 disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh
            </button>
            {stats.total_documents > 0 && (
              <button
                type="button"
                onClick={() => onNavigate('/documents')}
                className="inline-flex items-center gap-1 rounded-md px-3 py-1.5 text-xs font-medium text-neutral-950 transition-colors hover:bg-neutral-100"
              >
                View All
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2.5 px-6 py-14 text-sm text-neutral-500">
            <Loader2 className="h-4 w-4 animate-spin text-neutral-950" aria-hidden="true" />
            Loading recent documents...
          </div>
        ) : error ? (
          <div className="px-6 py-12 text-center">
            <p className="text-sm font-medium text-neutral-800">
              Recent documents are unavailable.
            </p>
            <p className="mt-1 text-xs text-neutral-500">
              Start the VETRA backend server, then select Retry.
            </p>
            <button
              type="button"
              onClick={handleRetry}
              className="mt-4 inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-3.5 py-2 text-xs font-medium text-neutral-800 hover:border-neutral-950"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry
            </button>
          </div>
        ) : stats.recent_documents.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={FileStack}
              title="No SRS documents uploaded yet"
              description="Upload a readable PDF or DOCX Software Requirements Specification to begin validation and extraction."
              actionLabel="Upload SRS Document"
              onAction={() => onNavigate('/upload')}
            />
          </div>
        ) : (
          <DocumentTable
            documents={stats.recent_documents}
            onView={(docId) => onNavigate(`/documents/${docId}`)}
            compact
          />
        )}
      </section>
    </div>
  );
}

export default DashboardPage;
