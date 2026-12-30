import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, FileText, Loader2, MapPin } from 'lucide-react';
import StatusAlert from '../components/StatusAlert';
import { extractApiError, getRequirementById } from '../services/api';
import { formatUploadDate } from '../utils/formatters';

function DetailField({ label, value, mono = false }) {
  return (
    <div className="rounded-md border border-neutral-200 bg-neutral-50 p-4">
      <dt className="font-mono text-[10px] font-medium uppercase tracking-wider text-neutral-500">
        {label}
      </dt>
      <dd
        className={`mt-1.5 text-sm font-medium text-neutral-950 break-words ${
          mono ? 'font-mono text-xs' : ''
        }`}
      >
        {value}
      </dd>
    </div>
  );
}

function RequirementDetailsPage({ requirementId, onNavigate }) {
  const [reqData, setReqData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadRequirement = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getRequirementById(requirementId);
      setReqData(data);
    } catch (err) {
      setReqData(null);
      setError(extractApiError(err, 'Could not load requirement details.').message);
    } finally {
      setLoading(false);
    }
  }, [requirementId]);

  useEffect(() => {
    loadRequirement();
  }, [loadRequirement]);

  return (
    <div className="space-y-6">
      <button
        type="button"
        onClick={() => onNavigate('/requirements')}
        className="inline-flex items-center gap-2 rounded-md px-2 py-1 text-sm font-medium text-neutral-600 transition-colors hover:bg-neutral-200/60 hover:text-neutral-950"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to Requirements
      </button>

      {loading ? (
        <div className="flex items-center justify-center gap-2.5 rounded-md border border-neutral-200 bg-white px-6 py-20 text-sm text-neutral-500">
          <Loader2 className="h-4 w-4 animate-spin text-neutral-950" aria-hidden="true" />
          Loading requirement...
        </div>
      ) : error && !reqData ? (
        <StatusAlert
          variant="error"
          title="Requirement unavailable"
          message={error}
          action={
            <button
              type="button"
              onClick={() => onNavigate('/requirements')}
              className="rounded-md bg-neutral-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
            >
              Return to Requirements
            </button>
          }
        />
      ) : (
        reqData && (
          <section className="rounded-md border border-neutral-200 bg-white p-6 sm:p-8">
            <div className="border-b border-neutral-200 pb-6">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center rounded bg-neutral-950 px-2.5 py-0.5 font-mono text-xs font-medium text-white">
                  {reqData.internal_id}
                </span>
                {reqData.source_id ? (
                  <span className="inline-flex items-center rounded border border-neutral-300 bg-neutral-50 px-2.5 py-0.5 font-mono text-xs text-neutral-800">
                    Source: {reqData.source_id}
                  </span>
                ) : (
                  <span className="inline-flex items-center rounded border border-dashed border-neutral-300 bg-white px-2.5 py-0.5 font-mono text-xs text-neutral-500">
                    No source ID
                  </span>
                )}
              </div>

              <h1 className="mt-4 text-xl font-semibold tracking-tight text-neutral-950 sm:text-2xl">
                {reqData.title}
              </h1>

              <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-neutral-500">
                <button
                  type="button"
                  onClick={() => onNavigate(`/documents/${reqData.document_id}`)}
                  className="inline-flex items-center gap-1.5 font-medium text-neutral-950 hover:underline"
                >
                  <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                  {reqData.document_filename || `Document #${reqData.document_id}`}
                </button>
                <span className="inline-flex items-center gap-1.5 font-mono">
                  <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                  {reqData.source_location}
                </span>
                <span>Extracted {formatUploadDate(reqData.created_at)}</span>
              </div>
            </div>

            <div className="mt-6 space-y-6">
              <div>
                <h2 className="font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                  Exact Source Text
                </h2>
                <div className="mt-2 rounded-md border border-neutral-200 bg-neutral-50 p-5 text-sm leading-relaxed text-neutral-950">
                  {reqData.source_text}
                </div>
              </div>

              <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <DetailField label="Internal Identifier" value={reqData.internal_id} mono />
                <DetailField
                  label="Preserved Source ID"
                  value={reqData.source_id || 'Not present in source'}
                  mono={Boolean(reqData.source_id)}
                />
                <DetailField label="Source Location" value={reqData.source_location} mono />
              </dl>
            </div>
          </section>
        )
      )}
    </div>
  );
}

export default RequirementDetailsPage;
