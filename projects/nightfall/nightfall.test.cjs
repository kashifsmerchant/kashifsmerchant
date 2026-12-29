const assert = require("node:assert/strict");
const { test } = require("node:test");
const { readFileSync } = require("node:fs");
const { createHash } = require("node:crypto");
const { deflateRawSync } = require("node:zlib");
const { join } = require("node:path");
const vm = require("node:vm");

const html = readFileSync(join(__dirname, "index.html"), "utf8").replaceAll("\r\n","\n");
const scripts = [...html.matchAll(/<script id="(\w+)">([\s\S]*?)<\/script>/g)];
const source = scripts.find(s => s[1] === "data")[2];
const { read, records, parse, sample } = vm.runInNewContext(source+"\nNightfall", {
  TextDecoder, DecompressionStream, Uint8Array, DataView
});
const csv = readFileSync(join(__dirname,"sample.csv"), "utf8");
const main = {day:"2026-06-10", type:"long_sleep", total_sleep_duration:24300};

test("both inline scripts match the document policy", () => {
  assert.equal(scripts.length,2);
  for (const [, ,script] of scripts) {
    const digest = createHash("sha256").update(script).digest("base64");
    assert.ok(html.includes("'sha256-" + digest + "'"));
  }
  assert.ok(html.includes("default-src 'none'"));
});

test("sample stages reconcile with the duration and time in bed", () => {
  const { nights, skipped } = records(sample());
  assert.equal(nights.length,30);
  assert.equal(skipped,0);
  for (const n of nights) {
    assert.equal(n.awake + n.asleep, n.bed);
    assert.equal(n.deep + n.light + n.rem, n.asleep);
    assert.equal(n.phases.length*300,n.bed);
  }
  assert.equal(JSON.stringify(parse(csv).nights), JSON.stringify(nights.slice(-7)));
});

test("semicolon CSV supports a BOM, JSON columns, decimal commas and quoted line breaks", () => {
  const data = '\uFEFFday;type;heart_rate;average_heart_rate;comment;total_sleep_duration\r\n'
    + '2026-04-02;long_sleep;{"items":[50,52]};52,5;"two\nlines";24500\r\n';
  const n = parse(data).nights[0];
  assert.equal(n.heart,52.5);
  assert.equal(n.asleep,24500);
  assert.equal(Object.hasOwn(n,"comment"),false);
});

test("Trends columns map to equivalent measurements, preserving wall-clock times", () => {
  const result = parse('Date,Total Sleep Duration,Total Bedtime ,Bedtime Start,Average Resting Heart Rate,Sleep Efficiency\n'
    + '2024-02-29,24000,28800,2024-02-28T21:35:00-07:00,54,83');
  const n = result.nights[0];
  assert.equal(n.start,21*60+35);
  assert.equal(n.heart,54);
  assert.equal(n.efficiency,83);
  assert.equal(n.bed,28800);
  assert.equal(n.hrv,null);
});

test("V2 single document, list and data envelope all work", () => {
  for (const obj of [main,[main],{data:[main]}]) {
    const n = parse(JSON.stringify(obj)).nights[0];
    assert.equal(n.date,main.day);
    assert.equal(n.asleep,24300);
    assert.equal(n.efficiency,null);
  }
});

test("longest main period per date wins and invalid rows are counted", () => {
  const result = records([
    main, {...main,total_sleep_duration:25200}, {...main,day:"2026-06-01"},
    ...["sleep","late_nap","deleted","rest"].map(type=>({...main,type})),
    {...main,day:"2026-02-29"}, {...main,total_sleep_duration:0}, null
  ]);
  assert.equal(result.skipped,8);
  assert.equal(result.nights.length,2);
  assert.equal(result.nights[0].date,"2026-06-01");
  assert.equal(result.nights[1].asleep,25200);
});

test("invalid or missing measurements remain unavailable", () => {
  const n = records([{...main,time_in_bed:27000,sleep_phase_5_min:"1234",average_hrv:"",average_heart_rate:-5}]).nights[0];
  assert.equal(n.efficiency,90);
  assert.equal(n.phases,"");
  assert.equal(n.hrv,null);
  assert.equal(n.heart,null);
  assert.throws(()=>parse("day;score\n2026-01-01;78"),/period file/);
  assert.throws(()=>parse('{"data":'),/incomplete/);
  assert.throws(()=>parse('day,total_sleep_duration\n2026-01-01,"20000'),/unfinished/);
});

// Minimal, in-memory ZIP fixture with independently computed CRC-32.
function archive(method, damaged=false, name="App Data/sleepmodel.csv") {
  const path = Buffer.from(name);
  const bytes = Buffer.from(csv);
  const compressed = method === 8 ? deflateRawSync(bytes) : bytes;
  let crc = -1;
  for (const b of bytes) {
    crc ^= b;
    for (let i=0;i<8;i++) crc = (crc>>>1) ^ (crc&1 ? 0xedb88320 : 0);
  }
  const header=Buffer.alloc(30), directory=Buffer.alloc(46), footer=Buffer.alloc(22);
  header.writeUInt32LE(0x04034b50);
  header.writeUInt16LE(20,4);
  header.writeUInt16LE(method,8);
  header.writeUInt32LE(damaged ? 0 : ~crc>>>0,14);
  header.writeUInt32LE(compressed.length,18);
  header.writeUInt32LE(bytes.length,22);
  header.writeUInt16LE(path.length,26);
  directory.writeUInt32LE(0x02014b50);
  header.copy(directory,6,4);
  footer.writeUInt32LE(0x06054b50);
  footer.writeUInt16LE(1,8);
  footer.writeUInt16LE(1,10);
  footer.writeUInt32LE(directory.length+path.length,12);
  footer.writeUInt32LE(header.length+path.length+compressed.length,16);
  return new File([header,path,compressed,directory,path,footer],"sample.zip");
}
test("ZIP import supports stored and DEFLATE members", async () => {
  for (const method of [0,8]) assert.equal((await read(archive(method))).nights.length,7);
});
test("bad checksums, metadata copies and unrelated files fail closed", async () => {
  await assert.rejects(read(archive(0,true)),/integrity/);
  await assert.rejects(read(archive(0,false,"__MACOSX/sleepmodel.csv")),/No sleepmodel/);
  await assert.rejects(read(archive(0,false,"App Data/other.csv")),/No sleepmodel/);
});
