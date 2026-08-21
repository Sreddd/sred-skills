import assert from "node:assert/strict";
import test from "node:test";

import { retainedSamples } from "../../src/resample.js";

test("keeps every sample when there is no reduction", () => {
  assert.equal(retainedSamples(1000, 3), 3000);
});

test("applies a percentage reduction", () => {
  assert.equal(retainedSamples(1000, 2, 25), 1500);
});

test("never returns a negative count", () => {
  // Fails at HEAD: retainedSamples returns -1000.
  assert.equal(retainedSamples(1000, 2, 150), 0);
});
