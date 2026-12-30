import { useRef, useState } from 'react';
import { FileText, UploadCloud, X } from 'lucide-react';
import { FILE_INPUT_ACCEPT, formatFileSize, getFileExtension } from '../utils/formatters';
import FileTypeBadge from './FileTypeBadge';

function FileDropzone({ selectedFile, disabled, onFileSelect, onClear }) {
  const inputRef = useRef(null);
  const dragDepthRef = useRef(0);
  const [isDragging, setIsDragging] = useState(false);

  function handleDragEnter(event) {
    event.preventDefault();
    if (disabled) return;
    dragDepthRef.current += 1;
    setIsDragging(true);
  }

  function handleDragOver(event) {
    event.preventDefault();
  }

  function handleDragLeave(event) {
    event.preventDefault();
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) {
      setIsDragging(false);
    }
  }

  function handleDrop(event) {
    event.preventDefault();
    dragDepthRef.current = 0;
    setIsDragging(false);
    if (disabled) return;
    const droppedFile = event.dataTransfer.files?.[0];
    if (droppedFile) {
      onFileSelect(droppedFile);
    }
  }

  function handleInputChange(event) {
    const chosenFile = event.target.files?.[0];
    if (chosenFile) {
      onFileSelect(chosenFile);
    }
    event.target.value = '';
  }

  function openPicker() {
    if (!disabled) {
      inputRef.current?.click();
    }
  }

  function handleKeyDown(event) {
    if (!disabled && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault();
      openPicker();
    }
  }

  const fileExtension = selectedFile
    ? getFileExtension(selectedFile.name).replace('.', '').toUpperCase()
    : '';

  return (
    <div className="space-y-4">
      <input
        ref={inputRef}
        type="file"
        accept={FILE_INPUT_ACCEPT}
        onChange={handleInputChange}
        className="sr-only"
        disabled={disabled}
        aria-label="Choose SRS document file"
      />

      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        onClick={openPicker}
        onKeyDown={handleKeyDown}
        onDragEnter={handleDragEnter}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`rounded-md border border-dashed p-10 text-center transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-neutral-950 sm:p-12 ${
          isDragging
            ? 'border-neutral-950 bg-neutral-100'
            : 'border-neutral-300 bg-neutral-50 hover:border-neutral-950 hover:bg-white'
        } ${disabled ? 'cursor-not-allowed opacity-50' : 'cursor-pointer'}`}
      >
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-md border border-neutral-300 bg-white text-neutral-950">
          <UploadCloud className="h-5 w-5" aria-hidden="true" strokeWidth={1.75} />
        </div>

        <h3 className="mt-4 text-sm font-semibold text-neutral-950">
          Drop your SRS document here, or click to browse
        </h3>
        <p className="mt-1 text-xs text-neutral-500">
          PDF (.pdf) and DOCX (.docx) only · Max 50 MB per file
        </p>

        <div className="mt-4 flex items-center justify-center gap-2">
          <FileTypeBadge type="PDF" />
          <FileTypeBadge type="DOCX" />
        </div>
      </div>

      {selectedFile && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-md border border-neutral-200 bg-neutral-50 p-3.5">
          <div className="flex min-w-0 items-center gap-3">
            <FileText className="h-4.5 w-4.5 shrink-0 text-neutral-700" aria-hidden="true" />
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-neutral-950" title={selectedFile.name}>
                {selectedFile.name}
              </p>
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-neutral-500">
                <FileTypeBadge type={fileExtension || 'FILE'} />
                <span className="font-mono tabular-nums">{formatFileSize(selectedFile.size)}</span>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={onClear}
            disabled={disabled}
            className="inline-flex items-center gap-1 rounded-md border border-neutral-300 bg-white px-2.5 py-1 text-xs font-medium text-neutral-700 transition-colors hover:border-neutral-950 hover:text-neutral-950 disabled:opacity-50"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            Remove
          </button>
        </div>
      )}
    </div>
  );
}

export default FileDropzone;
