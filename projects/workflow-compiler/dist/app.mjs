import {actions,policies,demo,recordStep,compile,editSpec,validate,runSuite,exportReview} from "./engine.mjs";

const $=id=>document.getElementById(id);
let events=[],spec=null,policyId="R-17 v1",selected=0;
const stateNames={approve:"Approve",deny:"Deny",review:"Human review",unknown:"Missing evidence",unsupported:"Unsupported",blocked:"Blocked"};
const badge=(text,kind="")=>'<span class="pill '+kind+'">'+escapeHtml(text)+'</span>';
function escapeHtml(x){return String(x??"").replace(/[&<>"']/g,e=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[e]));}
function announce(title,text,good=false){const el=$("guidance");el.classList.toggle("green",good);el.innerHTML="<strong>"+escapeHtml(title)+"</strong> "+escapeHtml(text);}
function formatValue(e){
  if(e.action==="receipt")return e.value?"Present":"Absent";
  if(e.action==="age")return e.value+" elapsed days";
  if(e.action==="amount")return "$"+Number(e.value).toFixed(2);
  if(e.action==="refund")return e.value+" · simulated only";
  return String(e.value);
}
function fillPolicy(){
  const p=policies[policyId];$("days").value=p.days;$("limit").value=p.limit;$("receipt").value=p.receipt;$("late").value=p.late;
}
function rulesFromForm(){
  const days=$("days").value.trim(),limit=$("limit").value.trim();
  return {days:days===""?NaN:Number(days),limit:limit===""?NaN:Number(limit),receipt:$("receipt").value,late:$("late").value};
}
function renderRecording(){
  $("steps").innerHTML=actions.map((a,i)=>{
    const done=i<events.length,next=i===events.length;
    return '<li class="step '+(done?"done":next?"next":"")+'"><span class="n" aria-hidden="true">'+(done?"✓":i+1)+'</span><span><strong>'+escapeHtml(a.label)+'</strong><small>'+escapeHtml(done?a.source+" · "+formatValue(events[i]):a.source)+'</small></span><button class="btn '+(next?"soft":"")+'" data-step="'+escapeHtml(a.id)+'" '+(next?"":"disabled")+'>'+ (done?"Recorded":i===5?"Simulate":"Record")+'</button></li>';
  }).join("");
  $("compileButton").disabled=events.length!==actions.length;
  $("clearRecording").disabled=!events.length;
  $("recordStatus").textContent=events.length===actions.length?"Complete":events.length?"Recording":"Ready";
  $("recordStatus").className="pill"+(events.length===actions.length?" green":"");
}
function renderSpec(){
  const p=policies[policyId],issues=validate(spec,policyId);
  $("policySummary").textContent="Window: "+p.days+" days. Auto-approval: at or below $"+p.limit+". Receipt required. Late requests denied; over-limit requests reviewed.";
  $("policyMap").textContent=policyId+" governs all four eligibility rules. Changing the version invalidates the prior confirmation and dependent tests.";
  $("placeholder").hidden=!!spec;$("editor").hidden=!spec;$("mapping").hidden=!spec;
  $("compileStatus").textContent=!spec?"Awaiting evidence":issues.length?(!spec.confirmed?"Needs clarification":"Policy conflict"): "Confirmed";
  $("compileStatus").className="pill "+(!issues.length?"green":"amber");
  if(spec){
    const valid=!issues.length;$("humanPill").textContent=!spec.confirmed?"Unconfirmed":valid?"Human confirmed":"Review needed";
    $("humanPill").className="pill "+(valid?"green":"amber");
    $("humanMap").textContent=valid?"All four eligibility rules confirmed against "+policyId+".":spec.confirmed?"A human decision exists, but active-policy validation does not pass.":"The human reviewer must resolve rules before replay is allowed.";
    $("validation").className="validation"+(valid?" good":"");
    $("validation").innerHTML=valid?"✓ Executable specification. All supported conditions match "+escapeHtml(policyId)+".":"<ul>"+issues.map(i=>"<li>"+escapeHtml(i)+"</li>").join("")+"</ul>";
  }
}
function renderTests(){
  const suite=runSuite(spec,policyId),issues=validate(spec,policyId),p=policies[policyId];
  const passes=suite.filter(t=>t.status==="pass").length;
  $("metricActions").textContent=events.length+" / "+actions.length;
  $("metricGaps").textContent=spec?.confirmed?String(issues.length):"4";
  $("metricTests").textContent=passes+" / "+suite.length;
  $("metricStatus").textContent=!spec?"Not compiled":issues.length?"Blocked":"Executable";
  $("metricStatus").style.color=issues.length?"#92641d":"#20704f";
  $("tests").innerHTML=suite.map((t,i)=>'<tr class="'+(selected===i?"selected":"")+'"><th scope="row"><button class="case-btn" data-case="'+i+'" aria-pressed="'+(selected===i?'true':'false')+'">'+escapeHtml(t.name)+'</button><br><small class="muted">'+escapeHtml(t.rule)+'</small></th><td>'+escapeHtml(stateNames[t.expected])+'</td><td>'+escapeHtml(stateNames[t.result.outcome])+'</td><td>'+badge(t.status==="pass"?"Pass":t.status==="fail"?"Fail":"Blocked",t.status==="pass"?"green":t.status==="fail"?"red":"amber")+'</td></tr>').join("");
  const t=suite[selected]??suite[0],c=t.case;
  $("trace").innerHTML='<div class="head"><div><h3>'+escapeHtml(t.name)+'</h3><p>'+escapeHtml(c.id)+" · "+escapeHtml(c.type)+'</p></div>'+badge(stateNames[t.result.outcome],t.result.outcome==="approve"?"green":t.result.outcome==="deny"?"red":"amber")+'</div><div class="fact"><dl class="facts"><div><dt>Purchase age</dt><dd>'+escapeHtml(c.days)+' days</dd></div><div><dt>Amount</dt><dd>$'+escapeHtml(c.amount)+'</dd></div><div><dt>Receipt</dt><dd>'+escapeHtml(c.receipt===null?"Unknown":c.receipt?"Present":"Absent")+'</dd></div></dl></div><p style="font-size:.88rem"><strong>Expected from '+escapeHtml(p.id)+':</strong> '+escapeHtml(stateNames[t.expected])+'</p><p style="font-size:.88rem;margin-top:9px">'+escapeHtml(t.result.reason)+'</p>'+(t.result.trace.length?'<ol class="trace">'+t.result.trace.map(x=>'<li><b>'+escapeHtml(x.rule)+'</b><span>'+escapeHtml(x.evidence)+'</span><br>'+escapeHtml(x.result)+'</li>').join("")+'</ol>':'<p class="muted" style="font-size:.85rem;margin-top:12px">No action executed. Resolve the specification blockers first.</p>');
}
function render(){renderRecording();renderSpec();renderTests();}
$("steps").addEventListener("click",e=>{
  const btn=e.target.closest("button[data-step]");if(!btn||btn.disabled)return;
  try{events=recordStep(events,btn.dataset.step);spec=null;const event=events.at(-1);announce("Recorded action "+event.sequence+":",actions[event.sequence-1].label+" · "+formatValue(event),true);render();const next=$("steps").querySelector("button:not(:disabled)");(next??$("compileButton")).focus();}catch(error){announce("Cannot record:",error.message);}
});
$("compileButton").addEventListener("click",()=>{
  try{spec=compile(events,policyId);fillPolicy();announce("Draft compiled:","Six observed actions, four unresolved eligibility rules. Confirm a policy-backed specification before execution.");render();$("days").focus();}catch(error){announce("Compilation blocked:",error.message);}
});
$("clearRecording").addEventListener("click",()=>{events=[];spec=null;selected=0;announce("Recording cleared:","Start again with the fictional return request.");render();$("steps").querySelector("button:not(:disabled)")?.focus();});
$("policy").addEventListener("change",()=>{
  policyId=$("policy").value;announce("Active policy changed:",spec?"Prior confirmations and dependent tests must be revalidated.":"The reference policy will be bound to the compiled workflow.");renderSpec();renderTests();
});
$("usePolicy").addEventListener("click",()=>{fillPolicy();if(spec)spec={...spec,confirmed:false};announce("Policy values loaded:","Review all four rules and confirm the new specification.");renderSpec();renderTests();});
["days","limit","receipt","late"].forEach(id=>$(id).addEventListener("change",()=>{
  if(spec)spec={...spec,confirmed:false};announce("Draft edited:","Changes require explicit human confirmation and policy validation.");renderSpec();renderTests();
}));
$("confirmRules").addEventListener("click",()=>{
  try{spec=editSpec(spec,rulesFromForm(),policyId);const issues=validate(spec,policyId);announce(issues.length?"Specification blocked:":"Specification executable:",issues.length?"Human clarification conflicts with the active policy. Inspect the validation panel.":"The confirmed rules match the policy. All eight deterministic cases have been evaluated.",!issues.length);renderSpec();renderTests();}catch(error){announce("Invalid choices:",error.message);}
});
$("run").addEventListener("click",()=>{const suite=runSuite(spec,policyId),passes=suite.filter(t=>t.status==="pass").length,blocked=suite.filter(t=>t.status==="blocked").length;renderTests();announce("Replay complete:",passes+" of "+suite.length+" passed; "+blocked+" blocked. No actual refund was issued.",passes===suite.length);});
$("tests").addEventListener("click",e=>{const button=e.target.closest("button[data-case]");if(!button)return;selected=Number(button.dataset.case);renderTests();$("tests").querySelector('[data-case="'+selected+'"]')?.focus();});
$("export").addEventListener("click",()=>{const review={...exportReview(spec,policyId),recordedEvents:events,exportedAt:new Date().toISOString()};const url=URL.createObjectURL(new Blob([JSON.stringify(review,null,2)],{type:"application/json"}));const a=document.createElement("a");a.download="workflow-compiler-review.json";a.href=url;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);announce("Review exported:","Includes the policy version, recorded evidence, draft, blockers and deterministic test traces.",true);});
$("reset").addEventListener("click",()=>{events=[];spec=null;policyId="R-17 v1";$("policy").value=policyId;selected=0;fillPolicy();announce("Workspace reset:","Record the six actions in the fictional return console. No actual refund is issued.");render();});
render();
