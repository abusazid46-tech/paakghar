# PAAKGHAR (পাকঘৰ) — UI/UX Redesign Audit & Implementation Plan

## 1. Existing Frontend Inventory
- `src/app/page.tsx`: Login & Restaurant Onboarding
- `src/app/dashboard/page.tsx`: Monolithic 800-line Owner Dashboard (Overview, Orders, Tables & QR, Menu, Inventory, CRM, Analytics & AI, Staff, Branches, Invoices)
- `src/app/pos/page.tsx`: POS Terminal
- `src/app/kds/page.tsx`: Kitchen Display System (KDS)
- `src/app/waiter/page.tsx`: Waiter Floor & Alerts
- `src/app/menu/[token]/page.tsx`: Customer QR Ordering PWA
- `src/app/admin/page.tsx`: Jajabor AI Super Admin

## 2. Identified UI/UX Inconsistencies
1. **No Shared Design System**: Each page duplicates buttons, badges, modals, tables, and toast/error banners inline instead of using shared primitives in `src/components/ui/` and `src/components/layout/`.
2. **Design Tokens**: `design-tokens.css` is missing; Deep Green `#0B2B24` and Muted Text `#738078` are not tokenized.
3. **Owner Dashboard**: Missing visual charts (payment method distribution, top-selling dishes bar visualization, order channel breakdown), Kanban view for Live Orders, search/filters, and toast notifications.
4. **POS**: Lacks 3-section desktop/tablet layout (Categories+Menu | Cart+Controls | Checkout+Split Payment), keyboard search focus (`/`), and quick discount/table-transfer controls.
5. **KDS & Waiter**: Need larger touch targets (`>= 44px`), elapsed-time urgency indicators, sound toggle, and mobile-first waiter floor navigation.
6. **Accessibility & Responsive**: Need consistent `aria-label`s, `focus-visible` rings, non-color-only status pills, and mobile drawer navigation on `320px–430px`.

## 3. Phased Execution Plan
- **Phase 2**: Create `src/styles/design-tokens.css`, `src/components/ui/` (`Button`, `Badge`, `Card`, `Modal`, `Toast`, `Skeleton`, `EmptyState`), and `src/components/layout/AppShell.tsx`.
- **Phase 3**: Refine Customer QR PWA (`menu/[token]/page.tsx`) with design tokens, accessibility labels, and feedback/split-bill request polish.
- **Phase 4**: Redesign Owner Dashboard (`dashboard/page.tsx`, including Live Orders List + Kanban view, visual analytics bars, and shared UI components) + 3-pane POS (`pos/page.tsx`).
- **Phase 5**: Redesign KDS (`kds/page.tsx`) & mobile-first Waiter (`waiter/page.tsx`).
- **Phase 6**: Redesign Super Admin (`admin/page.tsx`) & Auth (`page.tsx`) using the shared design system.
- **Phase 7**: Run `tsc --noEmit`, `npm.cmd run build`, restart `:3010`, and verify all routes return HTTP `200`.

