"use client";

import React from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

type ButtonVariant = "primary" | "secondary" | "accent" | "success" | "danger" | "ghost";

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: "sm" | "md" | "lg";
}) {
  const variants: Record<ButtonVariant, string> = {
    primary: "bg-[#123D32] text-[#F4EBDD] hover:bg-[#0B2B24]",
    secondary: "bg-white text-[#202923] border border-[#202923]/15 hover:bg-[#F4EBDD]/50",
    accent: "bg-[#C18A50] text-[#202923] hover:bg-[#C18A50]/90",
    success: "bg-[#23865B] text-white hover:bg-[#23865B]/90",
    danger: "bg-[#C74646] text-white hover:bg-[#C74646]/90",
    ghost: "bg-transparent text-[#202923] hover:bg-[#202923]/5",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs min-h-[34px]",
    md: "px-4 py-2.5 text-sm min-h-[42px]",
    lg: "px-5 py-3 text-base min-h-[48px]",
  };
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({
  className = "",
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={`bg-white rounded-2xl border border-[#202923]/10 shadow-[var(--pg-shadow-sm)] ${className}`}
    >
      {children}
    </div>
  );
}

export function StatusBadge({
  status,
  held = false,
}: {
  status: string;
  held?: boolean;
}) {
  const label = held ? "HELD DRAFT" : status.replace(/_/g, " ").toUpperCase();
  let cls = "bg-[#738078]/15 text-[#202923] border-[#738078]/25";
  if (held || status === "bill_requested" || status === "partially_paid" || status === "occupied") {
    cls = "bg-[#C18A50]/20 text-[#7A4E20] border-[#C18A50]/35";
  } else if (["READY", "SERVED", "paid", "active", "available", "Healthy", "Settled"].includes(status)) {
    cls = "bg-[#23865B]/15 text-[#176342] border-[#23865B]/30";
  } else if (["CANCELLED", "FAILED", "suspended", "Low Stock"].includes(status)) {
    cls = "bg-[#C74646]/15 text-[#A53030] border-[#C74646]/30";
  } else if (["NEW", "ACCEPTED", "PREPARING", "issued", "trial"].includes(status)) {
    cls = "bg-[#123D32]/10 text-[#123D32] border-[#123D32]/25";
  }
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border tracking-wide ${cls}`}
    >
      {label}
    </span>
  );
}

export function DietaryMark({ type }: { type: string }) {
  const isVeg = type === "veg";
  const isEgg = type === "egg";
  const border = isVeg ? "border-[#23865B]" : isEgg ? "border-[#C18A50]" : "border-[#C74646]";
  const fill = isVeg ? "bg-[#23865B]" : isEgg ? "bg-[#C18A50]" : "bg-[#C74646]";
  return (
    <span
      title={type}
      aria-label={type}
      className={`w-3.5 h-3.5 rounded-sm border flex items-center justify-center shrink-0 ${border}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${fill}`} />
    </span>
  );
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[1px] flex items-end sm:items-center justify-center p-0 sm:p-4"
    >
      <div className="bg-white w-full sm:max-w-md rounded-t-2xl sm:rounded-2xl p-6 shadow-[var(--pg-shadow-lg)] border border-[#202923]/10 max-h-[90vh] overflow-y-auto">
        <div className="flex justify-between items-start pb-3 border-b border-[#202923]/10 mb-4">
          <div>
            <h3 className="font-bold text-lg text-[#123D32]">{title}</h3>
            {subtitle && <p className="text-xs text-[#738078] mt-0.5">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-[#738078] hover:text-[#202923] hover:bg-[#202923]/5"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function ToastBanner({
  message,
  type = "info",
  onDismiss,
}: {
  message: string | null;
  type?: "success" | "error" | "info";
  onDismiss?: () => void;
}) {
  if (!message) return null;
  const styles = {
    success: "bg-[#23865B]/12 border-[#23865B]/30 text-[#123D32]",
    error: "bg-[#C74646]/12 border-[#C74646]/30 text-[#A53030]",
    info: "bg-[#C18A50]/15 border-[#C18A50]/35 text-[#202923]",
  };
  const Icon = type === "success" ? CheckCircle2 : type === "error" ? AlertCircle : Info;
  return (
    <div className={`p-3.5 rounded-xl border text-sm font-medium flex items-center justify-between gap-3 ${styles[type]}`}>
      <span className="flex items-center gap-2">
        <Icon className="w-4 h-4 shrink-0" />
        {message}
      </span>
      {onDismiss && (
        <button onClick={onDismiss} aria-label="Dismiss" className="opacity-70 hover:opacity-100">
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}) {
  return (
    <div className="bg-white rounded-2xl border border-dashed border-[#202923]/20 p-10 text-center">
      <div className="w-12 h-12 rounded-2xl bg-[#F4EBDD] text-[#123D32] flex items-center justify-center mx-auto mb-3">
        <Icon className="w-6 h-6" />
      </div>
      <div className="font-bold text-sm text-[#202923]">{title}</div>
      <p className="text-xs text-[#738078] mt-1 max-w-sm mx-auto">{description}</p>
    </div>
  );
}

export function Skeleton({ className = "h-20 w-full" }: { className?: string }) {
  return <div className={`animate-pulse rounded-2xl bg-[#202923]/10 ${className}`} />;
}

