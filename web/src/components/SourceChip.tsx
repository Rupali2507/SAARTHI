"use client";

import { useState } from "react";
import { API_URL } from "@/lib/api";
import { sourceLabel, type EvidenceRow, type Locator } from "@/lib/phase5";

/** A small chip that opens the exact place a value came from. */
export function SourceChip({
  evidenceId,
  evidence,
  where,
  quote,
}: {
  evidenceId: number;
  evidence?: EvidenceRow;
  where?: Locator;
  quote?: string;
}) {
  const [open, setOpen] = useState(false);

  return (
    <div className={open ? "w-full space-y-2" : ""}>
      <button type="button" className="btn text-sm" aria-expanded={open} onClick={() => setOpen(!open)}>
        {sourceLabel(evidenceId, evidence?.type, where)} {open ? "▲" : "▶"}
      </button>
      {open && (
        <div className="space-y-2 rounded-lg border border-accent p-2">
          {!evidence && <p className="text-muted">This evidence could not be loaded.</p>}
          {evidence?.type === "audio" && <Clip id={evidenceId} start={where?.start_s} end={where?.end_s} />}
          {(evidence?.type === "photo" || evidence?.type === "document") && (
            <Picture evidence={evidence} where={where} />
          )}
          {(quote || evidence?.content) && (
            <p className="text-sm">
              Source says: <mark>{quote || evidence?.content}</mark>
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/** Plays only the part where the value was said. */
function Clip({ id, start, end }: { id: number; start?: number; end?: number }) {
  return (
    <audio
      controls
      autoPlay
      className="w-full"
      src={`${API_URL}/evidence/${id}/file`}
      onLoadedMetadata={(event) => {
        if (start != null) event.currentTarget.currentTime = Math.max(0, start - 0.3);
      }}
      onTimeUpdate={(event) => {
        const player = event.currentTarget;
        // Stop just after the words; pressing play again carries on.
        if (end != null && player.currentTime >= end + 0.3 && player.currentTime < end + 0.8) player.pause();
      }}
    />
  );
}

function Picture({ evidence, where }: { evidence: EvidenceRow; where?: Locator }) {
  const view = evidence.type === "photo" ? "display=true" : `page=${where?.page ?? 1}`;
  const box = where?.box;
  return (
    <div className="relative">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`${API_URL}/evidence/${evidence.id}/file?${view}`} alt={`Evidence ${evidence.id}`} className="w-full" />
      {box && (
        <span
          className="pointer-events-none absolute border-2 border-accent bg-accent/20"
          style={{
            left: `${box[0] * 100}%`,
            top: `${box[1] * 100}%`,
            width: `${box[2] * 100}%`,
            height: `${box[3] * 100}%`,
          }}
        />
      )}
    </div>
  );
}