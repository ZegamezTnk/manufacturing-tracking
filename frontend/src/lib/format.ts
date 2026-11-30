const DAY = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" });

/** "Dec 3" from an ISO date (YYYY-MM-DD), read as a calendar date with no time zone shift. */
export function formatDate(isoDate: string): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  return DAY.format(new Date(y, m - 1, d));
}

const STAMP = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

/** "Nov 29, 08:50" from an ISO timestamp, in the viewer's time zone. */
export function formatStamp(isoDateTime: string): string {
  return STAMP.format(new Date(isoDateTime));
}

/** "0.450" → "0.45", "2.000" → "2". */
export function trimNumber(value: string): string {
  return value.includes(".") ? value.replace(/0+$/, "").replace(/\.$/, "") : value;
}

/** "40m", "2h 05m", "1d 3h": how long since an ISO timestamp. */
export function elapsed(isoDateTime: string, now: number = Date.now()): string {
  const minutes = Math.max(0, Math.floor((now - new Date(isoDateTime).getTime()) / 60_000));
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ${String(minutes % 60).padStart(2, "0")}m`;
  return `${Math.floor(hours / 24)}d ${hours % 24}h`;
}

/** "just now", "12m ago", "3h ago", "2d ago". */
export function timeAgo(isoDateTime: string, now: number = Date.now()): string {
  const minutes = Math.max(0, Math.floor((now - new Date(isoDateTime).getTime()) / 60_000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}
