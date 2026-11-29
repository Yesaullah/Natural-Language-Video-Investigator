import { describe, expect, it } from "vitest";

import { repeatedRanks } from "@/lib/overlap";

const span = (rank: number, start_s: number, end_s: number) => ({ rank, start_s, end_s });

describe("repeatedRanks", () => {
  it("marks a window nested inside a higher result, in either direction", () => {
    expect(repeatedRanks([span(1, 10, 40), span(2, 12, 18), span(3, 0, 60)])).toEqual([null, 1, 1]);
  });

  it("needs more than 80% of the shorter window", () => {
    expect(repeatedRanks([span(1, 0, 10), span(2, 2, 12)])).toEqual([null, null]);
    expect(repeatedRanks([span(1, 0, 10), span(2, 1.9, 11.9)])).toEqual([null, 1]);
    expect(repeatedRanks([span(1, 0, 10), span(2, 20, 30)])).toEqual([null, null]);
  });

  it("compares only with results that are not themselves repeats", () => {
    // #3 nearly repeats #2, but #2 is a repeat of #1 and #3 does not repeat #1.
    expect(repeatedRanks([span(1, 0, 10), span(2, 1, 21), span(3, 10, 21)])).toEqual([null, 1, null]);
  });
});
