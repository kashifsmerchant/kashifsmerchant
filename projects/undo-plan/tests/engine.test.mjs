import test from "node:test";
import assert from "node:assert/strict";
import {createWorkspace,dryRun,recover,recoverAll,setFault,advanceClock,evidence} from "../dist/engine.mjs";
test("clean recovery restores every record, cancels staged message, compensates ledger",()=>{
  const w=createWorkspace("clean"), planned=dryRun(w);
  assert.equal(planned.filter(x=>x.status==="eligible").length,7);
  const before=JSON.stringify(w.records); dryRun(w); assert.equal(JSON.stringify(w.records),before);
  recoverAll(w);
  assert.equal(w.actions.filter(a=>a.status==="verified").length,7);
  assert.equal(w.actions.find(a=>a.type==="unsupported").status,"unsupported");
  assert.equal(w.ledger.entries.reduce((sum,x)=>sum+x.amount,0),0);
  assert.equal(w.messages[0].state,"canceled");
  for(const a of w.actions.filter(x=>x.type==="record")){
    const r=w.records.find(x=>x.id===a.resource);
    assert.equal(r.queue,a.before.queue);assert.equal(r.priority,a.before.priority);assert.equal(r.version,a.expectedVersion+1);
  }
});
test("mixed scenario preserves new edits, failure unresolved, then retry clears fault",()=>{
  const w=createWorkspace("mixed"); const legitimate=JSON.stringify(w.records.find(x=>x.id==="C-104"));
  const faulted=JSON.stringify(w.records.find(x=>x.id==="C-105"));
  recoverAll(w);
  assert.equal(JSON.stringify(w.records.find(x=>x.id==="C-104")),legitimate);
  assert.equal(JSON.stringify(w.records.find(x=>x.id==="C-105")),faulted);
  assert.equal(w.actions.find(x=>x.resource==="C-104").status,"conflict");
  assert.equal(w.actions.find(x=>x.resource==="C-105").status,"failed");
  setFault(w,"C-105",false); assert.equal(recover(w,"UNDO-C-105").status,"verified");
});
test("duplicate retries are idempotent including compensation",()=>{
  const w=createWorkspace("clean");recoverAll(w);
  const state=JSON.stringify({r:w.records,l:w.ledger,m:w.messages});
  recoverAll(w);assert.equal(JSON.stringify({r:w.records,l:w.ledger,m:w.messages}),state);
  assert.equal(w.audit.filter(x=>x.event==="duplicate retry ignored").length,7);
});
test("crossed deadline cannot recall simulated message",()=>{
  const w=createWorkspace("clean"); advanceClock(w,15);
  assert.equal(recover(w,"UNDO-MSG-201").status,"irreversible");
  assert.equal(w.messages[0].delivered,true);
  assert.equal(evidence(w).mode,"fictional deterministic reference simulation");
});
test("cancelled message remains cancelled past deadline",()=>{
  const w=createWorkspace("clean");recover(w,"UNDO-MSG-201");advanceClock(w,20);assert.equal(w.messages[0].delivered,false);
});
