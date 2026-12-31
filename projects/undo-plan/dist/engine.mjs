// Undo Plan reference SDK. No network, external writes, or runtime dependencies.
export const scenarios = {
  clean: {label:"Clean recovery",edited:[],faults:[],clock:0},
  mixed: {label:"Mixed recovery",edited:["C-104"],faults:["C-105"],clock:0},
  boundary: {label:"Deadline expired",edited:["C-102"],faults:[],clock:16}
};
const recordSeed = [
  {id:"C-101",subject:"Duplicate charge",queue:"Billing",priority:"Normal",version:7},
  {id:"C-102",subject:"Missing receipt",queue:"Document review",priority:"Normal",version:4},
  {id:"C-103",subject:"Delivery correction",queue:"Service",priority:"High",version:2},
  {id:"C-104",subject:"Account update",queue:"Service",priority:"Normal",version:3},
  {id:"C-105",subject:"Invoice adjustment",queue:"Billing",priority:"High",version:6}
];
const copy = x => JSON.parse(JSON.stringify(x));
const append = (w,event,actionId,details={}) => w.audit.push({sequence:w.audit.length+1,event,actionId,details:copy(details)});
function equalState(a,b) {return a.queue===b.queue&&a.priority===b.priority;}
export function createWorkspace(scenario="mixed") {
  if(!scenarios[scenario]) throw Error("Unsupported scenario");
  const spec = scenarios[scenario];
  const w={scenario,clock:0,records:copy(recordSeed),actions:[],audit:[],faults:[...spec.faults],ledger:{entries:[]},messages:[],applied:false};
  applyBulk(w);
  spec.edited.forEach(id=>simulateEdit(w,id));
  stageMessage(w); applyLedger(w); logUnsupported(w);
  if(spec.clock) advanceClock(w,spec.clock);
  return w;
}
export function applyBulk(w) {
  if(w.applied) return false;
  w.applied=true;
  for(const r of w.records) {
    const before=copy(r);
    r.queue="Escalations";r.priority="High";r.version++;
    const a={id:"UNDO-"+r.id,resource:r.id,type:"record",classification:"Conditionally reversible",before,after:copy(r),expectedVersion:r.version,operation:"Compare version, restore original queue and priority, increment version.",eligibility:"Resource exists and current version equals committed version.",residual:"Original access/audit history remains.",postcondition:"Original queue and priority restored; version incremented exactly once.",attempts:0,status:"not attempted"};
    w.actions.push(a); append(w,"applied",a.id,{before:a.before,after:a.after,expectedVersion:a.expectedVersion});
  }
  return true;
}
export function simulateEdit(w,id) {
  const r=w.records.find(x=>x.id===id);if(!r)return false;
  r.queue="Specialist review";r.priority="Critical";r.version++;
  append(w,"legitimate subsequent edit","UNDO-"+id,{state:copy(r)});return true;
}
export function setFault(w,id,enabled) {
  w.faults=w.faults.filter(x=>x!==id);if(enabled)w.faults.push(id);
  append(w,"fault injection changed","UNDO-"+id,{enabled});
}
export function stageMessage(w) {
  const m={id:"MSG-201",state:"staged",deadline:15,delivered:false};
  w.messages.push(m);
  w.actions.push({id:"UNDO-"+m.id,resource:m.id,type:"message",classification:"Reversible until deadline",before:{state:"not staged"},after:copy(m),expectedVersion:null,operation:"Cancel staged message.",eligibility:"Message is staged and current clock is before minute 15.",residual:"Staging and cancellation evidence remains.",postcondition:"Message canceled, never delivered.",attempts:0,status:"not attempted"});
  append(w,"message staged","UNDO-"+m.id,{deadline:m.deadline});
}
export function advanceClock(w,minutes) {
  if(!Number.isFinite(minutes)||minutes<0)throw Error("Invalid time");
  w.clock+=minutes;
  for(const m of w.messages)if(m.state==="staged"&&w.clock>=m.deadline){
    m.state="simulated sent";m.delivered=true;
    append(w,"irreversible boundary crossed","UNDO-"+m.id,{minute:w.clock,simulated:true});
  }
}
export function applyLedger(w) {
  w.ledger.entries.push({id:"LDG-301",amount:75,kind:"posted adjustment"});
  w.actions.push({id:"UNDO-LDG-301",resource:"LDG-301",type:"ledger",classification:"Compensable",before:{balance:0},after:{balance:75},expectedVersion:null,operation:"Append one offsetting simulated ledger entry.",eligibility:"Original entry exists and no compensation is present.",residual:"The original entry remains posted; this is compensation, not erasure.",postcondition:"Exactly one inverse entry exists and net amount is zero.",attempts:0,status:"not attempted"});
  append(w,"ledger posted","UNDO-LDG-301",{amount:75,simulated:true});
}
function logUnsupported(w) {
  w.actions.push({id:"UNDO-EXP-401",resource:"EXP-401",type:"unsupported",classification:"Unsupported",before:{state:"not captured"},after:{state:"external export referenced"},expectedVersion:null,operation:"No supported recovery operation.",eligibility:"Unavailable",residual:"Export destination and copies are not observable.",postcondition:"Not verifiable",attempts:0,status:"not attempted"});
  append(w,"unsupported effect recorded","UNDO-EXP-401",{known:"No deletion or recall capability modeled"});
}
export function inspect(w,a) {
  if(!a)return {status:"unsupported",reason:"Unknown action identifier",current:null};
  if(a.status==="verified")return {status:"verified",reason:"Recovery postcondition was verified; duplicate retries are no-ops.",current:currentState(w,a)};
  if(a.type==="record") {
    const r=w.records.find(x=>x.id===a.resource);
    if(!r)return {status:"conflict",reason:"Resource not found; automatic recovery blocked.",current:null};
    if(r.version!==a.expectedVersion||!equalState(r,a.after))return {status:"conflict",reason:"Current version or state differs from the committed action. Preserve the newer edit.",current:copy(r)};
    if(w.faults.includes(a.resource))return {status:"failure risk",reason:"Injected recovery failure; execution will remain unresolved until fault clears.",current:copy(r)};
    return {status:"eligible",reason:"Committed version and state match. Recovery is conditional.",current:copy(r)};
  }
  if(a.type==="message") {
    const m=w.messages.find(x=>x.id===a.resource);
    return m&&m.state==="staged"&&w.clock<m.deadline
      ?{status:"eligible",reason:"Still staged and before the send boundary.",current:copy(m)}
      :{status:"irreversible",reason:"Send boundary crossed. A message cannot be recalled by this SDK.",current:m?copy(m):null};
  }
  if(a.type==="ledger") {
    const entries=w.ledger.entries.filter(e=>e.id===a.resource||e.compensates===a.resource);
    return entries.length===1?{status:"eligible",reason:"Original adjustment present; no offsetting entry exists.",current:copy(entries)}:{status:"conflict",reason:"Ledger differs from expected precondition; review required.",current:copy(entries)};
  }
  return {status:"unsupported",reason:"No tested recovery implementation or observable postcondition.",current:a.after};
}
function currentState(w,a) {
  if(a.type==="record")return copy(w.records.find(x=>x.id===a.resource)||null);
  if(a.type==="message")return copy(w.messages.find(x=>x.id===a.resource)||null);
  if(a.type==="ledger")return copy(w.ledger.entries.filter(x=>x.id===a.resource||x.compensates===a.resource));
  return copy(a.after);
}
export function dryRun(w) { return w.actions.map(a=>({id:a.id,...inspect(w,a)}));}
export function recover(w,id) {
  let a=w.actions.find(x=>x.id===id);
  if(!a)return {status:"unsupported",reason:"Unknown action"};
  const check=inspect(w,a);
  if(check.status==="verified"){append(w,"duplicate retry ignored",id,{priorVerified:true});return check;}
  if(check.status!=="eligible"&&check.status!=="failure risk"){a.status=check.status;append(w,"recovery blocked",id,{reason:check.reason});return check;}
  a.attempts++;
  if(check.status==="failure risk"){a.status="failed";append(w,"recovery failed",id,{reason:"Injected write failure; no state mutation."});return {...check,status:"failed"};}
  let verified=false;
  if(a.type==="record"){
    const r=w.records.find(x=>x.id===a.resource);
    r.queue=a.before.queue;r.priority=a.before.priority;r.version++;
    verified=equalState(r,a.before)&&r.version===a.expectedVersion+1;
  } else if(a.type==="message"){
    const m=w.messages.find(x=>x.id===a.resource);m.state="canceled";
    verified=m.state==="canceled"&&!m.delivered;
  } else if(a.type==="ledger"){
    const original=w.ledger.entries.find(x=>x.id===a.resource);
    w.ledger.entries.push({id:"COMP-"+a.resource,kind:"offsetting entry",amount:-original.amount,compensates:a.resource});
    const matches=w.ledger.entries.filter(x=>x.id===a.resource||x.compensates===a.resource);
    verified=matches.length===2&&matches.reduce((n,x)=>n+x.amount,0)===0;
  }
  a.status=verified?"verified":"failed";a.recoveredState=currentState(w,a);
  append(w,verified?"recovery verified":"postcondition failed",id,{postcondition:a.postcondition,observed:a.recoveredState});
  return {status:a.status,reason:verified?"Recovery postcondition verified.":"Postcondition not met.",current:a.recoveredState};
}
export function recoverAll(w){return w.actions.map(a=>({id:a.id,...recover(w,a.id)}));}
export function evidence(w){return copy({schema:"undo-plan/1",mode:"fictional deterministic reference simulation",scenario:w.scenario,clock:w.clock,actions:w.actions.map(a=>({...a,inspection:inspect(w,a)})),records:w.records,ledger:w.ledger,messages:w.messages,audit:w.audit});}
