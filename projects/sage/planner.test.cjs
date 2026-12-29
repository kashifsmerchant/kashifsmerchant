'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const P = require('./planner.js');
const input = {turf:'warm', start:'2028-04-10', frost:'2028-10-24', interval:21};
const now = new Date('2027-08-01T12:34:56Z');
const byId = (plan,id) => plan.reminders.find(x=>x.id===id).date;

test('the sample chooses this April or the next one', () => {
  assert.equal(P.sample(new Date(2028,3,10,23)).start,'2028-04-10');
  assert.equal(P.sample(new Date(2028,3,11)).start,'2029-04-10');
});
test('calendar math spans leap days, clock changes and New Year', () => {
  assert.equal(P.plus('2028-02-28',1),'2028-02-29');
  assert.equal(P.plus('2028-02-28',2),'2028-03-01');
  assert.equal(P.plus('2028-03-11',2),'2028-03-13');
  assert.equal(P.plus('2029-01-01',-1),'2028-12-31');
  assert.equal(P.plus('2028-11-04',1),'2028-11-05');
});
test('invalid dates, missing anchors and unsupported settings are rejected', () => {
  for (const changes of [{start:''},{start:'2027-02-29'},{frost:'2028-11-31'},
    {frost:input.start},{frost:'2028-04-01'},{frost:'2029-05-01'},{start:'1999-02-05'},
    {frost:'2028-05-10'},{interval:0},{interval:'14'},{interval:-2},{turf:'annual'}]) {
    assert.throws(()=>P.plan({...input,...changes}));
  }
  assert.throws(()=>P.plus(input.start,.5));
});
test('warm and cool schedules follow their own anchors', () => {
  const warm = P.plan(input), cool = P.plan({...input,turf:'cool'});
  assert.equal(byId(warm,'growth'),'2028-04-24');
  assert.equal(byId(cool,'growth'),'2028-04-17');
  assert.equal(byId(warm,'soil'),'2028-06-09');
  assert.equal(byId(cool,'soil'),'2028-08-10');
  assert.equal(byId(warm,'compare'),'2028-05-22');
  assert.equal(byId(cool,'compare'),'2028-09-12');
  assert.equal(byId(warm,'close'),'2028-10-17');
  assert.deepEqual(warm,P.plan(input));
});
test('all plans stay inside the season and leave the last week free for review', () => {
  for (const turf of ['warm','cool']) for (const interval of [14,21,28]) {
    for (const days of [90,91,119,194,197,365]) {
      const start='2027-11-02', frost=P.plus(start,days);
      const {reminders:r} = P.plan({start,frost,interval,turf});
      assert.equal(r[0].date,start);
      assert.equal(r[r.length-1].date,P.plus(frost,-7));
      assert.equal(new Set(r.map(x=>x.id)).size,r.length);
      assert.ok(r.every((x,i)=>!i || x.date>=r[i-1].date));
      const checks=r.filter(e=>e.id.startsWith('moisture-'));
      assert.equal(checks.length,Math.floor((days-8)/interval));
      checks.forEach(({date},i)=>assert.equal(date,P.plus(start,(i+1)*interval)));
    }
  }
});
test('a proposed later green-up has a reproducible, inspectable difference', () => {
  const s=P.session(input);
  const diff=s.preview({...input,start:P.plus(input.start,14)});
  assert.equal(diff.filter(x=>x.kind==='moved').length,12);
  assert.equal(diff.filter(x=>x.kind==='removed').length,1);
  assert.equal(diff.find(x=>x.kind==='removed').previous.id,'moisture-9');
  assert.equal(s.current.reminders.length,14);
  assert.equal(s.proposed.reminders.length,13);
});
test('discard and failed previews keep the confirmed calendar intact', () => {
  const s=P.session(input), initial=s.calendar(now);
  s.preview({...input,interval:14});
  assert.equal(s.calendar(now),initial);
  s.discard();
  assert.throws(()=>s.confirm());
  assert.equal(s.calendar(now),initial);
  s.preview({...input,interval:28});
  assert.throws(()=>s.preview({...input,interval:0}));
  assert.throws(()=>s.confirm());
  assert.equal(s.calendar(now),initial);
});
test('approval changes the export and undo restores the prior revision', () => {
  const s=P.session(input), initial=s.calendar(now);
  s.preview({...input,turf:'cool'});
  s.confirm();
  assert.equal(s.proposed,null);
  assert.equal(s.current.spec.turf,'cool');
  assert.notEqual(s.calendar(now),initial);
  s.undo();
  assert.equal(s.calendar(now),initial);
  assert.throws(()=>s.undo());
});
test('calendar entries have unique stable IDs, UTC stamps and exclusive day ends', () => {
  const s=P.session({...input,start:'2028-10-29',frost:'2029-04-09'});
  const file=s.calendar(now), events=s.current.reminders;
  assert.ok(file.endsWith('END:VCALENDAR\r\n'));
  assert.ok(file.split('\r\n').every(line=>Buffer.byteLength(line,'utf8')<=75));
  const unfolded=file.replaceAll('\r\n ','');
  const parts=unfolded.split('BEGIN:VEVENT\r\n').slice(1);
  assert.equal(parts.length,events.length);
  const ids=new Set();
  for (const [i,part] of parts.entries()) {
    ids.add(part.match(/^UID:(.+)\r\n/)[1]);
    assert.ok(part.includes('DTSTAMP:20270801T123456Z\r\n'));
    assert.ok(part.includes('DTSTART;VALUE=DATE:'+events[i].date.replaceAll('-','')+'\r\n'));
    assert.ok(part.includes('DTEND;VALUE=DATE:'+P.plus(events[i].date,1).replaceAll('-','')+'\r\n'));
    assert.ok(part.includes('SUMMARY:Sage · '+events[i].title));
    assert.ok(part.includes('END:VEVENT\r\n'));
  }
  assert.equal(ids.size,events.length);
  assert.equal(s.calendar(now),file);
});
