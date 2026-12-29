import {fixture,simulate} from './engine.mjs';
const baseline={"arrivals":30,"exceptionRate":30,"automation":0,"reviewers":1,"exceptionStaff":1,"depth":85,"handoff":18,"approval":true,"rework":20,"discipline":"fifo"};
const presets={"balanced":{"arrivals":30,"exceptionRate":30,"automation":40,"reviewers":2,"exceptionStaff":1,"depth":92,"handoff":6,"approval":false,"rework":20,"discipline":"fifo"},"overload":{"arrivals":30,"exceptionRate":30,"automation":80,"reviewers":1,"exceptionStaff":1,"depth":85,"handoff":18,"approval":true,"rework":20,"discipline":"fifo"},"remove":{"arrivals":30,"exceptionRate":30,"automation":0,"reviewers":1,"exceptionStaff":1,"depth":85,"handoff":18,"approval":false,"rework":20,"discipline":"fifo"},"tail":{"arrivals":30,"exceptionRate":30,"automation":40,"reviewers":1,"exceptionStaff":1,"depth":85,"handoff":18,"approval":false,"rework":20,"discipline":"routine"},"sensitive":{"arrivals":30,"exceptionRate":30,"automation":55,"reviewers":2,"exceptionStaff":1,"depth":95,"handoff":6,"approval":false,"rework":20,"discipline":"fifo"}};
let proposal={...presets.balanced},active="balanced",selected="WR-006",last;
const by=id=>document.getElementById(id), percent=n=>n.toFixed(1)+"%", mins=n=>n===null?"—":Math.round(n)<60?Math.round(n)+"m":(n/60).toFixed(1)+"h";
const rate=r=>r.completed?r.escaped/r.completed*100:0;
const time=t=>{const day=Math.floor(t/1440)+1,m=t%1440;return ["Mon","Tue","Wed","Thu","Fri"][day-1]+" "+String(Math.floor(m/60)).padStart(2,"0")+":"+String(m%60).padStart(2,"0")};
function controlValues(){
 for(const k of ["arrivals","exceptionRate","automation","reviewers","exceptionStaff","depth","handoff","rework"]){by(k).value=proposal[k];by(k+"-o").textContent=proposal[k]+(["exceptionRate","automation","depth","rework"].includes(k)?"%":k==="handoff"?"m":"")}
 by("approval").checked=proposal.approval;by("discipline").value=proposal.discipline;
 document.querySelectorAll("[data-preset]").forEach(n=>n.setAttribute("aria-pressed",String(n.dataset.preset===active)));
}
function readControls(){for(const k of ["arrivals","exceptionRate","automation","reviewers","exceptionStaff","depth","handoff","rework"])proposal[k]=Number(by(k).value);proposal.approval=by("approval").checked;proposal.discipline=by("discipline").value;active="custom";}
function card(title,a,b,note,bad=false){return '<article class="metric"><h3>'+title+'</h3><div class="pair"><span class="old">'+a+'</span><span aria-hidden="true">→</span><span class="new'+(bad?' hot':'')+'">'+b+'</span></div><p>'+note+'</p></article>'}
function bars(a,b){return '<div class="pair-bars"><div class="rail"><b style="width:'+a+'%"></b></div><span>'+a+'%</span><div class="rail proposed"><b style="width:'+b+'%"></b></div><span>'+b+'%</span></div>'}
function delta(a,b){return a===b?'No change':(b>a?'+':'')+(b-a)}
function comparison(){
 controlValues();
 const shared={arrivals:proposal.arrivals,exceptionRate:proposal.exceptionRate};
 const bp={...baseline,...shared},cohort=fixture(bp);
 const b=simulate(bp,cohort),p=simulate(proposal,cohort);last={baseline:b,proposal:p};
 by("metrics").innerHTML=[
 card("Cases fulfilled",b.completed,p.completed,delta(b.completed,p.completed)+" · same "+cohort.length+" arrivals",p.completed<b.completed),
 card("Open at Friday close",b.backlog,p.backlog,delta(b.backlog,p.backlog)+" · backlog",p.backlog>b.backlog),
 card("Average elapsed",mins(b.avg),mins(p.avg),"Completed cases only",p.avg>b.avg),
 card("90th percentile tail",mins(b.tailMin),mins(p.tailMin),"Cohort lower bound · includes open cases",p.tailMin>b.tailMin),
 card("Escaped issues",b.escaped,p.escaped,percent(rate(b))+" → "+percent(rate(p))+" of fulfilled",rate(p)>rate(b)),
 card("Scheduled staff hours",b.staffingMinutes/60,p.staffingMinutes/60,"Assumed capacity · includes idle time",p.staffingMinutes>b.staffingMinutes)].join("");
 const r0=b.stages[2],r1=p.stages[2],e0=b.stages[3],e1=p.stages[3];
 const warning=p.tailMin>b.tailMin||rate(p)>rate(b)||p.completed<b.completed||r1.maxQueue>r0.maxQueue+3||e1.maxQueue>e0.maxQueue+5;
 const summary=[];
 if(p.avg<b.avg&&p.tailMin>b.tailMin)summary.push("Average delay improves while the 90th-percentile cohort tail worsens. Inspect complex cases before prioritizing routine work.");
 if(r1.maxQueue>r0.maxQueue+3)summary.push("Review specialist queue reaches "+r1.maxQueue+" rather than "+r0.maxQueue+" cases; faster upstream handling displaced waiting.");
 if(e1.maxQueue>e0.maxQueue+5)summary.push("The exception desk is the emerging bottleneck.");
 if(rate(p)>rate(b))summary.push("A larger share of fulfilled cases escapes detection; speed alone is not success.");
 if(p.completed<b.completed)summary.push("Fewer cases finish by Friday.");
 if(!summary.length)summary.push(p.completed>b.completed?"More cases complete by Friday with this redesign. Check the exception-rate sensitivity and pilot gates.":"Compare delay and staff demand, not just completions. Try the sensitivity and inspect case outcomes.");
 by("verdict").className="verdict"+(warning?" risk":"");by("verdict").textContent=summary.join(" ");
 by("stage-rows").innerHTML=b.stages.map((s,i)=>{const q=p.stages[i];return '<tr><td>'+s.name+(q.staff===0?' <small>SKIPPED</small>':'')+'</td><td>'+s.staff+' → '+q.staff+'</td><td>'+bars(s.util,q.util)+'</td><td class="'+(q.maxQueue>s.maxQueue+3?'hot':'')+'">'+s.maxQueue+' → '+q.maxQueue+'</td><td>'+mins(s.meanWait)+' → '+mins(q.meanWait)+'</td></tr>'}).join("");
 const peak=Math.max(1,...b.queueSeries.map(x=>x.backlog),...p.queueSeries.map(x=>x.backlog));
 by("day-bars").innerHTML=b.queueSeries.map((v,i)=>{const w=p.queueSeries[i];return '<div class="day-row"><span class="day-label">'+["Monday","Tuesday","Wednesday","Thursday","Friday"][i]+'</span><div class="daypair"><div class="dayline"><b style="width:'+v.backlog/peak*88+'%" aria-hidden="true"></b><span>Current: '+v.backlog+'</span></div><div class="dayline"><b style="width:'+w.backlog/peak*88+'%" aria-hidden="true"></b><span>Proposed: '+w.backlog+'</span></div></div></div>'}).join("");
 const sensitivity=[...new Set([Math.max(0,proposal.exceptionRate-20),proposal.exceptionRate,Math.min(90,proposal.exceptionRate+20)])].map(n=>simulate({...proposal,exceptionRate:n}));
 last.sensitivity=sensitivity.map(({params,completed,backlog,escaped,stages,tailMin})=>({params,completed,backlog,escaped,stages,tailMin}));
 by("sensitivity").innerHTML=sensitivity.map(q=>'<tr><td>'+q.params.exceptionRate+'%'+(q.params.exceptionRate===proposal.exceptionRate?' · selected':'')+'</td><td>'+q.completed+'</td><td>'+q.backlog+'</td><td>'+q.escaped+'</td><td>'+q.stages[3].maxQueue+'</td><td>'+mins(q.tailMin)+'</td></tr>').join("");
 if(!cohort.some(c=>c.id===selected))selected=cohort[0].id;
 const cases=cohort.map(c=>'<option value="'+c.id+'">'+c.id+' · '+c.severity+'</option>').join("");
 if(by("case-select").innerHTML!==cases)by("case-select").innerHTML=cases;
 by("case-select").value=selected;inspect();
 const minCompletions=Math.ceil(b.completed*1.1),maxTail=Math.round(b.tailMin),maxEscaped=percent(rate(b));
 by("pilot").innerHTML='<div><strong>Success · two stable weeks</strong><ul><li>At comparable arrivals, complete at least '+minCompletions+' per five-day cohort (+10%).</li><li>Cohort 90th-percentile tail ≤ '+mins(maxTail)+'; report open cases separately.</li><li>Escaped-issue share ≤ '+maxEscaped+' on a quality sample; no severe control misses.</li><li>Track actual specialist hours and exception queues daily.</li></ul></div><div><strong>Reverse or pause · named ops owner</strong><ul><li>Pause if a severe issue escapes, or the quality gate fails.</li><li>If the tail gate or specialist peak queue exceeds current-process reference for two days, revert priority or route rules.</li><li>Retain the original approval control until its owner verifies replacement evidence.</li><li>Restore the original routing and staffing, then replay affected cases; verify the queue returns to target.</li></ul></div>';
 last.pilot={minCompletions,maxTailMinutes:maxTail,maxEscapedShare:rate(b),minimumWindow:"two stable weeks",reversal:"Pause on severe control miss or quality failure; restore routing/staffing on repeated tail or specialist queue breach."};
}
function inspect(){if(!last)return;const b=last.baseline.cases.find(c=>c.id===selected),p=last.proposal.cases.find(c=>c.id===selected);if(!b||!p)return;
 by("case-meta").textContent=b.id+" · "+b.severity+" · Arrived "+time(b.arrival)+" · Underlying exception "+(b.exception?"yes":"no")+" · Detection score "+b.detect+" / 100";
 const trace=(name,c)=>'<article class="trace-card"><h3>'+name+'<span>'+c.status+'</span></h3><p>'+(c.completed!==null?('Fulfilled in '+mins(c.completed-c.arrival)):('Open at Friday cutoff'))+(c.escaped?' · issue missed':'')+(c.reworked?' · rework routed':'')+'</p><ol>'+c.trace.map(v=>'<li><strong>'+v.stage+'</strong> · '+time(v.start)+'–'+time(v.end)+'<span>'+v.workMinutes+' work min; '+mins(v.wait)+' elapsed queue wait</span></li>').join("")+'</ol>'+(c.trace.length===0?'<p>No stage finished by cutoff.</p>':'')+'</article>';
 by("case-traces").innerHTML=trace("Current process",b)+trace("Proposed process",p);
}
document.querySelectorAll("[data-preset]").forEach(el=>el.addEventListener("click",()=>{active=el.dataset.preset;proposal={...presets[active],arrivals:proposal.arrivals,exceptionRate:proposal.exceptionRate};comparison()}));
by("controls").addEventListener("input",()=>{readControls();comparison()});by("case-select").addEventListener("change",()=>{selected=by("case-select").value;inspect()});
by("reset").addEventListener("click",()=>{proposal={...presets.balanced};active="balanced";selected="WR-006";comparison()});
by("reset-proposal").addEventListener("click",()=>{proposal={...baseline,arrivals:proposal.arrivals,exceptionRate:proposal.exceptionRate};active="custom";comparison()});
by("export").addEventListener("click",()=>{const doc={project:"Workstream Rebuilder",fictional:true,modelVersion:"1.0",exportedAt:new Date().toISOString(),calendar:"Mon–Fri 09:00–17:00; wall-clock handoffs",metricsNote:"Completed-only times; cohort tail is a lower bound including open cases.",...last};const url=URL.createObjectURL(new Blob([JSON.stringify(doc,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="workstream-review.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
comparison();
