"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { api, type ConsumptionTotal, type MaterialStock, type ResourceType } from "@/lib/api";
import { trimNumber } from "@/lib/format";

const TYPES: ("All" | ResourceType)[] = ["All", "Material", "Machine", "Labour"];
const PERIODS = [7, 30, 90];

export default function ResourcesPage() {
  const [type, setType] = useState<"All" | ResourceType>("All");
  const [days, setDays] = useState(7);
  const report = useQuery({
    queryKey: ["resources", days, type],
    queryFn: () => api.resources(days, type === "All" ? undefined : type),
    refetchInterval: 5_000,
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <header className="flex flex-col gap-1">
        <h1 className="text-[26px] font-bold tracking-tight">Resources</h1>
        <p className="text-muted">
          Material stock right now, and how much of every Resource the line has used against the standard.
        </p>
      </header>

      {report.isPending && <p className="text-muted">Loading Resources…</p>}
      {report.isError && (
        <p role="alert" className="rounded-lg bg-warn-soft p-4 text-warn">
          Could not load Resources. Is the backend running?
        </p>
      )}

      {report.data && (
        <>
          <section aria-labelledby="stock-h" className="flex flex-col gap-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="stock-h" className="text-base font-bold">
                Material stock
              </h2>
              <div className="flex gap-4 text-xs text-[#4A5260]">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm bg-[#8A93A1]" aria-hidden="true" />
                  Reserved
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm bg-accent" aria-hidden="true" />
                  Available
                </span>
              </div>
            </div>
            <ul className="grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-3">
              {report.data.materials.map((m) => (
                <MaterialCard key={m.id} material={m} />
              ))}
            </ul>
          </section>

          <section aria-labelledby="cons-h" className="flex flex-col gap-4 rounded-xl border border-line bg-surface p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-col gap-0.5">
                <h2 id="cons-h" className="text-base font-bold">
                  Consumption · last{" "}
                  <label htmlFor="period" className="sr-only">
                    Period
                  </label>
                  <select
                    id="period"
                    value={days}
                    onChange={(e) => setDays(Number(e.target.value))}
                    className="rounded-md border border-[#C9CED7] bg-surface px-1.5 py-0.5 text-base font-bold"
                  >
                    {PERIODS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>{" "}
                  days
                </h2>
                <span className="text-[13px] text-muted">
                  From completed and cancelled Steps. Standard is Standard Consumption × quantity.
                </span>
              </div>
              <div role="group" aria-label="Resource type" className="flex gap-1 rounded-[10px] bg-[#EDEFF3] p-1">
                {TYPES.map((t) => (
                  <button
                    key={t}
                    type="button"
                    aria-pressed={t === type}
                    onClick={() => setType(t)}
                    className={`min-h-9 rounded-[7px] px-3.5 ${t === type ? "bg-surface font-semibold shadow-sm" : "text-body hover:text-ink"}`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
            <ConsumptionTable rows={report.data.consumption.rows} />
          </section>
        </>
      )}
    </>
  );
}

function MaterialCard({ material: m }: { material: MaterialStock }) {
  const onHand = Number(m.on_hand);
  const pct = (part: string) => (onHand > 0 ? `${(Number(part) / onHand) * 100}%` : "0%");

  return (
    <li className={`flex flex-col gap-3 rounded-xl border bg-surface p-4 ${m.low ? "border-[#F2C79E]" : "border-line"}`}>
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-[15px] font-bold">{m.name}</h3>
        {m.low && <span className="rounded-full bg-warn-soft px-2 py-0.5 text-[11px] font-bold text-warn">Low</span>}
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className="text-[26px] font-bold">{trimNumber(m.available)}</span>
        <span className="text-muted">{m.unit} available</span>
      </div>
      <div
        role="img"
        aria-label={`${trimNumber(m.reserved)} ${m.unit} reserved, ${trimNumber(m.available)} ${m.unit} available of ${trimNumber(m.on_hand)} on hand`}
        className="flex h-2.5 overflow-hidden rounded-full bg-[#EDEFF3]"
      >
        <div className="bg-[#8A93A1]" style={{ width: pct(m.reserved) }} />
        <div className="bg-accent" style={{ width: pct(m.available) }} />
      </div>
      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-[13px]">
        <dt className="text-muted">On Hand</dt>
        <dd className="text-right font-semibold">
          {trimNumber(m.on_hand)} {m.unit}
        </dd>
        <dt className="text-muted">Reserved</dt>
        <dd className="text-right font-semibold">
          {trimNumber(m.reserved)} {m.unit}
        </dd>
      </dl>
      {m.blocked_orders.length > 0 && (
        <p className="text-xs leading-relaxed text-[#8A3A06]">
          Blocking{" "}
          {m.blocked_orders.map((o, i) => (
            <span key={o.id}>
              {i > 0 && ", "}
              <Link href={`/orders/${o.id}`} className="font-mono font-semibold underline">
                {o.code}
              </Link>
            </span>
          ))}
          : not enough to start.
        </p>
      )}
    </li>
  );
}

function ConsumptionTable({ rows }: { rows: ConsumptionTotal[] }) {
  if (rows.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-line p-6 text-center text-muted">
        Nothing recorded in this period yet. Consumption is recorded when a Step is completed or cancelled.
      </p>
    );
  }

  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse">
          <thead>
            <tr className="border-b border-line text-left text-xs font-semibold text-[#4A5260]">
              <th scope="col" className="px-3 py-2.5">Resource</th>
              <th scope="col" className="px-3 py-2.5">Type</th>
              <th scope="col" className="px-3 py-2.5 text-right">Standard</th>
              <th scope="col" className="px-3 py-2.5 text-right">Actual</th>
              <th scope="col" className="px-3 py-2.5 text-right">Variance</th>
              <th scope="col" className="w-[200px] px-3 py-2.5">vs Standard</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const v = Number(r.variance);
              const tone = v > 0 ? "text-warn" : v < 0 ? "text-done" : "text-[#4A5260]";
              const ratio = Number(r.standard) > 0 ? Number(r.actual) / Number(r.standard) : 0;
              const pct = r.variance_pct;
              return (
                <tr key={r.resource.name} className="border-b border-[#EEF0F4]">
                  <th scope="row" className="px-3 py-2.5 text-left font-semibold">
                    {r.resource.name}
                  </th>
                  <td className="px-3 py-2.5 text-[#4A5260]">{r.resource.type}</td>
                  <td className="px-3 py-2.5 text-right text-body">
                    {trimNumber(r.standard)} {r.resource.unit}
                  </td>
                  <td className="px-3 py-2.5 text-right font-semibold">
                    {trimNumber(r.actual)} {r.resource.unit}
                  </td>
                  <td className={`px-3 py-2.5 text-right font-semibold ${tone}`}>
                    {pct === null || pct === 0 ? (v === 0 ? "0%" : `${v > 0 ? "+" : "−"}<1%`) : `${pct > 0 ? "+" : "−"}${Math.abs(pct)}%`}
                  </td>
                  <td className="px-3 py-2.5">
                    <div role="img" aria-label={`Actual is ${Math.round(ratio * 100)}% of standard`} className="relative h-3 rounded-md bg-[#EDEFF3]">
                      <div
                        className={`absolute inset-y-0 left-0 rounded-md ${v > 0.0005 ? "bg-warn-bar" : "bg-accent"}`}
                        style={{ width: `${Math.min(100, ratio * 80)}%` }}
                      />
                      <div className="absolute -bottom-[3px] -top-[3px] left-[80%] w-0.5 bg-ink" />
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted">The black tick marks the standard. A bar past it means more was used than planned.</p>
    </>
  );
}
