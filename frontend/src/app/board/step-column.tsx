"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { api, ApiError, type BoardStep, type Order, type QueuedCard } from "@/lib/api";
import { elapsed, formatDate } from "@/lib/format";

import { CancelOrderDialog } from "@/components/cancel-order-dialog";
import { CardMenu } from "@/components/card-menu";

import { CompleteStepDialog } from "@/components/complete-step-dialog";

export function StepColumn({ step }: { step: BoardStep }) {
  const used = step.in_progress_count;
  const full = used >= step.capacity;
  const pct = Math.min(100, Math.round((used / step.capacity) * 100));

  return (
    <li className="flex flex-col gap-3 rounded-[14px] bg-lane p-3">
      <div className="flex flex-col gap-2 px-1 pt-1">
        <div className="flex items-baseline justify-between gap-2">
          <h2 className="text-[15px] font-bold">
            <span className="font-semibold text-muted">{step.position}.</span> {step.name}
          </h2>
          <span className={`shrink-0 text-xs font-semibold ${full ? "text-warn" : "text-[#4A5260]"}`}>
            {used} / {step.capacity} capacity
          </span>
        </div>
        <div
          role="img"
          aria-label={`${used} of ${step.capacity} capacity in use`}
          className="h-1.5 overflow-hidden rounded bg-[#D9DDE4]"
        >
          <div className={`h-1.5 rounded ${full ? "bg-warn-bar" : "bg-accent"}`} style={{ width: `${pct}%` }} />
        </div>
      </div>

      <Lane title="In Progress" count={step.in_progress.length} tone="text-accent-strong" empty="Nothing running">
        {step.in_progress.map((order) => (
          <RunningCard key={order.id} order={order} />
        ))}
      </Lane>
      <Lane title="Queued" count={step.queued.length} tone="text-[#4A5260]" empty="Queue is empty">
        {step.queued.map((order) => (
          <QueuedCardView key={order.id} order={order} />
        ))}
      </Lane>
    </li>
  );
}

function Lane({
  title,
  count,
  tone,
  empty,
  children,
}: {
  title: string;
  count: number;
  tone: string;
  empty: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2">
      <span className={`px-1 text-[11px] font-bold uppercase tracking-wider ${tone}`}>
        {title} · {count}
      </span>
      {count === 0 ? (
        <p className="rounded-[10px] border border-dashed border-[#C9CED7] p-3.5 text-center text-[13px] text-muted">
          {empty}
        </p>
      ) : (
        <ul className="flex flex-col gap-2">{children}</ul>
      )}
    </div>
  );
}

function CardHeader({ order }: { order: Order }) {
  const units = `${order.quantity} unit${order.quantity === 1 ? "" : "s"}`;
  const due = order.due_date ? `Due ${formatDate(order.due_date)}` : "No due date";
  return (
    <>
      <div className="flex items-center justify-between gap-2">
        <Link href={`/orders/${order.id}`} className="font-mono text-[13px] font-medium text-ink hover:text-accent hover:underline">
          {order.code}
        </Link>
        <div className="flex gap-1.5">
          {order.status === "On Hold" && (
            <span className="rounded-full bg-hold-soft px-2 py-0.5 text-[11px] font-bold text-hold">On Hold</span>
          )}
          {order.overdue && (
            <span className="rounded-full bg-warn-soft px-2 py-0.5 text-[11px] font-bold text-warn">Overdue</span>
          )}
        </div>
      </div>
      <div className="flex flex-col gap-0.5">
        <span className="font-semibold">{order.product.name}</span>
        <span className="text-xs text-muted">
          {units} · {due}
        </span>
      </div>
    </>
  );
}

function RunningCard({ order }: { order: Order }) {
  const [completing, setCompleting] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  return (
    <li className="flex flex-col gap-2.5 rounded-[10px] border border-[#D5DEF0] bg-surface p-3 shadow-sm">
      <CardHeader order={order} />
      <div className="flex items-center gap-1.5 text-xs text-accent-strong">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" />
        </svg>
        Running {elapsed(order.status_changed_at)}
      </div>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => setCompleting(true)}
          className="min-h-10 flex-1 rounded-lg bg-accent text-[13px] font-semibold text-white"
        >
          Complete step
        </button>
        <CardMenu
          label={`More actions for ${order.code}`}
          items={[
            { label: "Put on hold", hint: "Only a Queued Order can be held", disabled: true, tone: "hold" },
            { label: "Cancel order…", onSelect: () => setCancelling(true), tone: "danger" },
          ]}
        />
      </div>
      {completing && <CompleteStepDialog order={order} onClose={() => setCompleting(false)} />}
      {cancelling && <CancelOrderDialog order={order} onClose={() => setCancelling(false)} />}
    </li>
  );
}

function useOrderCommand(order: Order, run: (id: number) => Promise<unknown>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => run(order.id),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["board"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["order", order.id] });
      queryClient.invalidateQueries({ queryKey: ["summary"] });
    },
  });
}

function QueuedCardView({ order }: { order: QueuedCard }) {
  const start = useOrderCommand(order, api.startOrder);
  const hold = useOrderCommand(order, api.holdOrder);
  const resume = useOrderCommand(order, api.resumeOrder);
  const [cancelling, setCancelling] = useState(false);

  const held = order.status === "On Hold";
  const busy = start.isPending || hold.isPending || resume.isPending;
  const failed = start.error ?? hold.error ?? resume.error;

  // A refused command (e.g. someone took the slot first) explains itself until the next refresh.
  const reason =
    (held ? null : order.blocked_reason?.detail) ??
    (failed instanceof ApiError ? failed.message : failed ? "That did not work. Try again." : null);

  return (
    <li className={`flex flex-col gap-2.5 rounded-[10px] border bg-surface p-3 ${held ? "border-[#D9D3F2]" : "border-line"}`}>
      <CardHeader order={order} />
      {reason && (
        <p role="status" className="flex items-start gap-2 rounded-lg bg-[#FFF4E8] px-2.5 py-2 text-xs leading-snug text-[#8A3A06]">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true" className="mt-px shrink-0">
            <path d="M12 9v4M12 17h.01M10.3 3.9L2 18a2 2 0 001.7 3h16.6a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z" />
          </svg>
          <span>{reason}</span>
        </p>
      )}
      <div className="flex gap-2">
        {held ? (
          <button
            type="button"
            onClick={() => resume.mutate()}
            disabled={busy}
            className="min-h-10 flex-1 rounded-lg border border-hold bg-surface text-[13px] font-semibold text-hold disabled:opacity-50"
          >
            {resume.isPending ? "Resuming…" : "Resume"}
          </button>
        ) : (
          <button
            type="button"
            onClick={() => start.mutate()}
            disabled={!order.can_start || busy}
            className="min-h-10 flex-1 rounded-lg border border-accent bg-surface text-[13px] font-semibold text-accent disabled:border-line disabled:bg-[#F1F2F5] disabled:text-[#6B7380]"
          >
            {start.isPending ? "Starting…" : "Start"}
          </button>
        )}
        <CardMenu
          label={`More actions for ${order.code}`}
          items={[
            held
              ? { label: "Resume", onSelect: () => resume.mutate(), disabled: busy, tone: "hold" }
              : { label: "Put on hold", onSelect: () => hold.mutate(), disabled: busy, tone: "hold" },
            { label: "Cancel order…", onSelect: () => setCancelling(true), disabled: busy, tone: "danger" },
          ]}
        />
      </div>
      {cancelling && <CancelOrderDialog order={order} onClose={() => setCancelling(false)} />}
    </li>
  );
}
