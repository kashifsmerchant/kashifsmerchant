// Workflow Compiler, deterministic fictional reference environment.
export const policies = Object.freeze({
  "R-17 v1": Object.freeze({id:"R-17 v1", days:30, limit:100, receipt:"required", late:"deny"}),
  "R-17 v2": Object.freeze({id:"R-17 v2", days:20, limit:75, receipt:"required", late:"deny"})
});
export const demo = Object.freeze({id:"RET-101",item:"Standard merchandise",type:"standard",days:18,amount:64,receipt:true});
export const actions = Object.freeze([
  {id:"open",label:"Open return request",source:"Case record"},
  {id:"receipt",label:"Inspect receipt",source:"Receipt record"},
  {id:"age",label:"Check purchase age",source:"Order record"},
  {id:"amount",label:"Check refund amount",source:"Order record"},
  {id:"approve",label:"Choose approve",source:"Operator action"},
  {id:"refund",label:"Simulate refund",source:"Simulation ledger"}
]);
const finite = n=>typeof n==="number"&&Number.isFinite(n);
const ids = actions.map(a=>a.id);
export function recordStep(events,action){
  if(!Array.isArray(events)||events.length>=ids.length||ids[events.length]!==action) throw Error("That action is out of sequence.");
  const value={open:demo.id,receipt:demo.receipt,age:demo.days,amount:demo.amount,approve:"approve",refund:"SIM-101"}[action];
  return [...events,{sequence:events.length+1,action,source:actions[events.length].source,value}];
}
export function compile(events,policyId){
  if(!policies[policyId]||!Array.isArray(events)||events.length!==ids.length||!ids.every((id,i)=>events[i]?.action===id&&events[i]?.sequence===i+1)) throw Error("Record all six supported actions first.");
  let expected=[]; for(const id of ids) expected=recordStep(expected,id);
  if(!expected.every((e,i)=>e.value===events[i].value&&e.source===events[i].source)) throw Error("Demonstration evidence does not match the supported fixture.");
  return {schema:"workflow-compiler/v1",policyId,events:JSON.parse(JSON.stringify(events)),rules:{days:null,limit:null,receipt:null,late:null},confirmed:false,steps:[...ids]};
}
export function editSpec(spec,rules,policyId){
  if(!spec||!policies[policyId]) throw Error("Compile a demonstration first.");
  const result={...spec,policyId,rules:{days:rules.days,limit:rules.limit,receipt:rules.receipt,late:rules.late},confirmed:true};
  if(!finite(result.rules.days)||result.rules.days<0||result.rules.days>365||!Number.isInteger(result.rules.days)||!finite(result.rules.limit)||result.rules.limit<0||result.rules.limit>10000||!["required","optional"].includes(result.rules.receipt)||!["deny","review"].includes(result.rules.late))throw Error("Choose supported rules and valid numeric limits.");
  return result;
}
export function validate(spec,policyId){
  const p=policies[policyId],issues=[];
  if(!p)return ["Policy version unknown."];
  if(!spec)return ["Demonstrate and compile the supported task first."];
  if(!Array.isArray(spec.steps)||spec.steps.join("|")!==ids.join("|"))issues.push("Unsupported action sequence; execution stopped.");
  if(!spec.confirmed)issues.push("One successful return does not establish the eligibility rules. Confirm the missing branches.");
  if(spec.policyId!==policyId)issues.push("Policy "+policyId+" supersedes "+spec.policyId+". Reconfirm affected rules and tests.");
  if(spec.confirmed)for(const k of ["days","limit","receipt","late"])if(spec.rules?.[k]!==p[k])issues.push("Rule "+k+" conflicts with "+policyId+" (requires "+p[k]+").");
  return issues;
}
export function replay(spec,policyId,c){
  const issues=validate(spec,policyId),trace=[];
  if(issues.length) return {outcome:"blocked",reason:issues.join(" "),trace,refund:false};
  const add=(rule,evidence,result)=>trace.push({rule,evidence,result});
  if(!c||c.type!=="standard"){add("Supported item type",String(c?.type??"missing"),"Unsupported");return {outcome:"unsupported",reason:"This item category needs a separately demonstrated and approved branch.",trace,refund:false};}
  add("Supported item type",c.type,"Pass");
  if(!finite(c.days)||c.days<0||!Number.isInteger(c.days)||!finite(c.amount)||c.amount<0||![true,false].includes(c.receipt)){
    add("Required input", "days="+String(c.days)+", amount="+String(c.amount)+", receipt="+String(c.receipt),"Missing or invalid");return {outcome:"unknown",reason:"Stop: retrieve authoritative order amount, age and receipt state. Missing evidence is not the same as no receipt.",trace,refund:false};
  }
  const q=spec.rules;
  if(q.receipt==="required"&&!c.receipt){add("Receipt required","Receipt absent","Fail");return {outcome:"deny",reason:"A required receipt is absent.",trace,refund:false};}
  add("Receipt condition",c.receipt?"Present":"Absent","Pass");
  if(c.days>q.days){add("Return window",c.days+" > "+q.days,"Fail");return {outcome:q.late,reason:"Request is beyond the allowed return window.",trace,refund:false};}
  add("Return window",c.days+" ≤ "+q.days,"Pass");
  if(c.amount>q.limit){add("Automatic approval limit","$"+c.amount+" > $"+q.limit,"Review");return {outcome:"review",reason:"Amount exceeds automatic approval; route to a human reviewer.",trace,refund:false};}
  add("Automatic approval limit","$"+c.amount+" ≤ $"+q.limit,"Pass");
  add("Simulated refund","Fictional ledger only","Approved");
  return {outcome:"approve",reason:"All acceptance conditions are satisfied. The reference environment would record a simulated refund.",trace,refund:true};
}
export function fixtures(policyId){
  const p=policies[policyId];
  if(!p)throw Error("Unknown policy.");
  return [
    {name:"Demonstrated success",case:{...demo},expected:"approve",rule:"observed + all eligibility rules"},
    {name:"Window boundary",case:{...demo,id:"RET-102",days:p.days},expected:"approve",rule:"days"},
    {name:"One day too late",case:{...demo,id:"RET-103",days:p.days+1},expected:p.late,rule:"days / late"},
    {name:"No receipt",case:{...demo,id:"RET-104",receipt:false},expected:"deny",rule:"receipt"},
    {name:"Receipt unknown",case:{...demo,id:"RET-105",receipt:null},expected:"unknown",rule:"required input"},
    {name:"Amount at limit",case:{...demo,id:"RET-106",amount:p.limit},expected:"approve",rule:"limit"},
    {name:"Amount over limit",case:{...demo,id:"RET-107",amount:p.limit+1},expected:"review",rule:"limit"},
    {name:"Gift card request",case:{...demo,id:"RET-108",type:"gift-card"},expected:"unsupported",rule:"supported category"}
  ];
}
export function runSuite(spec,policyId){
  return fixtures(policyId).map(f=>{const result=replay(spec,policyId,f.case);return {...f,result,status:result.outcome==="blocked"?"blocked":result.outcome===f.expected?"pass":"fail"};});
}
export function exportReview(spec,policyId){
  return {schema:"workflow-compiler-review/v1",mode:"deterministic-fictional-reference",policy:policies[policyId],spec,issues:validate(spec,policyId),tests:runSuite(spec,policyId)};
}
