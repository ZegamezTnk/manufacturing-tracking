"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Production Board", icon: BoardIcon },
  { href: "/orders", label: "Orders", icon: ListIcon },
  { href: "/resources", label: "Resources", icon: StackIcon },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Main"
      className="flex max-w-full flex-[1_1_220px] flex-col gap-6 border-r border-line bg-surface px-4 py-6"
    >
      <div className="flex items-center gap-2.5 px-2">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M3 21V9l6 4V9l6 4V5l6 4v12z" />
          </svg>
        </div>
        <div className="flex flex-col">
          <span className="text-[15px] font-bold">Line Tracker</span>
          <span className="text-xs text-muted">Manufacturing prototype</span>
        </div>
      </div>

      <ul className="flex flex-col gap-1">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={`flex min-h-11 items-center gap-2.5 rounded-lg px-3 ${
                  active ? "bg-accent-soft font-semibold text-accent-strong" : "text-body hover:bg-canvas"
                }`}
              >
                <Icon />
                {label}
              </Link>
            </li>
          );
        })}
      </ul>

      <p className="mt-auto rounded-lg bg-canvas p-3 text-xs leading-relaxed text-muted">
        Products, Routes, Steps and Resources are managed in{" "}
        <a href="http://localhost:8000/admin/" className="font-semibold text-accent hover:text-accent-strong">
          Django Admin
        </a>
        .
      </p>
    </nav>
  );
}

function BoardIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="4" width="5" height="16" rx="1" />
      <rect x="10" y="4" width="5" height="10" rx="1" />
      <rect x="17" y="4" width="4" height="13" rx="1" />
    </svg>
  );
}

function ListIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />
    </svg>
  );
}

function StackIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 8l-9-5-9 5 9 5 9-5zM3 8v8l9 5 9-5V8" />
    </svg>
  );
}
