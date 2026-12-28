"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import type { TimelineEntry } from "@/lib/api";
import type { AuditCheck } from "@/lib/phase2-types";
import { useLoad } from "@/lib/use-load";

const ACTORS = ["all", "worker", "copilot", "system"];

// The server sends UTC without a marker.
const localTime = (value: string) =>
  new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`).toLocaleString();

export default function AuditContent() {
  const { id } = useParams<{ id: string }>();
  const [actor, setActor] = useState("all");
  const [step, setStep] = useState("all");

  const log = useLoad<TimelineEntry[]>(`/task-sessions/${id}/timeline`);
  const check = useLoad<AuditCheck>(`/task-sessions/${id}/audit/verify`);

  const entries = log.data ?? [];
  const steps = [...new Set(entries.flatMap((e) => (e.step_id ? [e.step_id] : [])))];

  // "worker" also matches "worker:1".
  const rows = entries.filter(
    (e) =>
      (actor === "all" || e.actor.split(":")[0] === actor) &&
      (step === "all" || e.step_id === step),
  );

  return (
    <main className="app-page app-page-wide space-y-5">
      <Link href="/reviewer" className="app-backlink tap inline-flex items-center text-brand underline">
        ← Reviewer dashboard
      </Link>

      <p className="app-eyebrow">AUDIT CHAIN · READ ONLY</p>
      <h1 className="text-2xl font-bold">Audit log · Task #{id}</h1>

      {check.data && (
        <p
          role="status"
          className={`card ${check.data.valid ? "bg-ok-soft text-ok" : "bg-danger-soft text-danger"}`}
        >
          {check.data.valid
            ? `✓ Chain verified (${check.data.entries} entries)`
            : `! Chain broken at entry ${check.data.broken_at}`}
        </p>
      )}

      {(log.error || check.error) && (
        <p role="alert" className="card border-danger text-danger">
          {log.error || check.error}
        </p>
      )}

      <div className="flex flex-wrap gap-3">
        <label className="text-sm font-medium">
          Actor
          <select
            className="field"
            value={actor}
            onChange={(e) => setActor(e.target.value)}
          >
            {ACTORS.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>

        <label className="text-sm font-medium">
          Step
          <select
            className="field"
            value={step}
            onChange={(e) => setStep(e.target.value)}
          >
            {["all", ...steps].map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
      </div>

      <div className="card overflow-x-auto !p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border text-muted">
            <tr>
              {["#", "Time", "Actor", "Step", "Action", "Details", "Hash"].map(
                (head) => (
                  <th key={head} className="p-3">
                    {head}
                  </th>
                ),
              )}
            </tr>
          </thead>

          <tbody>
            {rows.map((entry) => (
              <tr
                key={entry.id}
                className="border-b border-border last:border-0"
              >
                <td className="p-3">{entry.id}</td>
                <td className="p-3 whitespace-nowrap">
                  {localTime(entry.created_at)}
                </td>
                <td className="p-3">{entry.actor}</td>
                <td className="p-3">{entry.step_id ?? "—"}</td>
                <td className="p-3">{entry.event_type}</td>
                <td className="p-3">{entry.description}</td>
                <td className="p-3 font-mono" title={entry.entry_hash}>
                  {entry.entry_hash.slice(0, 10)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {!log.loading && rows.length === 0 && (
        <p className="text-muted">No entries match.</p>
      )}
    </main>
  );
}
