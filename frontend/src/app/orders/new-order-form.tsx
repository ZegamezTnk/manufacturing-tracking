"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, ApiError, type NewOrder } from "@/lib/api";

const INPUT =
  "min-h-11 rounded-lg border border-[#C9CED7] bg-surface px-3 text-ink aria-[invalid=true]:border-warn";

export function NewOrderForm({ onCreated }: { onCreated: (code: string, released: boolean) => void }) {
  const queryClient = useQueryClient();
  const products = useQuery({ queryKey: ["products"], queryFn: api.products });

  const [productId, setProductId] = useState<string>("");
  const [quantity, setQuantity] = useState("1");
  const [dueDate, setDueDate] = useState("");

  const list = products.data ?? [];
  const product = list.find((p) => String(p.id) === productId) ?? list[0];

  const create = useMutation({
    mutationFn: (order: NewOrder) => api.createOrder(order),
    onSuccess: (order, variables) => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      setQuantity("1");
      setDueDate("");
      onCreated(order.code, Boolean(variables.release));
    },
  });

  const fieldErrors = create.error instanceof ApiError ? create.error.fields : {};
  const formError = create.error && !Object.keys(fieldErrors).length ? create.error.message : null;

  function submit(release: boolean) {
    if (!product) return;
    create.mutate({
      product: product.id,
      quantity: Number(quantity),
      due_date: dueDate || null,
      release,
    });
  }

  return (
    <section
      aria-labelledby="new-order-title"
      className="flex flex-col gap-4 rounded-xl border border-[#D5DEF0] bg-surface p-5"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="new-order-title" className="text-base font-bold">
          New Order
        </h2>
        <span className="text-[13px] text-muted">
          Created as Pending. Release it when it should enter the line.
        </span>
      </div>

      <form
        className="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] items-end gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          submit(false);
        }}
      >
        <Field label="Product" htmlFor="f-product" errors={fieldErrors.product}>
          <select
            id="f-product"
            className={INPUT}
            value={product ? String(product.id) : ""}
            onChange={(e) => setProductId(e.target.value)}
            disabled={!list.length}
            aria-invalid={Boolean(fieldErrors.product)}
          >
            {list.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </Field>

        <Field label="Quantity" htmlFor="f-qty" errors={fieldErrors.quantity}>
          <input
            id="f-qty"
            type="number"
            min={1}
            step={1}
            required
            className={INPUT}
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            aria-invalid={Boolean(fieldErrors.quantity)}
          />
        </Field>

        <Field label="Due date" optional htmlFor="f-due" errors={fieldErrors.due_date}>
          <input
            id="f-due"
            type="date"
            className={INPUT}
            value={dueDate}
            onChange={(e) => setDueDate(e.target.value)}
            aria-invalid={Boolean(fieldErrors.due_date)}
          />
        </Field>

        <div className="flex gap-2.5">
          <button
            type="submit"
            disabled={create.isPending || !product}
            className="min-h-11 flex-1 rounded-[10px] border border-accent bg-surface font-semibold text-accent disabled:opacity-50"
          >
            Create
          </button>
          <button
            type="button"
            onClick={() => submit(true)}
            disabled={create.isPending || !product}
            className="min-h-11 flex-[1.4] rounded-[10px] bg-accent font-semibold text-white disabled:opacity-50"
          >
            Create &amp; release
          </button>
        </div>
      </form>

      {formError && (
        <p role="alert" className="text-[13px] text-warn">
          {formError}
        </p>
      )}
      {product && (
        <p className="text-[13px] text-muted">
          Route: {product.route.steps.map((s) => s.name).join(" → ")}
        </p>
      )}
    </section>
  );
}

function Field({
  label,
  htmlFor,
  optional,
  errors,
  children,
}: {
  label: string;
  htmlFor: string;
  optional?: boolean;
  errors?: string[];
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className="text-[13px] font-semibold">
        {label} {optional && <span className="font-normal text-muted">(optional)</span>}
      </label>
      {children}
      {errors?.map((message) => (
        <span key={message} className="text-xs text-warn">
          {message}
        </span>
      ))}
    </div>
  );
}
