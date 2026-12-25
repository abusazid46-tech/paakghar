"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Menu, X, LogOut } from "lucide-react";

export interface NavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export function AppShell({
  brandTitle = "PAAKGHAR",
  brandSubtitle,
  navItems,
  activeId,
  onSelect,
  footerLinks,
  onSignOut,
  headerRight,
  pageTitle,
  pageSubtitle,
  children,
}: {
  brandTitle?: string;
  brandSubtitle?: string;
  navItems: NavItem[];
  activeId: string;
  onSelect: (id: string) => void;
  footerLinks?: { href: string; label: string; icon: React.ComponentType<{ className?: string }> }[];
  onSignOut?: () => void;
  headerRight?: React.ReactNode;
  pageTitle: string;
  pageSubtitle?: string;
  children: React.ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex flex-col justify-between h-full">
      <div>
        <div className="px-2 py-3 border-b border-white/10 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#0B2B24] border border-[#C18A50]/70 flex items-center justify-center font-bold text-[#C18A50]">
              প
            </div>
            <div className="min-w-0">
              <div className="text-base font-bold tracking-wide text-[#F4EBDD] truncate">
                {brandTitle}
              </div>
              {brandSubtitle && (
                <div className="text-[11px] text-[#C18A50] truncate">{brandSubtitle}</div>
              )}
            </div>
          </div>
          <button
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 text-[#F4EBDD]/70"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="mt-4 space-y-1" aria-label="Primary Navigation">
          {navItems.map((n) => (
            <button
              key={n.id}
              onClick={() => {
                onSelect(n.id);
                setMobileOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition min-h-[42px] ${
                activeId === n.id
                  ? "bg-[#C18A50] text-[#202923] font-semibold shadow-sm"
                  : "text-[#F4EBDD]/85 hover:bg-white/10"
              }`}
            >
              <n.icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{n.label}</span>
            </button>
          ))}
        </nav>

        {footerLinks && footerLinks.length > 0 && (
          <div className="mt-6 pt-4 border-t border-white/10 space-y-1">
            <div className="px-3 text-[10px] uppercase tracking-wider text-[#F4EBDD]/50 font-semibold">
              Operational Terminals
            </div>
            {footerLinks.map((fl) => (
              <Link
                key={fl.href}
                href={fl.href}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-sm text-[#F4EBDD]/90 hover:bg-white/10 min-h-[40px]"
              >
                <fl.icon className="w-4 h-4 text-[#C18A50] shrink-0" />
                <span>{fl.label}</span>
              </Link>
            ))}
          </div>
        )}
      </div>

      {onSignOut && (
        <button
          onClick={onSignOut}
          className="mt-4 flex items-center gap-2 px-3 py-2.5 rounded-xl text-sm text-[#F4EBDD]/80 hover:bg-white/10 min-h-[42px]"
        >
          <LogOut className="w-4 h-4" /> Sign Out
        </button>
      )}
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F4EBDD]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex w-64 bg-[#123D32] text-[#F4EBDD] flex-col p-4 shrink-0 sticky top-0 h-screen overflow-y-auto">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-72 max-w-[85vw] bg-[#123D32] text-[#F4EBDD] p-4 h-full overflow-y-auto z-10">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white/80 backdrop-blur-md border-b border-[#202923]/10 px-4 sm:px-6 lg:px-8 py-3.5 sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl bg-[#123D32] text-[#F4EBDD]"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h1 className="text-lg sm:text-xl font-bold text-[#123D32] capitalize">{pageTitle}</h1>
              {pageSubtitle && <p className="text-xs text-[#738078]">{pageSubtitle}</p>}
            </div>
          </div>
          {headerRight && <div className="flex items-center gap-2.5">{headerRight}</div>}
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}

