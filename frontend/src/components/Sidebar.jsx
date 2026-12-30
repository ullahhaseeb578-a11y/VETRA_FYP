
import { Upload, X } from 'lucide-react';
import vetraLogo from '../assets/vetra-logo.png';

function Sidebar({ mobileOpen, onCloseMobile }) {
  const sidebarContent = (
    <div className="flex h-full flex-col bg-black text-neutral-100">
      {/* Brand header */}
      <div className="flex h-20 items-center justify-between border-b border-neutral-800 px-5">
        <div className="flex items-center">
          <img
            src={vetraLogo}
            alt="Vetra."
            className="h-9 w-auto object-contain select-none"
          />
        </div>

        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="rounded-md p-1.5 text-neutral-400 transition-colors hover:bg-neutral-900 hover:text-white lg:hidden"
        >
          <X className="h-4.5 w-4.5" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-5" aria-label="Main navigation">
        <p className="px-3 pb-2 font-mono text-[10px] font-medium uppercase tracking-widest text-neutral-500">
          Workspace
        </p>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-current="page"
          className="flex w-full items-center gap-2.5 rounded-md bg-white px-3 py-2 text-sm font-medium text-black transition-colors"
        >
          <Upload className="h-4 w-4 shrink-0" aria-hidden="true" strokeWidth={1.85} />
          <span>Upload SRS</span>
        </button>
      </nav>

      {/* Footer */}
      <div className="border-t border-neutral-800 px-5 py-4">
        <p className="font-mono text-[10px] uppercase tracking-wider text-neutral-500">
          PDF &amp; DOCX · Max 50 MB
        </p>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:block lg:w-60">
        {sidebarContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className="fixed inset-0 bg-black/50 backdrop-blur-[1px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="fixed inset-y-0 left-0 z-50 w-60 bg-black shadow-2xl">
            {sidebarContent}
          </aside>
        </div>
      )}
    </>
  );
}

export default Sidebar;
