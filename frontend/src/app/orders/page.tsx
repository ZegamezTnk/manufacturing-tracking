"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { StatusBadge } from "@/components/status-badge";
import { api, ApiError, ORDER_STATUSES, type Order, type OrderStatus } from "@/lib/api";
import { formatDate, timeAgo } from "@/lib/format";

import { NewOrderForm } from "./new-order-form";

type Filter = "All" | OrderStatus;
const FILTERS: Filter[] = ["All", ...ORDER_STATUSES];

export default function OrdersPage() {
  const [filter, setFilter] = useState<Filter>("All");
  const [formOpen, setFormOpen] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);

  const orders = useQuery({
    queryKey: ["orders", filter],
    queryFn: () => api.orders(filter === "All" ? undefined : filter),
    refetchInterval: 5_000,
  });

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-[26px] font-bold tracking-tight">Orders</h1>
          <p className="text-muted">Every Order and where it is now.</p>
        </div>
        <button
          type="button"
          aria-expanded={formOpen}
          aria-controls="new-order"
          onClick={() => setFormOpen((open) => !open)}
          className="inline-flex min-h-11 items-center gap-2 rounded-[10px] bg-accent px-[18px] font-semibold text-white"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14" />
          </svg>
          New Order
        </button>
      </header>

      {formOpen && (
        <div id="new-order">
          <NewOrderForm
            onCreated={(code, released) =>
              setNotice(released ? `${code} created and released to the first Step.` : `${code} created as Pending.`)
            }
          />
        </div>
      )}

      <p role="status" aria-live="polite" className={notice ? "rounded-lg bg-done-soft px-4 py-3 font-semibold text-done" : "sr-only"}>
        {notice}
      </p>

      <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-2">
        {FILTERS.map((f) => {
          const active = f === filter;
          return (
            <button
              key={f}
              type="button"
              aria-pressed={active}
              onClick={() => setFilter(f)}
              className={`min-h-10 rounded-full border px-3.5 text-[13px] font-semibold ${
                active ? "border-ink bg-ink text-white" : "border-[#D5D9E0] bg-surface text-body hover:border-[#B9BFCA]"
              }`}
            >
              {f} <span className="font-medium opacity-80">{orders.data?.counts[f] ?? ""}</span>
            </button>
          );
        })}
      </div>

      <div className="overflow-x-auto rounded-xl border border-line bg-surface">
        <table className="w-full min-w-[960px] border-collapse">
          <thead>
            <tr className="bg-canvas text-left text-xs font-semibold text-[#4A5260]">
              <th scope="col" className="px-4 py-3">Order</th>
              <th scope="col" className="px-4 py-3">Product</th>
              <th scope="col" className="px-4 py-3 text-right">Qty</th>
              <th scope="col" className="px-4 py-3">Current Step</th>
              <th scope="col" className="px-4 py-3">Order Status</th>
              <th scope="col" className="px-4 py-3">Due</th>
              <th scope="col" className="px-4 py-3">Last event</th>
              <th scope="col" className="px-4 py-3"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {orders.isPending && <MessageRow>Loading Orders…</MessageRow>}
            {orders.isError && <MessageRow>Could not load Orders. Is the backend running?</MessageRow>}
            {orders.data?.orders.length === 0 && (
              <MessageRow>{filter === "All" ? "No Orders yet. Create one above." : `No ${filter} Orders.`}</MessageRow>
            )}
            {orders.data?.orders.map((order) => (
              <OrderRow key={order.id} order={order} onReleased={(code) => setNotice(`${code} released to the first Step.`)} />
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function OrderRow({ order, onReleased }: { order: Order; onReleased: (code: string) => void }) {
  const queryClient = useQueryClient();
  const release = useMutation({
    mutationFn: () => api.releaseOrder(order.id),
    onSuccess: (o) => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      onReleased(o.code);
    },
  });

  const stepTone = order.step_status === "In Progress" ? "text-accent-strong" : "text-[#4A5260]";

  return (
    <tr className="border-t border-line align-top">
      <td className="px-4 py-3">
        <Link href={`/orders/${order.id}`} className="font-mono font-medium text-accent hover:text-accent-strong hover:underline">
          {order.code}
        </Link>
      </td>
      <td className="px-4 py-3">{order.product.name}</td>
      <td className="px-4 py-3 text-right">{order.quantity}</td>
      <td className="px-4 py-3">
        {order.current_step ? (
          <div className="flex flex-col gap-0.5">
            <span>
              {order.current_step.position}. {order.current_step.name}
            </span>
            <span className={`text-xs font-semibold ${stepTone}`}>{order.step_status}</span>
          </div>
        ) : (
          <span className="text-muted">—</span>
        )}
      </td>
      <td className="px-4 py-3">
        <StatusBadge status={order.status} />
      </td>
      <td className={`px-4 py-3 ${order.overdue ? "font-bold text-warn" : ""}`}>
        {order.due_date ? formatDate(order.due_date) : <span className="text-muted">No due date</span>}
        {order.overdue && <span className="block text-xs">Overdue {order.days_overdue}d</span>}
      </td>
      <td className="px-4 py-3 text-[13px] text-muted">
        {order.last_event && `${order.last_event.type} · ${timeAgo(order.last_event.at)}`}
      </td>
      <td className="px-4 py-3 text-right">
        {order.status === "Pending" && (
          <div className="flex flex-col items-end gap-1">
            <button
              type="button"
              onClick={() => release.mutate()}
              disabled={release.isPending}
              className="min-h-9 rounded-lg border border-accent px-3 text-[13px] font-semibold text-accent disabled:opacity-50"
            >
              Release
            </button>
            {release.error && (
              <span role="alert" className="max-w-56 text-xs text-warn">
                {release.error instanceof ApiError ? release.error.message : "Release failed."}
              </span>
            )}
          </div>
        )}
      </td>
    </tr>
  );
}

function MessageRow({ children }: { children: React.ReactNode }) {
  return (
    <tr>
      <td colSpan={8} className="px-4 py-8 text-center text-muted">
        {children}
      </td>
    </tr>
  );
}
