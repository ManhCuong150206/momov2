import assert from "node:assert/strict";
import test from "node:test";
import { parseVnd } from "../src/shared/api.js";

test("accepts integer đồng and grouped Vietnamese amounts", () => {
  assert.equal(parseVnd(" 1.250.000 "), 1250000);
  assert.equal(parseVnd("50000"), 50000);
  assert.equal(parseVnd("1.000.000.000"), 1000000000);
});

test("rejects decimals, malformed values and amounts outside the wallet limit", () => {
  for (const value of ["", "0", "-15", "1.25", "1,000", "1e3", "1.000.000.001"]) {
    assert.equal(parseVnd(value), null, value);
  }
});
