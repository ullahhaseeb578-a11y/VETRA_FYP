import { useState } from 'react';
import { Menu } from 'lucide-react';
import vetraLogo from '../assets/vetra-logo.png';
import Sidebar from './Sidebar';

function Layout({ backendStatus, onRetryHealth, children }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-neutral-50 text-neutral-950">
      <Sidebar
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        backendStatus={backendStatus}
        onRetryHealth={onRetryHealth}
      />

      <div className="flex min-h-screen flex-col lg:pl-60">
        {/* Mobile / tablet header */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between bg-black px-4 text-white lg:hidden">
          <img
            src={vetraLogo}
            alt="Vetra."
            className="h-7 w-auto object-contain select-none"
          />
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open navigation menu"
            className="rounded-md border border-neutral-800 p-1.5 text-neutral-200 transition-colors hover:border-neutral-600 hover:text-white"
          >
            <Menu className="h-4.5 w-4.5" />
          </button>
        </header>

        <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10 sm:px-6 sm:py-12">
          {children}
        </main>
      </div>
    </div>
  );
}

export default Layout;
