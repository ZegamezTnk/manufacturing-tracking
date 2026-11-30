"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api, ApiError, CANCEL_REASONS, type CancelReason, type Order, type StandardRow } from "@/lib/api";

/** Cancel an Order for good. An Order In Progress also records what it already used. */
export function CancelOrderDialog({ order, onClose }: { order: Order; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const inProgress = order.step_status === "In Progress";
  const detail = useQuery({
    queryKey: ["order", order.id],
    queryFn: () => api.order(order.id),
    enabled: inProgress,
  });

  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);

  const where = order.current_step
    ? `${order.step_status ?? order.status} at ${order.current_step.name}`
    : order.status;

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      role="alertdialog"
      aria-labelledby="cancel-title"
      aria-describedby="cancel-desc"
      className="w-[min(600px,calc(100vw-32px))] rounded-2xl p-0 text-sm text-ink shadow-2xl backdrop:bg-ink/45"
    >
      <div className="flex items-start gap-3.5 border-b border-line px-6 pb-4 pt-6">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#FDECEA] text-[#A1281C]">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <circle cx="12" cy="12" r="9" />
            <path d="M5.6 5.6l12.8 12.8" />
          </svg>
        </div>
        <div className="flex flex-col gap-1.5">
          <h2 id="cancel-title" className="text-xl font-bold">
            Cancel <span className="font-mono font-medium">{order.code}</span>?
          </h2>
          <p className="text-muted">
            {order.product.name} · {order.quantity} unit{order.quantity === 1 ? "" : "s"} · {where}
          </p>
          <p id="cancel-desc" className="leading-relaxed text-body">
            The Order leaves the line and becomes Cancelled. This can&apos;t be undone.
          </p>
        </div>
      </div>

      {inProgress && detail.isPending && <p className="px-6 py-6 text-muted">Loading what this Step uses…</p>}
      {inProgress && detail.isError && (
        <p role="alert" className="px-6 py-6 text-warn">
          Could not load this Order.
        </p>
      )}
      {(!inProgress || detail.data) && (
        <CancelForm
          order={order}
          rows={inProgress ? (detail.data?.current_step_standard ?? []) : null}
          onDone={() => ref.current?.close()}
        />
      )}
    </dialog>
  );
}

