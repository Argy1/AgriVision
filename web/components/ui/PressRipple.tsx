"use client";

import { useEffect } from "react";

const TARGET = "button, a, [role='button'], [data-ripple]";

/**
 * Efek riak (ripple) dari titik sentuh pada tombol & tautan berbentuk blok, untuk seluruh
 * situs. Satu pendengar `pointerdown` di dokumen; riak disisipkan sebagai span absolut di
 * dalam elemen yang ditekan lalu dihapus setelah animasinya selesai. Tautan inline di dalam
 * teks, elemen nonaktif, dan elemen bertanda `data-no-ripple` dilewati. Tidak berjalan bila
 * pengguna memilih "kurangi gerakan".
 */
export function PressRipple() {
  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    function onPointerDown(event: PointerEvent) {
      if (reduceMotion.matches || event.button !== 0) return;
      const target = (event.target as Element | null)?.closest<HTMLElement>(TARGET);
      if (!target || target.closest("[data-no-ripple]")) return;
      if (target instanceof HTMLButtonElement && target.disabled) return;
      const style = window.getComputedStyle(target);
      if (style.display === "inline") return;

      const rect = target.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return;
      if (style.position === "static") target.style.position = "relative";

      const host = document.createElement("span");
      host.className = "av-ripple-host";
      host.setAttribute("aria-hidden", "true");
      const ripple = document.createElement("span");
      ripple.className = "av-ripple";
      const size = Math.hypot(rect.width, rect.height) * 2;
      ripple.style.width = ripple.style.height = `${size}px`;
      ripple.style.left = `${event.clientX - rect.left}px`;
      ripple.style.top = `${event.clientY - rect.top}px`;
      host.appendChild(ripple);
      target.appendChild(host);
      ripple.addEventListener("animationend", () => host.remove(), { once: true });
      window.setTimeout(() => host.remove(), 1000); // cadangan bila animationend tidak terpicu
    }

    document.addEventListener("pointerdown", onPointerDown, { passive: true });
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, []);

  return null;
}
