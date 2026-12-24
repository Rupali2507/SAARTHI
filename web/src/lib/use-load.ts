import { useEffect, useState } from "react";
import { api } from "./api";

type LoadState<T> = { data?: T; error?: string; loading: boolean };

/** Load JSON from the API. Call reload() to fetch again. Pass null to skip. */
export function useLoad<T>(path: string | null) {
  const [state, setState] = useState<LoadState<T>>({ loading: path !== null });
  const [round, setRound] = useState(0);

  useEffect(() => {
    if (path === null) return;
    let cancelled = false;
    api
      .get<T>(path)
      .then((data) => {
        if (!cancelled) setState({ data, loading: false });
      })
      .catch((error: Error) => {
        if (!cancelled) setState({ error: error.message, loading: false });
      });
    return () => {
      cancelled = true;
    };
  }, [path, round]);

  const reload = () => {
    setState((old) => ({ ...old, loading: true }));
    setRound((n) => n + 1);
  };

  return { ...state, reload };
}