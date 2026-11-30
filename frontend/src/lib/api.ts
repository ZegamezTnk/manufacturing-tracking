// Types mirror the Django REST API. Names follow GLOSSARY.md.

export type ResourceType = "Material" | "Machine" | "Labour";

export interface Resource {
  id: number;
  name: string;
  type: ResourceType;
  unit: string;
}

export interface StandardConsumption {
  resource: Resource;
  quantity_per_unit: string;
}

export interface Step {
  id: number;
  position: number;
  name: string;
  capacity: number;
  standard_consumption: StandardConsumption[];
}

export interface Route {
  id: number;
  name: string;
  steps: Step[];
}

export interface Product {
  id: number;
  name: string;
  route: Route;
}

export const ORDER_STATUSES = ["Pending", "In Production", "On Hold", "Completed", "Cancelled"] as const;
export type OrderStatus = (typeof ORDER_STATUSES)[number];
export type StepStatus = "Queued" | "In Progress";

export interface StepRef {
  id: number;
  position: number;
  name: string;
}

export interface OrderEvent {
  id: number;
  type: "Created" | "Released" | "Started" | "Completed" | "Held" | "Resumed" | "Cancelled";
  step: StepRef | null;
  at: string;
  reason: string;
  note: string;
}

export interface Order {
  id: number;
  code: string;
  product: { id: number; name: string };
  quantity: number;
  due_date: string | null;
  status: OrderStatus;
  current_step: StepRef | null;
  step_status: StepStatus | null;
  created_at: string;
  status_changed_at: string;
  overdue: boolean;
  days_overdue: number;
  last_event: OrderEvent | null;
}

export interface OrderList {
  orders: Order[];
  counts: Record<"All" | OrderStatus, number>;
}

export interface StandardRow {
  resource: Resource;
  quantity: string;
}

export interface ConsumptionRow {
  step: StepRef;
  resource: { name: string; type: ResourceType; unit: string };
  standard_quantity: string;
  actual_quantity: string;
  variance: string;
  recorded_at: string;
}

export interface ReservationRow {
  resource: { name: string; unit: string };
  step: StepRef;
  quantity: string;
}

export interface RouteProgress {
  step: StepRef;
  state: "done" | "current" | "cancelled" | "not_reached";
  step_status: StepStatus | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface OrderDetail extends Order {
  events: OrderEvent[];
  reservations: ReservationRow[];
  consumption: ConsumptionRow[];
  current_step_standard: StandardRow[];
  next_step: StepRef | null;
  route_progress: RouteProgress[];
}

export const CANCEL_REASONS = ["Customer request", "Design change", "Quality issue", "Other"] as const;
export type CancelReason = (typeof CANCEL_REASONS)[number];

export interface Actual {
  resource: number;
  quantity: string;
}

export interface Summary {
  counts: Record<OrderStatus, number>;
  overdue: number;
  completed_last_7_days: number;
}

export interface MaterialStock {
  id: number;
  name: string;
  unit: string;
  on_hand: string;
  reserved: string;
  available: string;
  low: boolean;
  blocked_orders: { id: number; code: string }[];
}

export interface ConsumptionTotal {
  resource: { name: string; type: ResourceType; unit: string };
  standard: string;
  actual: string;
  variance: string;
  variance_pct: number | null;
}

export interface ResourcesReport {
  materials: MaterialStock[];
  consumption: { days: number; type: ResourceType | null; rows: ConsumptionTotal[] };
}

export interface Shortage {
  resource: string;
  unit: string;
  needed: string;
  available: string;
}

export interface BlockedReason {
  code: "capacity_full" | "insufficient_material" | string;
  detail: string;
  shortages?: Shortage[];
}

export interface QueuedCard extends Order {
  can_start: boolean;
  blocked_reason: BlockedReason | null;
}

export interface BoardStep {
  id: number;
  position: number;
  name: string;
  capacity: number;
  in_progress_count: number;
  in_progress: Order[];
  queued: QueuedCard[];
}

export interface Board {
  product: { id: number; name: string };
  steps: BoardStep[];
}

export interface NewOrder {
  product: number;
  quantity: number;
  due_date?: string | null;
  release?: boolean;
}

/** A rejected request. `fields` holds per-field messages for a 400; `code` names a broken rule for a 409. */
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code?: string,
    public fields: Record<string, string[]> = {},
  ) {
    super(message);
  }
}

async function request<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: { Accept: "application/json", ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.ok) return res.json() as Promise<T>;

  const data = await res.json().catch(() => ({}));
  if (res.status === 409) throw new ApiError(409, data.detail ?? "Not allowed right now.", data.code);
  if (res.status === 400) throw new ApiError(400, "Please fix the highlighted fields.", undefined, data);
  throw new ApiError(res.status, `Request failed (${res.status}).`);
}

export const api = {
  products: () => request<Product[]>("GET", "/api/products/"),
  orders: (status?: OrderStatus) =>
    request<OrderList>("GET", status ? `/api/orders/?status=${encodeURIComponent(status)}` : "/api/orders/"),
  createOrder: (order: NewOrder) => request<Order>("POST", "/api/orders/", order),
  releaseOrder: (id: number) => request<Order>("POST", `/api/orders/${id}/release/`),
  startOrder: (id: number) => request<Order>("POST", `/api/orders/${id}/start/`),
  cancelOrder: (id: number, body: { reason: CancelReason; note?: string; actuals?: Actual[] }) =>
    request<OrderDetail>("POST", `/api/orders/${id}/cancel/`, body),
  holdOrder: (id: number) => request<OrderDetail>("POST", `/api/orders/${id}/hold/`),
  resumeOrder: (id: number) => request<OrderDetail>("POST", `/api/orders/${id}/resume/`),
  order: (id: number) => request<OrderDetail>("GET", `/api/orders/${id}/`),
  completeOrder: (id: number, actuals: Actual[]) =>
    request<OrderDetail>("POST", `/api/orders/${id}/complete/`, { actuals }),
  summary: () => request<Summary>("GET", "/api/summary/"),
  resources: (days: number, type?: ResourceType) =>
    request<ResourcesReport>("GET", `/api/resources/?days=${days}${type ? `&type=${type}` : ""}`),
  board: (productId: number) => request<Board>("GET", `/api/board/?product=${productId}`),
};
