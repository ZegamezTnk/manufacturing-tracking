"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { CancelOrderDialog } from "@/components/cancel-order-dialog";
import { CompleteStepDialog } from "@/components/complete-step-dialog";
import { StatusBadge } from "@/components/status-badge";
import { api, ApiError, type OrderDetail, type OrderEvent, type RouteProgress } from "@/lib/api";
import { elapsed, formatDate, formatStamp, trimNumber } from "@/lib/format";

export default function OrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const orderId = Number(id);
  const order = useQuery({
    queryKey: ["order", orderId],
    queryFn: () => api.order(orderId),
    enabled: Number.isInteger(orderId),
    refetchInterval: 5_000,
  });

  return (
    <>
      <Link href="/orders" className="inline-flex min-h-8 items-center gap-1.5 self-start font-semibold text-accent hover:text-accent-strong">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M15 18l-6-6 6-6" />
        </svg>
        All Orders
      </Link>

      {order.isPending && <p className="text-muted">Loading the Order…</p>}
      {order.isError && (
        <p role="alert" className="rounded-lg bg-warn-soft p-4 text-warn">
          {order.error instanceof ApiError && order.error.status === 404
            ? "There is no Order with this number."
            : "Could not load this Order. Is the backend running?"}
        </p>
      )}
      {order.data && <Detail order={order.data} />}
    </>
  );
}

function Detail({ order }: { order: OrderDetail }) {
  return (
    <>
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-mono text-[26px] font-medium">{order.code}</h1>
            <StatusBadge status={order.status} />
            {order.overdue && (
              <span className="rounded-full bg-warn-soft px-2.5 py-1 text-xs font-bold text-warn">
                Overdue by {order.days_overdue} day{order.days_overdue === 1 ? "" : "s"}
              </span>
            )}
          </div>
          <p className="text-body">
            {order.product.name} · {order.quantity} unit{order.quantity === 1 ? "" : "s"} ·{" "}
            {order.due_date ? `Due ${formatDate(order.due_date)}` : "No due date"} · Created {formatStamp(order.created_at)}
          </p>
        </div>
        <Actions order={order} />
      </header>

      <Progress steps={order.route_progress} />

      <div className="flex flex-wrap items-start gap-5">
        <Consumption order={order} />
        <Events events={order.events} />
      </div>
    </>
  );
}

function Actions({ order }: { order: OrderDetail }) {
  const queryClient = useQueryClient();
  const [dialog, setDialog] = useState<"complete" | "cancel" | null>(null);
  const command = useMutation({
    mutationFn: (run: (id: number) => Promise<unknown>) => run(order.id),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["order", order.id] });
      queryClient.invalidateQueries({ queryKey: ["board"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
  });

  const queued = order.status === "In Production" && order.step_status === "Queued";
  const running = order.step_status === "In Progress";
  const open = ["Pending", "In Production", "On Hold"].includes(order.status);
  if (!open) return null;

  const secondary = "min-h-11 rounded-[10px] border px-4 font-semibold disabled:opacity-50";
  const primary = "min-h-11 rounded-[10px] bg-accent px-[18px] font-semibold text-white disabled:opacity-50";

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex flex-wrap items-center gap-2.5">
        {order.status === "On Hold" ? (
          <button type="button" disabled={command.isPending} onClick={() => command.mutate(api.resumeOrder)} className={`${secondary} border-hold text-hold`}>
            Resume
          </button>
        ) : (
          order.status !== "Pending" && (
            <button
              type="button"
              disabled={!queued || command.isPending}
              title={queued ? undefined : "Only a Queued Order can be put On Hold"}
              onClick={() => command.mutate(api.holdOrder)}
              className={`${secondary} border-line ${queued ? "text-hold" : "bg-[#F1F2F5] text-[#6B7380]"}`}
            >
              Put on hold
            </button>
          )
        )}
        <button type="button" onClick={() => setDialog("cancel")} className={`${secondary} border-[#E8B4AE] text-[#A1281C]`}>
          Cancel order…
        </button>
        {order.status === "Pending" && (
          <button type="button" disabled={command.isPending} onClick={() => command.mutate(api.releaseOrder)} className={primary}>
            Release
          </button>
        )}
        {queued && (
          <button type="button" disabled={command.isPending} onClick={() => command.mutate(api.startOrder)} className={primary}>
            Start {order.current_step?.name}
          </button>
        )}
        {running && (
          <button type="button" onClick={() => setDialog("complete")} className={primary}>
            Complete {order.current_step?.name}
          </button>
        )}
      </div>
      {command.error && (
        <p role="alert" className="max-w-md text-right text-[13px] text-warn">
          {command.error instanceof ApiError ? command.error.message : "That did not work. Try again."}
        </p>
      )}
      {dialog === "complete" && <CompleteStepDialog order={order} onClose={() => setDialog(null)} />}
      {dialog === "cancel" && <CancelOrderDialog order={order} onClose={() => setDialog(null)} />}
    </div>
  );
}

