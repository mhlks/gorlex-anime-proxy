export function normKey(title: string): string {
  return title
    .toLowerCase()
    .replace(/ё/g, "е")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

export function isPopularQuery(q: string): boolean {
  const n = q.trim().toLowerCase();
  return !n || n === "popular" || n === "популярное";
}

export function getHostname(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export function getPingClass(ms: number | null): string {
  if (ms === null) return "ping-bad";
  if (ms < 120) return "ping-good";
  if (ms < 300) return "ping-mid";
  return "ping-bad";
}
