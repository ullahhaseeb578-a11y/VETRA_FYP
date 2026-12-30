import { Eye, FileText, Trash2 } from 'lucide-react';
import { formatFileSize, formatUploadDate } from '../utils/formatters';
import FileTypeBadge from './FileTypeBadge';
import StatusBadge from './StatusBadge';

function DocumentTable({ documents, onView, onDelete, compact = false }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-neutral-200 text-left text-sm">
        <thead className="bg-neutral-50">
          <tr>
            <th scope="col" className="px-5 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
              Document
            </th>
            <th scope="col" className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
              Type
            </th>
            <th scope="col" className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
              Extraction
            </th>
            {!compact && (
              <th scope="col" className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
                Reqs
              </th>
            )}
            <th scope="col" className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
              Size
            </th>
            <th scope="col" className="px-4 py-3 font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
              Uploaded
            </th>
            <th scope="col" className="px-5 py-3 text-right font-mono text-[11px] font-medium uppercase tracking-wider text-neutral-500">
              Actions
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-200 bg-white">
          {documents.map((doc) => (
            <tr key={doc.id} className="transition-colors hover:bg-neutral-50">
              <td className="max-w-xs px-5 py-3.5">
                <div className="flex items-center gap-3">
                  <FileText className="h-4 w-4 shrink-0 text-neutral-400" aria-hidden="true" strokeWidth={1.75} />
                  <button
                    type="button"
                    onClick={() => onView(doc.id)}
                    className="truncate text-left font-medium text-neutral-950 hover:underline"
                    title={doc.original_filename}
                  >
                    {doc.original_filename}
                  </button>
                </div>
              </td>
              <td className="whitespace-nowrap px-4 py-3.5">
                <FileTypeBadge type={doc.file_type} />
              </td>
              <td className="whitespace-nowrap px-4 py-3.5">
                <StatusBadge status={doc.extraction_status} />
              </td>
              {!compact && (
                <td className="whitespace-nowrap px-4 py-3.5 font-mono text-xs tabular-nums text-neutral-700">
                  {doc.requirement_count ?? 0}
                </td>
              )}
              <td className="whitespace-nowrap px-4 py-3.5 font-mono text-xs tabular-nums text-neutral-600">
                {formatFileSize(doc.file_size)}
              </td>
              <td className="whitespace-nowrap px-4 py-3.5 text-xs text-neutral-600">
                {formatUploadDate(doc.upload_date)}
              </td>
              <td className="whitespace-nowrap px-5 py-3.5">
                <div className="flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => onView(doc.id)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-2.5 py-1.5 text-xs font-medium text-neutral-900 transition-colors hover:border-neutral-950 hover:bg-neutral-950 hover:text-white"
                  >
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    View
                  </button>
                  {!compact && onDelete && (
                    <button
                      type="button"
                      onClick={() => onDelete(doc)}
                      aria-label={`Delete ${doc.original_filename}`}
                      className="inline-flex items-center gap-1.5 rounded-md border border-neutral-200 bg-white px-2.5 py-1.5 text-xs font-medium text-neutral-600 transition-colors hover:border-neutral-950 hover:bg-neutral-100 hover:text-neutral-950"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Delete
                    </button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default DocumentTable;