const PROGRESS_STYLE: Record<RouteProgress["state"], { bar: string; dot: string; note: string }> = {
  done: { bar: "bg-[#1E8A4C]", dot: "bg-done-soft text-done", note: "text-muted" },
  current: { bar: "bg-accent", dot: "bg-accent text-white", note: "text-accent-strong" },
  cancelled: { bar: "bg-[#B42318]", dot: "bg-[#FDECEA] text-[#A1281C]", note: "text-[#A1281C]" },
  not_reached: { bar: "bg-line", dot: "bg-[#EDEFF3] text-[#4A5260]", note: "text-muted" },
};

function Progress({ steps }: { steps: RouteProgress[] }) {
  return (
    <section aria-label="Route progress" className="overflow-x-auto rounded-xl border border-line bg-surface p-5">
      <ol className="grid min-w-[820px] gap-2" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(130px, 1fr))` }}>
        {steps.map((p) => {
          const style = PROGRESS_STYLE[p.state];
          return (
            <li key={p.step.id} className="flex flex-col gap-2">
              <div className={`h-1.5 rounded ${style.bar}`} />
              <div className="flex items-center gap-2">
                <span aria-hidden="true" className={`flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${style.dot}`}>
                  {p.state === "done" ? "✓" : p.state === "cancelled" ? "✕" : p.step.position}
                </span>
                <span className="text-[13px] font-semibold">{p.step.name}</span>
              </div>
              <span className={`pl-[30px] text-xs ${style.note}`}>{progressNote(p)}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function progressNote(p: RouteProgress): string {
  switch (p.state) {
    case "done":
      return p.completed_at ? `Done ${formatStamp(p.completed_at)}` : "Done";
    case "current":
      return p.step_status === "In Progress" && p.started_at
        ? `In Progress · ${elapsed(p.started_at)}`
        : (p.step_status ?? "Current");
    case "cancelled":
      return "Cancelled here";
    default:
      return "Not reached";
  }
}

function Consumption({ order }: { order: OrderDetail }) {
  return (
    <section aria-labelledby="cons-h" className="flex min-w-0 flex-[2_1_560px] flex-col gap-4 rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="cons-h" className="text-base font-bold">
          Resource consumption
        </h2>
        <span className="text-[13px] text-muted">
          Standard × {order.quantity} unit{order.quantity === 1 ? "" : "s"} vs Actual
        </span>
      </div>

      {order.consumption.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-5 text-center text-muted">
          Nothing recorded yet. Consumption is recorded when a Step is completed.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] border-collapse">
            <thead>
              <tr className="border-b border-line text-left text-xs font-semibold text-[#4A5260]">
                <th scope="col" className="px-2.5 py-2">Step</th>
                <th scope="col" className="px-2.5 py-2">Resource</th>
                <th scope="col" className="px-2.5 py-2 text-right">Standard</th>
                <th scope="col" className="px-2.5 py-2 text-right">Actual</th>
                <th scope="col" className="px-2.5 py-2 text-right">Variance</th>
              </tr>
            </thead>
            <tbody>
              {order.consumption.map((c, i) => {
                const firstOfStep = i === 0 || order.consumption[i - 1].step.id !== c.step.id;
                const v = Number(c.variance);
                const tone = v > 0 ? "text-warn" : v < 0 ? "text-done" : "text-[#4A5260]";
                const sign = v > 0 ? "+" : v < 0 ? "−" : "";
                return (
                  <tr key={`${c.step.id}-${c.resource.name}`} className="border-b border-[#EEF0F4]">
                    <td className="px-2.5 py-2 font-semibold">{firstOfStep ? c.step.name : ""}</td>
                    <td className="px-2.5 py-2">
                      {c.resource.name} <span className="text-xs text-muted">· {c.resource.type}</span>
                    </td>
                    <td className="px-2.5 py-2 text-right text-body">
                      {trimNumber(c.standard_quantity)} {c.resource.unit}
                    </td>
                    <td className="px-2.5 py-2 text-right font-semibold">
                      {trimNumber(c.actual_quantity)} {c.resource.unit}
                    </td>
                    <td className={`px-2.5 py-2 text-right font-semibold ${tone}`}>
                      {v === 0 ? "0" : `${sign}${trimNumber(Math.abs(v).toFixed(3))} ${c.resource.unit}`}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {order.reservations.length > 0 && (
        <p className="flex items-start gap-2.5 rounded-[10px] bg-accent-soft p-3 text-[13px] leading-relaxed text-accent-strong">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true" className="mt-0.5 shrink-0">
            <rect x="4" y="10" width="16" height="10" rx="2" />
            <path d="M8 10V7a4 4 0 018 0v3" />
          </svg>
          <span>
            {order.reservations[0].step.name} is In Progress:{" "}
            {order.reservations.map((r) => `${trimNumber(r.quantity)} ${r.resource.unit} ${r.resource.name}`).join(", ")}{" "}
            reserved. Actual Consumption is recorded when the Step is completed.
          </span>
        </p>
      )}
    </section>
  );
}

const EVENT_DOT: Record<OrderEvent["type"], string> = {
  Created: "bg-[#8A93A1]",
  Released: "bg-[#8A93A1]",
  Started: "bg-accent",
  Completed: "bg-[#1E8A4C]",
  Held: "bg-hold",
  Resumed: "bg-hold",
  Cancelled: "bg-[#B42318]",
};

function eventText(e: OrderEvent): string {
  const at = e.step ? ` ${e.step.name}` : "";
  switch (e.type) {
    case "Released":
      return `Released to${at}`;
    case "Started":
    case "Completed":
      return `${e.type}${at}`;
    case "Held":
      return `Put on hold at${at}`;
    case "Resumed":
      return `Resumed at${at}`;
    case "Cancelled":
      return `Cancelled${e.step ? ` at ${e.step.name}` : ""} · ${e.reason}`;
    default:
      return e.type;
  }
}

function Events({ events }: { events: OrderEvent[] }) {
  return (
    <section aria-labelledby="ev-h" className="flex min-w-0 flex-[1_1_320px] flex-col gap-4 rounded-xl border border-line bg-surface p-5">
      <h2 id="ev-h" className="text-base font-bold">
        Order Events
      </h2>
      <ol className="flex flex-col">
        {events.map((e) => (
          <li key={e.id} className="flex gap-3">
            <div className="flex w-3 shrink-0 flex-col items-center">
              <span className={`mt-[5px] h-2.5 w-2.5 rounded-full ${EVENT_DOT[e.type]}`} />
              <span className="w-0.5 flex-1 bg-line" />
            </div>
            <div className="flex flex-col gap-0.5 pb-4">
              <span className="font-semibold">{eventText(e)}</span>
              {e.note && <span className="text-[13px] text-body">“{e.note}”</span>}
              <span className="text-xs text-muted">{formatStamp(e.at)}</span>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
