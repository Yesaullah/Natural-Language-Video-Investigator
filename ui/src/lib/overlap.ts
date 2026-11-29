// LOCAL ADDITION (see LOCAL_CHANGES.md). Display only: ranking and results are not changed.
// Same rule as compact_duplicates in app/variants.py: two time ranges are near-duplicates when
// they overlap by more than 80% of the shorter one.

export const REPEAT_OVERLAP = 0.8;

interface Span { rank: number; start_s: number; end_s: number }

/** For each result, the rank of the higher result it nearly repeats, or null. */
export function repeatedRanks(results: Span[]): (number | null)[] {
  const kept: Span[] = [];
  return results.map((r) => {
    const earlier = kept.find((k) => {
      const overlap = Math.min(r.end_s, k.end_s) - Math.max(r.start_s, k.start_s);
      return overlap > REPEAT_OVERLAP * Math.min(r.end_s - r.start_s, k.end_s - k.start_s);
    });
    if (!earlier) kept.push(r);
    return earlier?.rank ?? null;
  });
}
