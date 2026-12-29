import {createWorkspace,scenarios,dryRun,recover,recoverAll,inspect,setFault,advanceClock,evidence,simulateEdit} from "./engine.mjs";
let workspace=createWorkspace("mixed"),selected=workspace.actions[0].id;
const $=id=>document.getElementById(id), e=value=>String(value??"None").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const badge=s=>'<span class="badge '+e(s.replaceAll(" ","-"))+'">'+e(s)+'</span>';
const announce=s=>{$("notice").textContent=s;};
function stateElements(x){if(!x)return "<span>Unavailable</span>";return "<dl>"+Object.entries(x).filter(([k])=>!["id","subject"].includes(k)).map(([k,v])=>"<dt>"+e(k)+"</dt><dd>"+e(typeof v==="object"?JSON.stringify(v):v)+"</dd>").join("")+"</dl>"}
function selectedAction(){return workspace.actions.find(x=>x.id===selected)}
function draw(){
 let plan=dryRun(workspace),sum=s=>plan.filter(x=>x.status===s).length;
 let failed=workspace.actions.filter(x=>x.status==="failed").length;
 let holding=plan.length-sum("verified")-sum("eligible")-sum("failure risk");
 $("stats").innerHTML=[["Actions modeled",plan.length,"Original writes + effects",""],["Eligible now",sum("eligible"),"Matching preconditions",""],["Verified recoveries",sum("verified"),"Postcondition checked","good"],["Blocked or failed",holding+failed,"Conflicts, unsupported, irreversible, failed","hold"]].map(([k,v,n,c])=>'<div class="metric '+c+'"><b>'+v+'</b><span>'+k+'</span><em>'+n+'</em></div>').join("");
 $("clock").textContent="Sim clock: minute "+workspace.clock;
 $("advance").disabled=workspace.clock>=15;
 $("clearFault").disabled=workspace.faults.length===0;
 let f=$("filter").value;
 let rows=workspace.actions.filter(a=>{let st=inspect(workspace,a).status;return f==="all"||f==="verified"&&st==="verified"||f==="eligible"&&["eligible","failure risk"].includes(st)||f==="review"&&(!["eligible","verified"].includes(st)||a.status==="failed")});
 $("rows").innerHTML=rows.map(a=>{let p=inspect(workspace,a), name=a.type==="record"?a.before.subject:a.type==="message"?"Notification":a.type==="ledger"?"Ledger adjustment":"External export";let cls=p.status==="irreversible"?"Irreversible":a.classification;return '<tr class="'+(a.id===selected?"selected":"")+'"><td><button class="rowbutton" data-id="'+e(a.id)+'" aria-pressed="'+(a.id===selected)+'">'+e(a.resource)+'</button><small>'+e(name)+'</small></td><td>'+e(cls)+'</td><td>'+badge(p.status)+'</td><td>'+badge(a.status)+'</td></tr>'}).join("")||'<tr><td colspan="4">No actions match this filter.</td></tr>';
 let a=selectedAction();if(a){
 let p=inspect(workspace,a);
 $("detail").innerHTML='<h3>'+e(a.resource)+' · '+e(a.classification)+'</h3><div class="meta">'+badge(p.status)+badge(a.status)+'<span>Attempts: '+a.attempts+'</span></div><div class="reason">'+e(p.reason)+'</div><div class="states"><div class="state"><h4>Before</h4>'+stateElements(a.before)+'</div><div class="state"><h4>Committed</h4>'+stateElements(a.after)+'</div><div class="state"><h4>Current</h4>'+stateElements(p.current)+'</div></div><div class="facts">'+[["Expected version",a.expectedVersion??"Not versioned"],["Eligibility",a.eligibility],["Operation",a.operation],["Postcondition",a.postcondition],["Residual effects",a.residual]].map(([k,v])=>'<div class="fact"><b>'+e(k)+'</b><span>'+e(v)+'</span></div>').join("")+'</div><div class="detailbuttons"><button id="single" class="primary">'+(a.status==="verified"?"Repeat request (no-op)":"Attempt this recovery")+'</button>'+(a.type==="record"&&a.status!=="verified"?'<button class="ghost" id="edit">Simulate legitimate later edit</button>':'')+'</div>';
 $("single").addEventListener("click",()=>{let result=recover(workspace,a.id);announce(a.resource+": "+result.reason);draw()});
 if($("edit"))$("edit").addEventListener("click",()=>{simulateEdit(workspace,a.resource);announce(a.resource+" received a newer legitimate edit. A stale undo must now stop.");draw()});
 }
 $("audit").innerHTML=[...workspace.audit].reverse().map(x=>'<article><span>#'+x.sequence+'</span><strong>'+e(x.event)+'<br><span>'+e(x.actionId)+'</span></strong><code>'+e(JSON.stringify(x.details))+'</code></article>').join("");
}
function reset(){workspace=createWorkspace($("scenario").value);selected=workspace.actions[0].id;$("filter").value="all";announce("Loaded "+scenarios[workspace.scenario].label+". Recovery has not been executed.");draw();}
$("scenario").addEventListener("change",reset);$("reset").addEventListener("click",reset);$("filter").addEventListener("change",draw);
$("rows").addEventListener("click",event=>{let target=event.target.closest("[data-id]");if(target){selected=target.dataset.id;draw();document.querySelector('[data-id="'+selected+'"]')?.focus()}});
$("dry").addEventListener("click",()=>{const p=dryRun(workspace);announce("Dry run only: "+p.filter(x=>x.status==="eligible").length+" eligible; "+p.filter(x=>x.status==="failure risk").length+" failure risk; "+p.filter(x=>x.status==="verified").length+" already verified. No state was written.");draw()});
$("recover").addEventListener("click",()=>{const results=recoverAll(workspace);announce("Reference execution: "+results.filter(x=>x.status==="verified").length+" verified (including prior no-ops); "+results.filter(x=>x.status==="failed").length+" failed; "+results.filter(x=>!["verified","failed"].includes(x.status)).length+" blocked. Newer legitimate edits were preserved.");draw()});
$("advance").addEventListener("click",()=>{advanceClock(workspace,15);announce("Simulated time advanced. Any message still staged at its deadline has crossed the irreversible boundary. No real message was sent.");draw()});
$("clearFault").addEventListener("click",()=>{[...workspace.faults].forEach(id=>setFault(workspace,id,false));announce("Fixture write fault cleared. Retry recovery to verify the result.");draw()});
$("export").addEventListener("click",()=>{const blob=new Blob([JSON.stringify(evidence(workspace),null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);let a=document.createElement("a");a.download="undo-plan-evidence.json";a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);announce("Exported reference state, recovery records and audit evidence.")});
draw();
