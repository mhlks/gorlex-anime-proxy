import { useCallback, useState } from "react";
import { measureBrowserRtt } from "../api/client";

export interface PingEntry {
  rttMs: number | null;
  source: "client" | "proxy" | "pending";
}

export function useClientPing() {
  const [pings, setPings] = useState<Record<string, PingEntry>>({});
  const [isProbing, setIsProbing] = useState(false);

  const probeTargets = useCallback(
    async (
      targets: Array<{
        key: string;
        probeUrl: string;
        fallbackMs?: number | null;
        skipProbe?: boolean;
      }>
    ): Promise<Record<string, number | null>> => {
      setIsProbing(true);

      const pendingMap: Record<string, PingEntry> = {};
      for (const t of targets) {
        pendingMap[t.key] = {
          rttMs: t.fallbackMs ?? null,
          source: "pending",
        };
      }
      setPings((prev) => ({ ...prev, ...pendingMap }));

      const numericResults: Record<string, number | null> = {};

      await Promise.all(
        targets.map(async (t) => {
          if (t.skipProbe) {
            numericResults[t.key] = t.fallbackMs ?? null;
            setPings((prev) => ({
              ...prev,
              [t.key]: { rttMs: t.fallbackMs ?? null, source: "proxy" },
            }));
            return;
          }

          const clientMs = await measureBrowserRtt(t.probeUrl);
          if (clientMs !== null) {
            numericResults[t.key] = clientMs;
            setPings((prev) => ({
              ...prev,
              [t.key]: { rttMs: clientMs, source: "client" },
            }));
          } else {
            numericResults[t.key] = t.fallbackMs ?? null;
            setPings((prev) => ({
              ...prev,
              [t.key]: { rttMs: t.fallbackMs ?? null, source: "proxy" },
            }));
          }
        })
      );

      setIsProbing(false);
      return numericResults;
    },
    []
  );

  return { pings, isProbing, probeTargets };
}
