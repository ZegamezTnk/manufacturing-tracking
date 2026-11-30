"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";

export function SummaryTiles() {
  const summary = useQuery({ queryKey: ["summary"], queryFn: api.summary, refetchInterval: 5_000 });
  const s = summary.data;

  const tiles = [
    { label: "Pending", value: s?.counts.Pending, note: "Created, not released", tone: "text-ink" },
    { label: "In Production", value: s?.counts["In Production"], note: "Across all Routes", tone: "text-accent" },
    { label: "On Hold", value: s?.counts["On Hold"], note: "Waiting to resume", tone: "text-hold" },
    { label: "Overdue", value: s?.overdue, note: "Past due date, not finished", tone: "text-warn" },
    { label: "Completed", value: s?.completed_last_7_days, note: "Last 7 days", tone: "text-done" },
  ];

  return (
    <section aria-label="Order summary" className="grid grid-cols-[repeat(auto-fit,minmax(160px,1fr))] gap-3">
      {tiles.map((t) => (
        <div key={t.label} className="flex flex-col gap-1 rounded-xl border border-line bg-surface px-4 py-3.5">
          <span className="text-xs font-semibold uppercase tracking-wide text-muted">{t.label}</span>
          <span className={`text-[26px] font-bold ${t.tone}`}>{t.value ?? "–"}</span>
          <span className="text-xs text-muted">{t.note}</span>
        </div>
      ))}
    </section>
  );
}
