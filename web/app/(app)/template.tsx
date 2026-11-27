import { ViewTransition } from "react";

/**
 * Template dibuat ulang setiap pindah halaman (beda dengan layout yang menetap), jadi di sini
 * isi halaman diberi animasi keluar/masuk (React <ViewTransition>, lihat globals.css bagian
 * "Transisi halaman"). Browser tanpa View Transitions API tetap normal, tanpa animasi ini.
 */
export default function Template({ children }: { children: React.ReactNode }) {
  return (
    // enter="none": isi halaman baru masuk lewat animasi bertahap .page-stagger (PageContainer).
    <ViewTransition enter="none" exit="page-out" default="none">
      {children}
    </ViewTransition>
  );
}
