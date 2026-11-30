"use client";

import { useEffect, useId, useRef, useState } from "react";

export interface MenuItem {
  label: string;
  /** Shown under the label, e.g. why the item is disabled. */
  hint?: string;
  onSelect?: () => void;
  disabled?: boolean;
  tone?: "default" | "hold" | "danger";
}

const TONE = {
  default: "text-ink",
  hold: "text-hold",
  danger: "text-[#A1281C]",
};

/** The "more actions" button on an Order card and its small popup menu. */
export function CardMenu({ label, items }: { label: string; items: MenuItem[] }) {
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLDivElement>(null);
  const menuId = useId();

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !wrapper.current?.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  return (
    <div ref={wrapper} className="relative">
      <button
        type="button"
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen((o) => !o)}
        className={`flex h-10 w-10 items-center justify-center rounded-lg border text-body ${
          open ? "border-[#B9BFCA] bg-[#EDEFF3]" : "border-[#D5D9E0] bg-surface hover:bg-canvas"
        }`}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <circle cx="5" cy="12" r="1.8" />
          <circle cx="12" cy="12" r="1.8" />
          <circle cx="19" cy="12" r="1.8" />
        </svg>
      </button>

      {open && (
        <div
          id={menuId}
          role="menu"
          aria-label={label}
          className="absolute right-0 top-[46px] z-10 flex w-[200px] flex-col gap-0.5 rounded-[10px] border border-line bg-surface p-1.5 shadow-lg"
        >
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              role="menuitem"
              disabled={item.disabled}
              onClick={() => {
                setOpen(false);
                item.onSelect?.();
              }}
              className={`flex min-h-11 flex-col items-start justify-center gap-0.5 rounded-md px-2.5 py-1.5 text-left text-[13px] font-semibold hover:bg-canvas disabled:cursor-not-allowed disabled:text-[#6B7380] disabled:hover:bg-transparent ${
                TONE[item.tone ?? "default"]
              }`}
            >
              {item.label}
              {item.hint && <span className="text-xs font-normal">{item.hint}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
