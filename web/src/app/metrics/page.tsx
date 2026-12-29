// "use client";

// import Link from "next/link";
// import { useLoad } from "@/lib/use-load";

// type Live = {
//   total_calls: number;
//   p95_ms: number;
//   total_cost_usd: number;
//   kinds: { kind: string; count: number; avg_ms: number }[];
// };

// const NAMES: Record<string, string> = { api: "API requests", stt: "Speech to text", ocr: "Text reading", llm: "Language model" };

// // From docs/extraction_eval.md. Update these when you run the evaluation again.
// const EXTRACTION = [
//   ["Text", "67%", "67%", "0", "67%", "67%", "0"],
//   ["Number", "100%", "100%", "0", "50%", "50%", "1"],
// ];

// export default function MetricsPage() {
//   const live = useLoad<Live>("/public/metrics");
//   const data = live.data;

//   return (
//     <main className="mx-auto max-w-4xl space-y-6 px-4 py-6">
//       <Link href="/" className="tap inline-flex items-center text-brand underline">
//         ← Home
//       </Link>
//       <h1 className="text-2xl font-bold">Project metrics</h1>

//       <section className="space-y-3">
//         <h2 className="text-lg font-semibold">Live usage on this server</h2>
//         {live.loading && <p className="text-muted">Loading…</p>}
//         {live.error && <p role="alert" className="card text-danger">{live.error}</p>}
//         {data && (
//           <>
//             <dl className="grid gap-3 sm:grid-cols-3">
//               {[
//                 ["Recorded calls", data.total_calls],
//                 ["95th percentile time", `${Math.round(data.p95_ms)} ms`],
//                 ["Estimated cost", `$${data.total_cost_usd.toFixed(4)}`],
//               ].map(([label, value]) => (
//                 <div key={label} className="card">
//                   <dt className="text-sm text-muted">{label}</dt>
//                   <dd className="font-mono text-2xl text-accent">{value}</dd>
//                 </div>
//               ))}
//             </dl>
//             <ul className="card space-y-1">
//               {data.kinds.map((item) => (
//                 <li key={item.kind} className="flex justify-between gap-3">
//                   <span>{NAMES[item.kind] ?? item.kind}</span>
//                   <span className="font-mono text-muted">
//                     {item.count} calls · {item.avg_ms} ms average
//                   </span>
//                 </li>
//               ))}
//               {data.kinds.length === 0 && <li className="text-muted">Nothing recorded yet.</li>}
//             </ul>
//           </>
//         )}
//       </section>

//       <section className="space-y-3">
//         <h2 className="text-lg font-semibold">Field extraction accuracy</h2>
//         <p className="text-sm text-muted">Evaluation of 26 Dec 2026 on only 2 runs, so treat it as an early result.</p>
//         <div className="card overflow-x-auto">
//           <table className="w-full text-left text-sm">
//             <thead className="text-muted">
//               <tr>
//                 {["Field", "Precision", "Recall", "Invented", "LLM-only precision", "LLM-only recall", "LLM-only invented"].map((head) => (
//                   <th key={head} className="p-2">{head}</th>
//                 ))}
//               </tr>
//             </thead>
//             <tbody>
//               {EXTRACTION.map((row) => (
//                 <tr key={row[0]} className="border-t border-border">
//                   {row.map((cell, i) => (
//                     <td key={i} className="p-2 font-mono">{cell}</td>
//                   ))}
//                 </tr>
//               ))}
//             </tbody>
//           </table>
//         </div>
//       </section>
//     </main>
//   );
// }
import Link from "next/link";

export default function MetricsPage() {
  return (
    <main className="mx-auto flex min-h-[70dvh] max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
      <span aria-hidden className="text-5xl">📊</span>
      <h1 className="text-2xl font-bold">Metrics are coming soon</h1>
      <p className="text-muted">
        We are testing speech accuracy, field extraction, response time and cost. Results will appear here
        once they are measured.
      </p>
      <Link href="/" className="btn btn-primary">
        ← Back to home
      </Link>
    </main>
  );
}