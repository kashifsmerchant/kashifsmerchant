const test = require("node:test"),
  assert = require("node:assert/strict"),
  { compare, turn } = require("./geometry"),
  { vertices, faces } = require("./reference");
test("mesh integrity", () => {
  assert.equal(vertices.length, 468);
  assert.equal(faces.length, 898);
  for (const f of faces) assert.ok(f.every((i) => vertices[i]));
});
test("camera motion cancels at every step", () => {
  for (let i = 1; i <= 100; i++) {
    const c = compare(vertices, 0, i / 100);
    assert.ok(c.raw > 0);
    assert.ok(c.adjusted < 1e-10);
  }
});
test("local movement survives inverse yaw", () => {
  const s = compare(vertices, 1, 1),
    b = compare(vertices, 2, 1);
  assert.ok(s.regions[2] > s.regions[1] && s.regions[2] > s.regions[0]);
  assert.ok(b.regions[0] > b.regions[1] && b.regions[0] > b.regions[2]);
  assert.equal(compare(vertices, 1, 0).adjusted, 0);
});
test("insufficient coverage suppresses the comparison", () => {
  const c = compare(vertices, 3, 1);
  assert.ok(!c.ok && c.count < 422);
  assert.equal(c.adjusted, null);
  assert.deepEqual(c.regions, []);
});
