"use client";

import { useState } from "react";
import { api, type Worker } from "@/lib/api";
import { updateSettings } from "@/lib/settings";
import { useLoad } from "@/lib/use-load";

/** No login in the prototype: pick who is working, or add yourself. */
export function WorkerPicker() {
  const workers = useLoad<Worker[]>("/workers/");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function addWorker(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const worker = await api.post<Worker>("/workers/", { name: name.trim(), phone: phone.trim() });
      updateSettings({ workerId: worker.id });
    } catch (problem) {
      setError((problem as Error).message);
      setSaving(false);
    }
  }

  const active = workers.data?.filter((worker) => worker.is_active) ?? [];

  return (
    <main className="app-page app-page-narrow space-y-5">
      <p className="app-eyebrow">FIELD WORKSPACE</p>
      <h1 className="text-2xl font-bold">Who is working today?</h1>

      {workers.error && (
        <p role="alert" className="card border-danger text-danger">
          {workers.error}
        </p>
      )}

      {active.length > 0 && (
        <ul className="space-y-2">
          {active.map((worker) => (
            <li key={worker.id}>
              <button
                type="button"
                className="btn w-full justify-start"
                onClick={() => updateSettings({ workerId: worker.id })}
              >
                {worker.name}
                <span className="font-normal text-muted">{worker.phone}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={addWorker} className="card space-y-3">
        <h2 className="font-semibold">New worker</h2>
        <div>
          <label htmlFor="name" className="mb-1 block text-sm font-medium">
            Name
          </label>
          <input id="name" className="field" required value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div>
          <label htmlFor="phone" className="mb-1 block text-sm font-medium">
            Phone number
          </label>
          <input
            id="phone"
            className="field"
            required
            inputMode="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
        </div>
        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}
        <button type="submit" className="btn btn-primary w-full" disabled={saving}>
          Continue
        </button>
      </form>
    </main>
  );
}
