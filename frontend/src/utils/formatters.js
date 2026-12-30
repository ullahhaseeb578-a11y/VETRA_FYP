export const MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024; // 50 MB default (configured on server too)
export const ALLOWED_EXTENSIONS = ['.pdf', '.docx'];
export const FILE_INPUT_ACCEPT = [
  '.pdf',
  '.docx',
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
].join(',');

export const EXTRACTION_STATUS_LABELS = {
  extracted: 'Extracted',
  partial: 'Partial',
  no_text: 'No Text',
  failed: 'Failed',
};

export const STAGE_LABELS = {
  format_validation: 'Format Validation',
  integrity_validation: 'Document Integrity',
  extraction: 'Text Extraction',
  srs_validation: 'SRS Content Validation',
  requirement_extraction: 'Requirement Extraction',
  network: 'Connection Error',
  timeout: 'Timeout',
  server: 'Server Error',
};

export function formatFileSize(bytes) {
  if (typeof bytes !== 'number' || Number.isNaN(bytes) || bytes < 0) {
    return '0 B';
  }
  if (bytes === 0) {
    return '0 B';
  }
  const units = ['B', 'KB', 'MB', 'GB'];
  const unitIndex = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** unitIndex;
  return unitIndex === 0
    ? `${bytes} B`
    : `${value.toFixed(value >= 100 ? 0 : value >= 10 ? 1 : 2)} ${units[unitIndex]}`;
}

export function formatUploadDate(isoString) {
  if (!isoString) {
    return '—';
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return '—';
  }
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function getFileExtension(filename = '') {
  const lastDot = filename.lastIndexOf('.');
  if (lastDot === -1) {
    return '';
  }
  return filename.slice(lastDot).toLowerCase();
}

export function validateSelectedFile(file) {
  if (!file) {
    return 'Please select a PDF or DOCX file to upload.';
  }

  const extension = getFileExtension(file.name);
  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    return 'Unsupported file format. Only PDF (.pdf) and DOCX (.docx) documents are allowed.';
  }

  if (file.size === 0) {
    return 'The selected file is empty. Please choose a valid non-empty document.';
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    return 'File exceeds the maximum allowed size of 50 MB.';
  }

  return '';
}
