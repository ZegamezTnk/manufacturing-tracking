import type { OrderStatus } from "@/lib/api";

const STYLE: Record<OrderStatus, string> = {
  Pending: "bg-[#EDEFF3] text-body",
  "In Production": "bg-accent-soft text-accent-strong",
  "On Hold": "bg-hold-soft text-hold",
  Completed: "bg-done-soft text-done",
  Cancelled: "bg-[#F1F2F5] text-muted",
};

export function StatusBadge({ status }: { status: OrderStatus }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-1 text-xs font-bold ${STYLE[status]}`}>
      {status}
    </span>
  );
}
