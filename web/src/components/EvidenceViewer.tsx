"use client";

import { useState, type PointerEvent } from "react";
import { API_URL, api, friendlyError, type FieldRead } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

export type Item = {
  id: number;
  step_id: string | null;
  type: string;
  capture_method: string;
  source_ref: string | null;
  content?: string | null;
  supersedes_id: number | null;
  created_at: string;
  quality: { passed: boolean; message: string; page_count?: number; bad_pages?: number[] } | null;
};

type Box = { left: number; top: number; width: number; height: number };
type Region = Box & { id: number; page: number; field_id: string | null; ocr_text: string };

/** One photo or document page: drag a box to mark a reading or to blur an area. */
export function EvidenceViewer({
  sessionId,
  item,
  closed,
  onChanged,
  onClose,
}: {
  sessionId: number;
  item: Item;
  closed: boolean;
  onChanged: () => void;
  onClose: () => void;
}) {
  const [page, setPage] = useState(1);
  const [start, setStart] = useState<{ x: number; y: number } | null>(null);
  const [box, setBox] = useState<Box | null>(null);
  const [fieldId, setFieldId] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [confirmBlur, setConfirmBlur] = useState(false);
  const [version, setVersion] = useState(0);

  const base = `/task-sessions/${sessionId}/evidence/${item.id}`;
  const regions = useLoad<Region[]>(`${base}/regions?r=${version}`);
  const fields = useLoad<FieldRead[]>(`/task-sessions/${sessionId}/fields`);
  const pages = item.quality?.page_count ?? 1;
  const readable =
    item.type === "photo" ? !!item.quality?.passed : !item.quality?.bad_pages?.includes(page);
  const canBlur = item.type === "photo" && item.capture_method !== "pack";
  const src = `${API_URL}/evidence/${item.id}/file?${item.type === "photo" ? "display=true" : `page=${page}`}`;

  function point(event: PointerEvent<HTMLDivElement>) {
    const r = event.currentTarget.getBoundingClientRect();
    const clamp = (n: number) => Math.min(1, Math.max(0, n));
    return { x: clamp((event.clientX - r.left) / r.width), y: clamp((event.clientY - r.top) / r.height) };
  }

  function drag(event: PointerEvent<HTMLDivElement>) {
    if (!start) return;
    const p = point(event);
    setBox({
      left: Math.min(start.x, p.x),
      top: Math.min(start.y, p.y),
      width: Math.abs(p.x - start.x),
      height: Math.abs(p.y - start.y),
    });
  }

  const usable = !!box && box.width >= 0.01 && box.height >= 0.01;
  const place = (b: Box) => ({
    left: `${b.left * 100}%`,
    top: `${b.top * 100}%`,
    width: `${b.width * 100}%`,
    height: `${b.height * 100}%`,
  });

  async function act(action: () => Promise<void>) {
    setBusy(true);
    setNote("");
    try {
      await action();
    } catch (problem) {
      setNote(friendlyError(problem));
    }
    setBusy(false);
  }

  const mark = () =>
    act(async () => {
      let warning = "";
      // Text reading is a help only: the box is saved even if it fails.
      await api.post(`${base}/ocr`, {}).catch((problem) => (warning = friendlyError(problem)));
      const region = await api.post<Region>(`${base}/regions`, { ...box, page, field_id: fieldId || null });
      setBox(null);
      setVersion((n) => n + 1);
      setNote(region.ocr_text ? `Read in the box: “${region.ocr_text}”. Please check it.` : warning || "Box saved. No text was read.");
    });

  const blur = () =>
    act(async () => {
      await api.post(`${base}/blur`, { boxes: [box] });
      onChanged();
      onClose();
    });

  return (
    <div className="space-y-2 rounded-lg border border-accent p-2">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-medium">Evidence #{item.id}</p>
        <button type="button" className="btn text-sm" onClick={onClose}>
          Close
        </button>
      </div>

      <div
        className={`relative select-none ${closed ? "" : "cursor-crosshair touch-none"}`}
        onPointerDown={(event) => {
          if (closed) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          setStart(point(event));
          setBox(null);
          setConfirmBlur(false);
        }}
        onPointerMove={drag}
        onPointerUp={() => setStart(null)}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={src} alt={`Evidence ${item.id}, page ${page}`} className="w-full" draggable={false} />
        {regions.data
          ?.filter((r) => r.page === page)
          .map((r) => (
            <span key={r.id} className="pointer-events-none absolute border-2 border-gold" style={place(r)} />
          ))}
        {box && <span className="pointer-events-none absolute border-2 border-accent bg-accent/20" style={place(box)} />}
      </div>

      {pages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <button type="button" className="btn" disabled={page === 1} onClick={() => { setPage(page - 1); setBox(null); }}>
            ←
          </button>
          <span>
            Page {page} of {pages}
          </span>
          <button type="button" className="btn" disabled={page === pages} onClick={() => { setPage(page + 1); setBox(null); }}>
            →
          </button>
        </div>
      )}

      {!closed && !usable && <p className="text-sm text-muted">Drag a box around a reading or an area to hide.</p>}
      {!closed && usable && (
        <div className="space-y-2">
          {readable && (
            <>
              <select className="field" aria-label="Which field is this?" value={fieldId} onChange={(e) => setFieldId(e.target.value)}>
                <option value="">No particular field</option>
                {fields.data?.map((f) => (
                  <option key={f.field_id} value={f.field_id}>
                    {f.label}
                  </option>
                ))}
              </select>
              <button type="button" className="btn btn-primary w-full" disabled={busy} onClick={mark}>
                This is the reading
              </button>
            </>
          )}
          {canBlur && (
            <button type="button" className="btn w-full" disabled={busy} onClick={() => (confirmBlur ? blur() : setConfirmBlur(true))}>
              {confirmBlur ? "Tap again: the unblurred photo is deleted for good" : "Blur this area"}
            </button>
          )}
        </div>
      )}
      {busy && <p role="status">Working…</p>}
      {note && (
        <p role="status" className="rounded-lg bg-info-soft p-3">
          {note}
        </p>
      )}
    </div>
  );
}
