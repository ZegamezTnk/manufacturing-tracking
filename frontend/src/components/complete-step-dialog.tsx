"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api, ApiError, type Order, type StandardRow } from "@/lib/api";
import { elapsed } from "@/lib/format";

/** Confirm Actual Consumption for the Step an Order is running, prefilled from the standard. */
export function CompleteStepDialog({ order, onClose }: { order: Order; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const detail = useQuery({ queryKey: ["order", order.id], queryFn: () => api.order(order.id) });

  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);

  const step = order.current_step;

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby="complete-title"
      className="w-[min(600px,calc(100vw-32px))] rounded-2xl p-0 text-sm text-ink shadow-2xl backdrop:bg-ink/45"
    >
      <div className="flex flex-col gap-1.5 border-b border-line px-6 pb-4 pt-6">
        <span className="text-xs font-bold uppercase tracking-wider text-accent-strong">
          Step {step?.position} · {step?.name}
        </span>
        <h2 id="complete-title" className="text-xl font-bold">
          Complete step for <span className="font-mono font-medium">{order.code}</span>
        </h2>
        <p className="text-muted">
          {order.product.name} · {order.quantity} unit{order.quantity === 1 ? "" : "s"} · running{" "}
          {elapsed(order.status_changed_at)}
        </p>
      </div>

      {detail.isPending && <p className="px-6 py-8 text-muted">Loading the standard for this Step…</p>}
      {detail.isError && (
        <p role="alert" className="px-6 py-8 text-warn">
          Could not load this Order.
        </p>
      )}
      {detail.data && (
        <CompleteForm
          orderId={order.id}
          rows={detail.data.current_step_standard}
          nextStep={detail.data.next_step?.name ?? null}
          onCancel={() => ref.current?.close()}
        />
      )}
    </dialog>
  );
}

function CompleteForm({
  orderId,
  rows,
  nextStep,
  onCancel,
}: {
  orderId: number;
  rows: StandardRow[];
  nextStep: string | null;
  onCancel: () => void;
}) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState<Record<number, string>>(() =>
    Object.fromEntries(rows.map((r) => [r.resource.id, trim(r.quantity)])),
  );

  const complete = useMutation({
    mutationFn: () =>
      api.completeOrder(
        orderId,
        rows.map((r) => ({ resource: r.resource.id, quantity: values[r.resource.id] })),
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["board"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["order", orderId] });
      onCancel();
    },
  });

  const invalid = rows.some((r) => !isQuantity(values[r.resource.id]));
  const material = rows.filter((r) => r.resource.type === "Material");
  const error =
    complete.error instanceof ApiError
      ? complete.error.status === 400
        ? "Check the quantities: every Resource needs a number of 0 or more."
        : complete.error.message
      : complete.error
        ? "Could not complete the Step."
        : null;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        complete.mutate();
      }}
    >
      <div className="flex flex-col gap-3.5 px-6 py-5">
        <p className="leading-relaxed text-body">
          Confirm the Actual Consumption. Values start at the Standard Consumption × quantity; change any that differ.
        </p>

        {rows.length === 0 ? (
          <p className="rounded-lg bg-canvas p-3 text-muted">This Step uses no Resources.</p>
        ) : (
          <table className="w-full border-collapse overflow-hidden rounded-[10px] border border-line">
            <thead>
              <tr className="bg-canvas text-left text-xs font-semibold text-[#4A5260]">
                <th scope="col" className="px-3 py-2.5">Resource</th>
                <th scope="col" className="px-3 py-2.5 text-right">Standard</th>
                <th scope="col" className="px-3 py-2.5">Actual</th>
                <th scope="col" className="px-3 py-2.5 text-right">Variance</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const id = `actual-${r.resource.id}`;
                const value = values[r.resource.id];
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
                          value={value}
                          aria-invalid={!isQuantity(value)}
                          onChange={(e) => setValues((v) => ({ ...v, [r.resource.id]: e.target.value }))}
                          className="min-h-10 w-full min-w-0 rounded-lg border border-[#C9CED7] px-2.5 aria-[invalid=true]:border-warn"
                        />
                        <span className="text-xs text-muted">{r.resource.unit}</span>
                      </div>
                    </td>
                    <Variance standard={r.quantity} actual={value} unit={r.resource.unit} />
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}

        {material.length > 0 && (
          <p className="flex items-start gap-2.5 rounded-[10px] bg-canvas p-3 text-[13px] leading-relaxed text-body">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true" className="mt-0.5 shrink-0">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 11v5M12 8h.01" />
            </svg>
            <span>
              On confirm, the actual {material.map((r) => r.resource.name).join(", ")} is deducted from On Hand and
              this Step&apos;s reservation is released.
            </span>
          </p>
        )}

        {error && (
          <p role="alert" className="rounded-lg bg-warn-soft px-3 py-2.5 text-[13px] text-warn">
            {error}
          </p>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-6 pb-6 pt-4">
        <span className="text-[13px] text-muted">
          {nextStep ? (
            <>
              Next: Queued at <strong className="text-ink">{nextStep}</strong>
            </>
          ) : (
            <strong className="text-done">Last Step: the Order will be Completed</strong>
          )}
        </span>
        <div className="flex gap-2.5">
          <button
            type="button"
            onClick={onCancel}
            className="min-h-11 rounded-[10px] border border-[#C9CED7] px-4 font-semibold"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={invalid || complete.isPending}
            className="min-h-11 rounded-[10px] bg-accent px-[18px] font-semibold text-white disabled:opacity-50"
          >
            {complete.isPending ? "Completing…" : "Confirm & complete"}
          </button>
        </div>
      </div>
    </form>
  );
}

function Variance({ standard, actual, unit }: { standard: string; actual: string; unit: string }) {
  const std = Number(standard);
  const act = Number(actual);
  if (!isQuantity(actual)) return <td className="px-3 py-2.5 text-right text-muted">—</td>;

  const diff = act - std;
  const zero = Math.abs(diff) < 0.0005;
  const pct = std ? Math.round((diff / std) * 100) : 0;
  const sign = diff > 0 ? "+" : "−";
  const tone = zero ? "text-[#4A5260]" : diff > 0 ? "text-warn" : "text-done";

  return (
    <td className={`px-3 py-2.5 text-right font-semibold ${tone}`}>
      {zero ? "0" : `${sign}${trim(Math.abs(diff).toFixed(3))} ${unit}${std ? ` (${sign}${Math.abs(pct)}%)` : ""}`}
    </td>
  );
}

function isQuantity(value: string | undefined): boolean {
  return value !== undefined && value.trim() !== "" && Number.isFinite(Number(value)) && Number(value) >= 0;
}

/** "0.450" → "0.45", "2.000" → "2". */
function trim(value: string): string {
  return value.includes(".") ? value.replace(/0+$/, "").replace(/\.$/, "") : value;
}
