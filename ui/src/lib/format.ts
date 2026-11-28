export function fmtTime(s: number): string {
  const t = Math.max(0, Math.floor(s));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
}
export function fmtDuration(s: number): string {
  return `${Math.round(s * 10) / 10} s`;
}
