"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api, type Product } from "@/lib/api";

import { StepColumn } from "./board/step-column";
import { SummaryTiles } from "./board/summary-tiles";

export default function ProductionBoardPage() {
  const products = useQuery({ queryKey: ["products"], queryFn: api.products });
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const list = products.data ?? [];
  const selected = list.find((p) => p.id === selectedId) ?? list[0];

  const board = useQuery({
    queryKey: ["board", selected?.id],
    queryFn: () => api.board(selected!.id),
    enabled: Boolean(selected),
    refetchInterval: 5_000,
  });

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-[26px] font-bold tracking-tight">Production Board</h1>
          <p className="text-muted">What is waiting and what is running at every Step. Updates every 5 seconds.</p>
        </div>
        {list.length > 1 && (
          <ProductSwitch products={list} selectedId={selected?.id} onSelect={setSelectedId} />
        )}
      </header>

      <SummaryTiles />

      {(products.isPending || board.isPending) && !products.isError && list.length > 0 && (
        <p className="text-muted">Loading the board…</p>
      )}
      {products.isPending && <p className="text-muted">Loading Routes…</p>}
      {(products.isError || board.isError) && (
        <p role="alert" className="rounded-lg bg-warn-soft p-4 text-warn">
          Could not load the board. Is the backend running?
        </p>
      )}
      {products.isSuccess && list.length === 0 && (
        <p className="rounded-lg border border-dashed border-line p-6 text-center text-muted">
          No Products yet. Add a Product and its Route in Django Admin.
        </p>
      )}

      {board.data && (
        <section aria-label={`Steps of ${board.data.product.name}`} className="overflow-x-auto pb-2">
          <ol
            className="grid gap-3.5"
            style={{ gridTemplateColumns: `repeat(${board.data.steps.length}, minmax(250px, 1fr))` }}
          >
            {board.data.steps.map((step) => (
              <StepColumn key={step.id} step={step} />
            ))}
          </ol>
        </section>
      )}
    </>
  );
}

function ProductSwitch({
  products,
  selectedId,
  onSelect,
}: {
  products: Product[];
  selectedId: number | undefined;
  onSelect: (id: number) => void;
}) {
  return (
    <div role="group" aria-label="Route" className="flex gap-1 rounded-[10px] bg-[#EDEFF3] p-1">
      {products.map((p) => {
        const active = p.id === selectedId;
        return (
          <button
            key={p.id}
            type="button"
            aria-pressed={active}
            onClick={() => onSelect(p.id)}
            className={`min-h-9 rounded-[7px] px-3.5 ${
              active ? "bg-surface font-semibold text-ink shadow-sm" : "text-body hover:text-ink"
            }`}
          >
            {p.name}
          </button>
        );
      })}
    </div>
  );
}