function CancelForm({
  order,
  rows,
  onDone,
}: {
  order: Order;
  /** The running Step's Resources, or null when the Order is not In Progress. */
  rows: StandardRow[] | null;
  onDone: () => void;
}) {
  const queryClient = useQueryClient();
  const [reason, setReason] = useState<CancelReason | "">("");
  const [note, setNote] = useState("");
  const [used, setUsed] = useState<Record<number, string>>({});

  const cancel = useMutation({
    mutationFn: () =>
      api.cancelOrder(order.id, {
        reason: reason as CancelReason,
        note,
        ...(rows ? { actuals: rows.map((r) => ({ resource: r.resource.id, quantity: used[r.resource.id] })) } : {}),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["board"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["order", order.id] });
      onDone();
    },
  });

  const usedValid = !rows || rows.every((r) => isQuantity(used[r.resource.id]));
  const ready = reason !== "" && usedValid && !cancel.isPending;
  const step = order.current_step?.name;
  const materials = rows?.filter((r) => r.resource.type === "Material") ?? [];

  const effects = rows
    ? [
        `Frees one slot of ${step} capacity.`,
        ...materials.map((r) => {
          const u = used[r.resource.id];
          return isQuantity(u)
            ? `${trim(u)} ${r.resource.unit} ${r.resource.name} is deducted from On Hand; the rest of its reservation is released.`
            : `${r.resource.name}: what was used is deducted from On Hand; the rest of its reservation is released.`;
        }),
        "Machine and Labour hours are recorded as Actual Consumption for the Step.",
        'An Order Event "Cancelled" is added with the reason.',
      ]
    : [
        step ? `The Order is removed from the ${step} queue.` : "The Order never reaches the line.",
        "Nothing was reserved or used, so stock does not change.",
        'An Order Event "Cancelled" is added with the reason.',
      ];

  const error =
    cancel.error instanceof ApiError
      ? cancel.error.status === 400
        ? "Check the form: a reason is required and every used quantity must be 0 or more."
        : cancel.error.message
      : cancel.error
        ? "Could not cancel the Order."
        : null;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (ready) cancel.mutate();
      }}
    >
      <div className="flex flex-col gap-4 px-6 py-5">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="cancel-reason" className="text-[13px] font-semibold">
            Reason
          </label>
          <select
            id="cancel-reason"
            required
            value={reason}
            onChange={(e) => setReason(e.target.value as CancelReason)}
            className="min-h-11 rounded-lg border border-[#C9CED7] bg-surface px-3"
          >
            <option value="">Choose a reason…</option>
            {CANCEL_REASONS.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="cancel-note" className="text-[13px] font-semibold">
            Note <span className="font-normal text-muted">(optional)</span>
          </label>
          <textarea
            id="cancel-note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            className="rounded-lg border border-[#C9CED7] px-3 py-2"
          />
        </div>

        {rows && rows.length > 0 && (
          <fieldset className="flex flex-col gap-2.5">
            <legend className="mb-2.5 flex flex-col gap-0.5">
              <span className="text-[13px] font-semibold">Used so far at {step}</span>
              <span className="text-[13px] text-muted">
                The Step was running, so enter what was actually used. Anything not used goes back to stock.
              </span>
            </legend>
            <table className="w-full border-collapse overflow-hidden rounded-[10px] border border-line">
              <thead>
                <tr className="bg-canvas text-left text-xs font-semibold text-[#4A5260]">
                  <th scope="col" className="px-3 py-2.5">Resource</th>
                  <th scope="col" className="px-3 py-2.5 text-right">Standard (full Step)</th>
                  <th scope="col" className="px-3 py-2.5">Used so far</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => {
                  const id = `used-${r.resource.id}`;
                  return (
                    <tr key={r.resource.id} className="border-t border-line">
                      <td className="px-3 py-2.5">
                        <label htmlFor={id} className="block font-semibold">
                          {r.resource.name}
                        </label>
                        <span className="text-xs text-muted">{r.resource.type}</span>
                      </td>
                      <td className="px-3 py-2.5 text-right text-body">
                        {trim(r.quantity)} {r.resource.unit}
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex items-center gap-1.5">
                          <input
                            id={id}
                            type="number"
                            inputMode="decimal"
                            min={0}
                            step="any"
                            required
                            value={used[r.resource.id] ?? ""}
                            onChange={(e) => setUsed((u) => ({ ...u, [r.resource.id]: e.target.value }))}
                            className="min-h-10 w-full min-w-0 rounded-lg border border-[#C9CED7] px-2.5"
                          />
                          <span className="text-xs text-muted">{r.resource.unit}</span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </fieldset>
        )}

        <div className="flex flex-col gap-2 rounded-[10px] bg-canvas p-3.5">
          <span className="text-xs font-bold uppercase tracking-wider text-[#4A5260]">What happens</span>
          <ul className="flex list-disc flex-col gap-1 pl-[18px] leading-relaxed text-body">
            {effects.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </div>

        {error && (
          <p role="alert" className="rounded-lg bg-warn-soft px-3 py-2.5 text-[13px] text-warn">
            {error}
          </p>
        )}
      </div>

      <div className="flex flex-wrap justify-end gap-2.5 border-t border-line px-6 pb-6 pt-4">
        <button type="button" onClick={onDone} className="min-h-11 rounded-[10px] border border-[#C9CED7] px-4 font-semibold">
          Keep order
        </button>
        <button
          type="submit"
          disabled={!ready}
          className="min-h-11 rounded-[10px] bg-[#B42318] px-[18px] font-semibold text-white disabled:bg-[#F1F2F5] disabled:text-[#6B7380]"
        >
          {cancel.isPending ? "Cancelling…" : "Cancel order"}
        </button>
      </div>
    </form>
  );
}

function isQuantity(value: string | undefined): boolean {
  return value !== undefined && value.trim() !== "" && Number.isFinite(Number(value)) && Number(value) >= 0;
}

function trim(value: string): string {
  return value.includes(".") ? value.replace(/0+$/, "").replace(/\.$/, "") : value;
}
