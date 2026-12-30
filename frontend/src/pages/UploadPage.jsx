import { useState } from 'react';
import { Check, Copy, Loader2, RefreshCw, RotateCcw, Upload } from 'lucide-react';
import FileDropzone from '../components/FileDropzone';
import FileTypeBadge from '../components/FileTypeBadge';
import StatusAlert from '../components/StatusAlert';
import { extractApiError, getDocumentText, uploadDocument } from '../services/api';
import { formatFileSize, STAGE_LABELS, validateSelectedFile } from '../utils/formatters';

function UploadPage() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [validationError, setValidationError] = useState('');
  const [uploadError, setUploadError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadedDoc, setUploadedDoc] = useState(null);
  const [extractedText, setExtractedText] = useState('');
  const [textLoading, setTextLoading] = useState(false);
  const [textError, setTextError] = useState('');
  const [copied, setCopied] = useState(false);

  function resetAll() {
    setSelectedFile(null);
    setValidationError('');
    setUploadError(null);
    setUploadProgress(0);
    setUploadedDoc(null);
    setExtractedText('');
    setTextLoading(false);
    setTextError('');
    setCopied(false);
  }

  function handleFileSelect(file) {
    setUploadError(null);
    setUploadedDoc(null);
    setExtractedText('');
    setTextError('');
    setCopied(false);
    setUploadProgress(0);

    const errorMessage = validateSelectedFile(file);
    if (errorMessage) {
      setSelectedFile(null);
      setValidationError(errorMessage);
      return;
    }

    setValidationError('');
    setSelectedFile(file);
  }

  function handleClearFile() {
    setSelectedFile(null);
    setValidationError('');
    setUploadError(null);
    setUploadProgress(0);
  }

  async function fetchExtractedText(documentId) {
    setTextLoading(true);
    setTextError('');
    setExtractedText('');
    try {
      const payload = await getDocumentText(documentId);
      setExtractedText(payload?.extracted_text || '');
    } catch (err) {
      setTextError(
        extractApiError(err, 'Failed to load extracted text from the server.').message
      );
    } finally {
      setTextLoading(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!selectedFile || uploading) return;

    const clientError = validateSelectedFile(selectedFile);
    if (clientError) {
      setValidationError(clientError);
      return;
    }

    setUploading(true);
    setUploadError(null);
    setValidationError('');
    setUploadedDoc(null);
    setExtractedText('');
    setTextError('');
    setCopied(false);
    setUploadProgress(0);

    try {
      const response = await uploadDocument(selectedFile, (progressEvent) => {
        if (progressEvent.total) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          setUploadProgress(percent);
        }
      });

      const doc = response?.document;
      setUploadedDoc(doc);
      setSelectedFile(null);
      setUploadProgress(100);

      if (doc?.id) {
        await fetchExtractedText(doc.id);
      }
    } catch (err) {
      setUploadError(extractApiError(err, 'Failed to upload the SRS document.'));
    } finally {
      setUploading(false);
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

  const isPartial = uploadedDoc?.extraction_status === 'partial';

  return (
    <div className="space-y-6">
      <div className="text-center">
        <h1 className="text-2xl font-semibold tracking-tight text-neutral-950 sm:text-3xl">
          Upload SRS Document
        </h1>
        <p className="mx-auto mt-2 max-w-xl text-sm text-neutral-600">
          Upload a PDF or DOCX file (up to 50 MB) to validate its format, integrity, and SRS
          content, then view the extracted text below.
        </p>
      </div>

      {/* Upload Workspace */}
      <form
        onSubmit={handleSubmit}
        className="rounded-md border border-neutral-200 bg-white p-6"
      >
        <FileDropzone
          selectedFile={selectedFile}
          disabled={uploading}
          onFileSelect={handleFileSelect}
          onClear={handleClearFile}
        />

        {uploading && (
          <div className="mt-5 space-y-2 rounded-md border border-neutral-200 bg-neutral-50 p-4">
            <div className="flex items-center justify-between text-xs font-medium text-neutral-800">
              <span className="inline-flex items-center gap-2">
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                {uploadProgress >= 100
                  ? 'Validating document and extracting text...'
                  : 'Uploading document...'}
              </span>
              <span className="font-mono tabular-nums">{uploadProgress}%</span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-neutral-200">
              <div
                className="h-full bg-neutral-950 transition-all duration-150"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-end gap-2.5 border-t border-neutral-200 pt-5">
          {(selectedFile || uploadedDoc || uploadError || validationError) && !uploading && (
            <button
              type="button"
              onClick={resetAll}
              className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-4 py-2 text-sm font-medium text-neutral-800 transition-colors hover:border-neutral-950"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              {uploadedDoc ? 'Upload Another' : 'Clear'}
            </button>
          )}
          <button
            type="submit"
            disabled={!selectedFile || uploading}
            className="inline-flex items-center justify-center gap-2 rounded-md bg-neutral-950 px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-neutral-800 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Processing...
              </>
            ) : (
              <>
                <Upload className="h-4 w-4" aria-hidden="true" />
                Upload &amp; Extract
              </>
            )}
          </button>
        </div>
      </form>

      {/* Validation & Upload Feedback */}
      {validationError && (
        <StatusAlert
          variant="error"
          tag="Format Validation"
          title="File rejected before upload"
          message={validationError}
          onDismiss={() => setValidationError('')}
          action={
            <button
              type="button"
              onClick={resetAll}
              className="inline-flex items-center gap-1.5 rounded-md border border-neutral-950 bg-white px-3 py-1.5 text-xs font-medium text-neutral-950 hover:bg-neutral-950 hover:text-white"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Try Another File
            </button>
          }
        />
      )}

      {uploadError && (
        <StatusAlert
          variant="error"
          tag={STAGE_LABELS[uploadError.stage] || 'Validation Failed'}
          title={
            uploadError.errorCode === 'non_srs_content'
              ? 'Rejected as non-SRS document'
              : uploadError.errorCode === 'no_extractable_text'
                ? 'Text extraction failed'
                : uploadError.errorCode === 'password_protected'
                  ? 'Password-protected document rejected'
                  : 'Document upload rejected'
          }
          message={uploadError.message}
          onDismiss={() => setUploadError(null)}
          action={
            <button
              type="button"
              onClick={resetAll}
              className="inline-flex items-center gap-1.5 rounded-md bg-neutral-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry Upload
            </button>
          }
        />
      )}

      {uploadedDoc && (
        <StatusAlert
          variant={isPartial ? 'warning' : 'success'}
          tag={isPartial ? 'Partial Extraction' : 'Accepted as SRS'}
          title={
            isPartial
              ? 'Document accepted with incomplete extraction'
              : 'SRS document validated successfully'
          }
          message={`${uploadedDoc.original_filename} (${formatFileSize(uploadedDoc.file_size)}) — ${
            uploadedDoc.status_message || 'Validation passed and text was extracted.'
          }`}
        />
      )}

      {/* Extracted Text Output (same page, powered by GET /api/documents/:id/text) */}
      {uploadedDoc && (
        <section className="overflow-hidden rounded-md border border-neutral-200 bg-white">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-4">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-neutral-950">Extracted Text</h2>
                <FileTypeBadge type={uploadedDoc.file_type} />
                {uploadedDoc.page_count != null && (
                  <span className="font-mono text-xs text-neutral-500">
                    {uploadedDoc.page_count} {uploadedDoc.page_count === 1 ? 'page' : 'pages'}
                  </span>
                )}
              </div>
              <p className="mt-0.5 truncate text-xs text-neutral-500" title={uploadedDoc.original_filename}>
                {uploadedDoc.original_filename}
              </p>
            </div>

            <button
              type="button"
              disabled={!extractedText || textLoading}
              onClick={handleCopyText}
              className="inline-flex items-center gap-1.5 rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-xs font-medium text-neutral-800 transition-colors hover:border-neutral-950 disabled:cursor-not-allowed disabled:opacity-40"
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

          {textLoading ? (
            <div className="flex items-center justify-center gap-2.5 px-5 py-14 text-sm text-neutral-500">
              <Loader2 className="h-4 w-4 animate-spin text-neutral-950" aria-hidden="true" />
              Loading extracted text...
            </div>
          ) : textError ? (
            <div className="p-5">
              <StatusAlert
                variant="error"
                tag="Text Retrieval"
                title="Could not load extracted text"
                message={textError}
                action={
                  <button
                    type="button"
                    onClick={() => fetchExtractedText(uploadedDoc.id)}
                    className="inline-flex items-center gap-1.5 rounded-md bg-neutral-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-800"
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Retry
                  </button>
                }
              />
            </div>
          ) : extractedText ? (
            <pre className="max-h-[32rem] overflow-y-auto whitespace-pre-wrap break-words bg-neutral-50 p-5 font-mono text-xs leading-relaxed text-neutral-800">
              {extractedText}
            </pre>
          ) : (
            <div className="p-6 text-center text-sm text-neutral-500">
              No readable text was returned for this document.
            </div>
          )}
        </section>
      )}
    </div>
  );
}

export default UploadPage;
