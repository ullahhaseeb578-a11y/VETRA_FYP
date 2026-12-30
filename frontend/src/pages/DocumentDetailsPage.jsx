import { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Copy,
  FileSearch,
  FileText,
  List,
  Loader2,
  Trash2,
} from 'lucide-react';
import ConfirmDeleteDialog from '../components/ConfirmDeleteDialog';
import FileTypeBadge from '../components/FileTypeBadge';
import StatusAlert from '../components/StatusAlert';
import StatusBadge from '../components/StatusBadge';
import {
  deleteDocument,
  extractApiError,
  getDocumentById,
  getDocumentRequirements,
  getDocumentText,
  processDocument,
} from '../services/api';
import { formatFileSize, formatUploadDate } from '../utils/formatters';

function MetaCell({ label, value, mono = false }) {
  return (
    <div className="rounded-md border border-neutral-200 bg-neutral-50 p-4">
      <dt className="font-mono text-[10px] font-medium uppercase tracking-wider text-neutral-500">
        {label}
      </dt>
      <dd
        className={`mt-1.5 text-sm font-medium text-neutral-950 break-all ${
          mono ? 'font-mono text-xs tabular-nums' : ''
        }`}
      >
        {value}
      </dd>
    </div>
  );
}

function DocumentDetailsPage({ documentId, onNavigate, onDeleted }) {
  const [documentData, setDocumentData] = useState(null);
  const [extractedText, setExtractedText] = useState('');
  const [requirements, setRequirements] = useState([]);
  const [loading, setLoading] = useState(true);
  const [processing, setProcessing] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');
  const [processNotice, setProcessNotice] = useState(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const loadDocument = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [doc, textPayload, reqs] = await Promise.all([
        getDocumentById(documentId),
        getDocumentText(documentId),
        getDocumentRequirements(documentId),
      ]);
      setDocumentData(doc);
      setExtractedText(textPayload?.extracted_text || '');
      setRequirements(Array.isArray(reqs) ? reqs : []);
    } catch (err) {
      setDocumentData(null);
      setError(extractApiError(err, 'Could not load document metadata.').message);
    } finally {
      setLoading(false);
    }
  }, [documentId]);

  useEffect(() => {
    loadDocument();
  }, [loadDocument]);

  async function handleExtractRequirements() {
    if (!documentData || processing) return;

    setProcessing(true);
    setError('');
    setProcessNotice(null);

    try {
      const result = await processDocument(documentData.id);
      setRequirements(Array.isArray(result.requirements) ? result.requirements : []);

      // Refresh metadata so requirements_extracted_at and count stay current.
      const updatedDoc = await getDocumentById(documentData.id);
      setDocumentData(updatedDoc);

      if (result.status === 'no_requirements') {
        setProcessNotice({
          variant: 'warning',
          tag: 'No Matches',
          title: 'No requirement statements identified',
          message: result.message,
        });
      } else {
        setProcessNotice({
          variant: updatedDoc.extraction_status === 'partial' ? 'warning' : 'success',
          tag: updatedDoc.extraction_status === 'partial' ? 'Partial' : 'Completed',
          title: 'Requirement extraction finished',
          message: result.message,
        });
      }
    } catch (err) {
      const parsed = extractApiError(err, 'Failed to extract requirements from this document.');
      setProcessNotice({
        variant: 'error',
        tag: 'Blocked',
        title: 'Requirement extraction failed',
        message: parsed.message,
      });
    } finally {
      setProcessing(false);
    }
  }

  async function handleCopyText() {
    if (!extractedText) return;
    try {
      await navigator.clipboard.writeText(extractedText);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  async function handleConfirmDelete() {
    if (!documentData || deleting) return;

    setDeleting(true);
    setError('');
    try {
      const result = await deleteDocument(documentData.id);
      setDeleteOpen(false);
      onDeleted({
        variant: 'success',
        tag: 'Deleted',
        title: 'Document deleted',
        message: result.message || `"${documentData.original_filename}" was removed.`,
      });
    } catch (err) {
      setError(extractApiError(err, 'Failed to delete this document.').message);
      setDeleteOpen(false);
    } finally {
      setDeleting(false);
    }
  }

  const isEligible =
    documentData &&
    documentData.validation_status === 'accepted' &&
    (documentData.extraction_status === 'extracted' ||
      documentData.extraction_status === 'partial');

  return (
    <div className="space-y-6">
      <button
        type="button"
        onClick={() => onNavigate('/documents')}
        className="inline-flex items-center gap-2 rounded-md px-2 py-1 text-sm font-medium text-neutral-600 transition-colors hover:bg-neutral-200/60 hover:text-neutral-950"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to Documents
      </button>

      {loading ? (
        <div className="flex items-center justify-center gap-2.5 rounded-md border border-neutral-200 bg-white px-6 py-20 text-sm text-neutral-500">
          <Loader2 className="h-4 w-4 animate-spin text-neutral-950" aria-hidden="true" />
          Loading document details...
        </div>
      ) : error && !documentData ? (
        <StatusAlert
          variant="error"
          title="Document unavailable"
          message={error}
          action={
            <button
              type="button"
              onClick={() => onNavigate('/documents')}
              className="rounded-md bg-neutral-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
            >
              Return to Documents
            </button>
          }
        />
      ) : (
        documentData && (
          <>
            {error && (
              <StatusAlert
                variant="error"
                title="Action failed"
                message={error}
                onDismiss={() => setError('')}
              />
            )}

            {documentData.extraction_status === 'partial' && (
              <StatusAlert
                variant="warning"
                tag="Partial Extraction"
                title="Incomplete text extraction detected"
                message={
                  documentData.status_message ||
                  'Some pages or blocks in this document could not be extracted. Review the text below carefully.'
                }
              />
            )}

            {processNotice && (
              <StatusAlert
                variant={processNotice.variant}
                tag={processNotice.tag}
                title={processNotice.title}
                message={processNotice.message}
                onDismiss={() => setProcessNotice(null)}
                action={
                  requirements.length > 0 && (
                    <button
                      type="button"
                      onClick={() => onNavigate(`/documents/${documentData.id}/requirements`)}
                      className="inline-flex items-center gap-1.5 rounded-md bg-neutral-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
                    >
                      View Requirements ({requirements.length})
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )
                }
              />
            )}

            {/* Header & Metadata */}
            <section className="rounded-md border border-neutral-200 bg-white p-6">
              <div className="flex flex-col gap-5 border-b border-neutral-200 pb-6 sm:flex-row sm:items-start sm:justify-between">
                <div className="flex min-w-0 items-start gap-3.5">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md border border-neutral-200 bg-neutral-50 text-neutral-950">
                    <FileText className="h-5 w-5" aria-hidden="true" strokeWidth={1.75} />
                  </div>
                  <div className="min-w-0">
                    <h1 className="text-xl font-semibold tracking-tight text-neutral-950 break-all sm:text-2xl">
                      {documentData.original_filename}
                    </h1>
                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-neutral-500">
                      <FileTypeBadge type={documentData.file_type} />
                      <StatusBadge status={documentData.extraction_status} />
                      <span className="font-mono tabular-nums">
                        {formatFileSize(documentData.file_size)}
                      </span>
                      <span>·</span>
                      <span>{formatUploadDate(documentData.upload_date)}</span>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={processing || !isEligible}
                    onClick={handleExtractRequirements}
                    title={
                      isEligible
                        ? 'Run requirement identification on this document'
                        : 'Only accepted documents with extracted text can be processed'
                    }
                    className="inline-flex items-center justify-center gap-2 rounded-md bg-neutral-950 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-neutral-800 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {processing ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                        Extracting...
                      </>
                    ) : (
                      <>
                        <FileSearch className="h-4 w-4" aria-hidden="true" />
                        Extract Requirements
                      </>
                    )}
                  </button>

                  <button
                    type="button"
                    disabled={processing}
                    onClick={() => setDeleteOpen(true)}
                    className="inline-flex items-center justify-center gap-2 rounded-md border border-neutral-300 bg-white px-3.5 py-2 text-sm font-medium text-neutral-700 transition-colors hover:border-neutral-950 hover:text-neutral-950 disabled:opacity-50"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                    Delete
                  </button>
                </div>
              </div>

              <dl className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <MetaCell label="Document ID" value={`#${documentData.id}`} mono />
                <MetaCell
                  label="Validation Status"
                  value={documentData.validation_status.toUpperCase()}
                  mono
                />
                <MetaCell
                  label="Pages"
                  value={documentData.page_count != null ? String(documentData.page_count) : 'N/A'}
                  mono
                />
                <MetaCell
                  label="Requirements Extracted"
                  value={String(requirements.length)}
                  mono
                />
              </dl>

              {documentData.status_message && (
                <p className="mt-4 text-xs leading-relaxed text-neutral-600">
                  <span className="font-mono uppercase tracking-wider text-neutral-400">
                    Validation Note:{' '}
                  </span>
                  {documentData.status_message}
                </p>
              )}
            </section>

            {/* Extracted Text Viewer (FR-08) */}
            <section className="overflow-hidden rounded-md border border-neutral-200 bg-white">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-4">
                <div>
                  <h2 className="text-sm font-semibold text-neutral-950">Extracted Document Text</h2>
                  <p className="text-xs text-neutral-500">
                    Read-only text extracted from the validated source document
                  </p>
                </div>
                <button
                  type="button"
                  disabled={!extractedText}
                  onClick={handleCopyText}
                  className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-xs font-medium text-neutral-800 transition-colors hover:border-neutral-950 disabled:opacity-40"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                      Copy Text
                    </>
                  )}
                </button>
              </div>

              {extractedText ? (
                <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap break-words bg-neutral-50 p-5 font-mono text-xs leading-relaxed text-neutral-800">
                  {extractedText}
                </pre>
              ) : (
                <div className="p-6 text-sm text-neutral-500">
                  No extracted text is available for this document.
                </div>
              )}
            </section>

            {/* Extracted Requirements Summary (FR-10 to FR-12) */}
            <section className="overflow-hidden rounded-md border border-neutral-200 bg-white">
              <div className="flex flex-col gap-3 border-b border-neutral-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-start gap-3">
                  <List className="mt-0.5 h-4.5 w-4.5 shrink-0 text-neutral-700" aria-hidden="true" />
                  <div>
                    <h2 className="text-sm font-semibold text-neutral-950">
                      Identified Requirements ({requirements.length})
                    </h2>
                    <p className="text-xs text-neutral-500">
                      Each statement receives a unique internal ID while preserving any source ID
                      and exact source wording.
                    </p>
                  </div>
                </div>

                {requirements.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onNavigate(`/documents/${documentData.id}/requirements`)}
                    className="inline-flex items-center justify-center gap-1.5 rounded-md border border-neutral-300 bg-white px-3.5 py-1.5 text-xs font-medium text-neutral-900 transition-colors hover:border-neutral-950"
                  >
                    Open Full List
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>

              {requirements.length === 0 ? (
                <div className="p-6 text-sm text-neutral-500">
                  No requirements have been persisted yet. Click{' '}
                  <span className="font-medium text-neutral-950">Extract Requirements</span> above
                  to identify and store requirement statements from this document.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-neutral-200 text-left text-sm">
                    <thead className="bg-neutral-50">
                      <tr>
                        <th className="px-5 py-2.5 font-mono text-[10px] font-medium uppercase tracking-wider text-neutral-500">
                          Internal ID
                        </th>
                        <th className="px-4 py-2.5 font-mono text-[10px] font-medium uppercase tracking-wider text-neutral-500">
                          Source ID
                        </th>
                        <th className="px-4 py-2.5 font-mono text-[10px] font-medium uppercase tracking-wider text-neutral-500">
                          Statement
                        </th>
                        <th className="px-5 py-2.5 font-mono text-[10px] font-medium uppercase tracking-wider text-neutral-500">
                          Location
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-200 bg-white">
                      {requirements.slice(0, 5).map((req) => (
                        <tr key={req.id} className="hover:bg-neutral-50">
                          <td className="whitespace-nowrap px-5 py-3 font-mono text-xs font-medium text-neutral-950">
                            {req.internal_id}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-neutral-600">
                            {req.source_id || '—'}
                          </td>
                          <td className="max-w-md px-4 py-3">
                            <button
                              type="button"
                              onClick={() => onNavigate(`/requirements/${req.id}`)}
                              className="line-clamp-2 text-left text-xs font-medium text-neutral-900 hover:underline"
                            >
                              {req.source_text}
                            </button>
                          </td>
                          <td className="whitespace-nowrap px-5 py-3 font-mono text-[11px] text-neutral-500">
                            {req.source_location}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <ConfirmDeleteDialog
              open={deleteOpen}
              documentName={documentData.original_filename}
              isDeleting={deleting}
              onCancel={() => setDeleteOpen(false)}
              onConfirm={handleConfirmDelete}
            />
          </>
        )
      )}
    </div>
  );
}

export default DocumentDetailsPage;
