"use strict";
const $ = id => document.getElementById(id);
const stringify = value => JSON.stringify(value, null, 2);
const token = document.querySelector('meta[name="composer"]').content;
const tools = {
  filter: ["Keep rows matching a field comparison.", {rows: {$ref:"input.invoices"},field:"status",op:"eq",value:"open"}, "M3 4H21L14 12V19L10 21V12Z"],
  project: ["Keep only named fields in each row.", {rows:{$ref:"input.invoices"},fields:["reference","usd"]}, "M4 4H20V20H4ZM12 4V20M4 10H20"],
  sum: ["Add a numeric field across all rows.", {rows:{$ref:"input.invoices"},field:"usd"}, "M18 5H6L13 12L6 19H18"],
  count_by: ["Count rows by a text field.", {rows:{$ref:"input.invoices"},field:"status"}, "M5 20V13M12 20V5M19 20V9"],
  approval: ["Pause here for a human decision. Rejection stops the run.", {message:"Approve this step?",preview:{$ref:"input"}}, "M12 2L21 6V11Q21 18 12 22Q3 18 3 11V6ZM8 12L11 15L16 9"],
  route_text: ["Route text by distinct matching words. Ties go to review.", {text:{$ref:"input.ticket"},routes:{billing:["refund","charged"],support:["broken"]}}, "M5 20V12Q5 8 9 8H19M15 4L19 8L15 12M5 15Q5 18 10 18H18"],
  record: ["Build an object from fixed values, input or prior node results.", {value:{$ref:"input"}}, "M5 3H14L19 8V21H5ZM14 3V8H19M9 12H15M9 16H15"],
};
let flow, active, run, seed, rawState, dirty=false, busy=false, importType="workflow";
const elem = (type, text, cls) => {
  const el=document.createElement(type);
  if(text!==undefined) el.textContent=text;
  if(cls) el.className=cls;
  return el;
};
const svg = (type, attrs={}) => {
  const el=document.createElementNS("http://www.w3.org/2000/svg",type);
  for(const [key,val] of Object.entries(attrs)) el.setAttribute(key,val);
  return el;
};
const find = id => flow.nodes.find(n=>n.id===id);
const human = id => id.replaceAll("_"," ").replaceAll("-"," ").replace(/^./,c=>c.toUpperCase());
function message(text="",error=false){
  $("notice").hidden=!text;
  $("notice").className=error?"error":"";
  $("notice").textContent=text;
  if(error) $("notice").scrollIntoView({block:"nearest"});
}
async function api(path, body){
  const req={headers:{"X-Composer":token}};
  if(body){
    req.headers["Content-Type"]="application/json";
    req.method="POST";
    req.body=JSON.stringify(body);
  }
  const response=await fetch("/api/"+path,req);
  const text=await response.text();
  const value=JSON.parse(text);
  if(response.ok && (path==="run" || path==="resume")) rawState=text;
  if(!response.ok) throw Error(value.error||"Request failed");
  return value;
}
async function perform(callback){
  if(busy) return;
  busy=true;
  const panel=document.querySelector("main");
  panel.inert=true;
  try{message();await callback()}
  catch(e){message(e.message,true)}
  finally{busy=false;panel.inert=false}
}
function download(filename, obj, raw=false){
  const a=elem("a");
  a.href=URL.createObjectURL(new Blob([raw?obj:stringify(obj)],{type:"application/json"}));
  a.download=filename;
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
function tab(name, reveal=false){
  for(const id of ["node","input","run"]){
    $(id+"Tab").setAttribute("aria-pressed",id===name);
    $(id+"Panel").hidden=id!==name;
  }
  if(reveal&&window.innerWidth<=820) document.querySelector("aside").scrollIntoView({block:"start"});
}
function resetRun(){
  run=null;
  historyPanel();
  $("output").hidden=true;
}
function select(id,reveal=true){
  if(dirty&&active!==id&&!confirm("Discard unapplied edits?")) return;
  if(!dirty||active!==id){
    active=id;
    populate();
  }
  tab("node",reveal);
  graph();
}
function graph(){
  if(!flow) return;
  const box=$("graph");
  const levels=new Map(), levelsById=new Map(), coords=new Map();
  function depth(node,seen=new Set()){
    if(levelsById.has(node.id)) return levelsById.get(node.id);
    if(seen.has(node.id)) return 0;
    seen.add(node.id);
    const level=Math.max(-1,...(node.needs||[]).map(k=>depth(find(k),seen)))+1;
    levelsById.set(node.id,level);
    return level;
  }
  let links=0;
  for(const node of flow.nodes){
    const d=depth(node);
    if(!levels.has(d)) levels.set(d,[]);
    levels.get(d).push(node);
    links+=(node.needs||[]).length;
  }
  const compact=$("scroll").clientWidth<540;
  const width=compact?148:200;
  const gap=compact?12:38;
  const slot=width+gap;
  const pitch=compact?106:119;
  const columns=Math.max(...[...levels.values()].map(row=>row.length));
  const w=Math.max(columns*slot+42,$("scroll").clientWidth);
  const h=levels.size*pitch+4;
  box.style.width=w+"px";
  box.style.height=h+"px";
  box.replaceChildren();
  $("stats").textContent=flow.nodes.length+" nodes · "+links+" connections · Local";
  $("summary").textContent=run?human(run.status):dirty?"Unapplied edits":"Ready to edit";
  for(const [d,row] of levels){
    row.forEach((node,i)=>coords.set(node.id,{x:w/2+(i-(row.length-1)/2)*slot,y:17+d*pitch}));
  }
  const wires=svg("svg",{width:w,height:h,"aria-hidden":"true"});
  box.append(wires);
  for(const node of flow.nodes){
    const end=coords.get(node.id);
    for(const dep of node.needs||[]){
      const start=coords.get(dep);
      const x=start.x,y=start.y+74,b=end.x,t=end.y,mid=(y+t)/2;
      const selected=dep===active||node.id===active;
      const color=selected?"#14796c":"#91a9a0";
      let d="M"+x+" "+y+" C"+x+" "+mid+" "+b+" "+mid+" "+b+" "+(t-5);
      if(t-y>pitch){
        const edge=x<=w/2?w/2-columns*slot/2-6:w/2+columns*slot/2+6;
        d="M"+x+" "+y+" v7 Q"+x+" "+(y+14)+" "+(x+(edge<x?-9:9))+" "+(y+14)+" H"+edge+" V"+(t-15)+" H"+b+" V"+(t-5);
      }
      wires.append(svg("path",{d,stroke:color,"stroke-width":selected?2:1.5,fill:"none","stroke-linejoin":"round"}));
      wires.append(svg("path",{d:"M"+(b-4)+" "+(t-7)+"h8l-4 7Z",fill:color}));
    }
  }
  for(const n of flow.nodes){
    const p=coords.get(n.id);
    const status=run?.nodes[n.id]?.status;
    const button=elem("button",undefined,"node "+n.tool+" "+(status||""));
    button.style.left=(p.x-width/2)+"px";
    button.style.top=p.y+"px";
    button.style.width=width+"px";
    button.setAttribute("aria-pressed",n.id===active);
    button.title=n.id;
    button.dataset.node=n.id;
    const icon=elem("span",undefined,"icon");
    const drawing=svg("svg",{width:21,height:21,viewBox:"0 0 24 24","aria-hidden":"true"});
    drawing.append(svg("path",{d:tools[n.tool][2],stroke:"currentColor","stroke-width":1.8,fill:"none","stroke-linejoin":"round","stroke-linecap":"round"}));
    icon.append(drawing);
    const label=elem("span",undefined,"caption");
    label.append(elem("b",human(n.id)),elem("small",human(n.tool)+(status?" · "+status:n.when?" · if":"")));
    if(!compact||n.tool==="approval") button.append(icon);
    button.append(label);
    button.onclick=()=>{select(n.id);if(window.innerWidth>820) box.querySelector('[aria-pressed="true"]').focus({preventScroll:true})};
    box.append(button);
  }
}
function populate(){
  dirty=false;
  const item=find(active);
  $("nodeId").value=item.id;
  $("tool").value=item.tool;
  $("description").textContent=tools[item.tool][0];
  $("args").value=stringify(item.args||{});
  $("when").value=item.when?stringify(item.when):"";
  $("settings").open=!!(item.when||item.retries||item.join==="settled");
  $("join").value=item.join||"all";
  $("retries").value=item.retries||0;
  $("remove").disabled=flow.nodes.length===1;
  $("edges").replaceChildren();
  for(const node of flow.nodes){
    if(node.id===active) continue;
    const label=elem("label"),check=elem("input");
    check.type="checkbox";
    check.value=node.id;
    check.checked=(item.needs||[]).includes(node.id);
    label.append(check,node.id);
    $("edges").append(label);
  }
  if(flow.nodes.length===1) $("edges").append(elem("small","Add another node to connect it."));
  const output=run?.outputs[active]??run?.nodes[active]?.request??run?.nodes[active]?.error;
  $("output").hidden=output===undefined;
  $("outputJSON").textContent=output===undefined?"":stringify(output);
  $("saveResult").hidden=run?.nodes[active]?.status!=="done";
  $("nodePanel").scrollTop=0;
}
function rewrite(expr,old,id){
  if(!expr||typeof expr!=="object") return;
  if(typeof expr.$ref==="string"){
    const parts=expr.$ref.split(".");
    if(parts[0]==="nodes"&&parts[1]===old){
      parts[1]=id;expr.$ref=parts.join(".");
    }
  }else Object.values(expr).forEach(v=>rewrite(v,old,id));
}
async function apply(){
  if(!dirty) return;
  const id=$("nodeId").value.trim();
  const updated=structuredClone(flow);
  const node={
    id, tool:$("tool").value,
    args:JSON.parse($("args").value),
    needs:[...$("edges").querySelectorAll("input:checked")].map(el=>el.value)
  };
  if($("when").value.trim()) node.when=JSON.parse($("when").value);
  if($("join").value!=="all") node.join=$("join").value;
  if($("retries").value!=="0") node.retries=Number($("retries").value);
  updated.nodes[updated.nodes.findIndex(n=>n.id===active)]=node;
  if(active!==id) for(const n of updated.nodes){
    if(n.needs) n.needs=n.needs.map(k=>k===active?id:k);
    rewrite(n.args,active,id);
    rewrite(n.when,active,id);
  }
  await api("validate",{flow:updated});
  flow=updated;active=id;
  resetRun();populate();graph();
}
function historyPanel(){
  const panel=$("activity");
  panel.replaceChildren();
  $("history").replaceChildren();
  $("downloads").hidden=!run;
  if(!run){ panel.append(elem("p","Run the workflow to inspect outputs and decisions."));return; }
  const current=run.nodes[run.current];
  panel.append(elem("h2",run.status==="waiting"?"Approval required":human(run.status)));
  if(run.status==="waiting"){
    panel.append(elem("p",current.request.message));
    if(current.request.preview!==null) panel.append(elem("pre",stringify(current.request.preview)));
    const row=elem("div",undefined,"row");
    const reject=elem("button","Reject","danger"), approve=elem("button","Approve","primary");
    reject.onclick=()=>resume("reject");approve.onclick=()=>resume("approve");
    row.append(reject,approve);panel.append(row);
  }else if(run.status==="failed"){
    panel.append(elem("p",current.error));
    const retry=elem("button","Retry "+run.current);
    retry.onclick=()=>resume("retry");panel.append(retry);
  }else if(run.status==="completed"){
    panel.append(elem("p","Select a step below to view its result, or download all outputs."));
  }
  for(const event of run.history){
    const item=elem("li"),button=elem("button");
    button.append(elem("span",event.node),elem("small",event.status+" · "+event.at.slice(11,19)));
    button.title=event.at;
    button.onclick=()=>select(event.node);
    item.append(button);
    if(event.detail) item.append(elem("p",event.detail));
    $("history").append(item);
  }
  $("runPanel").scrollTop=0;
}
function inspect(result){
  run=result;active=run.current||run.history.at(-1).node;
  populate();historyPanel();graph();tab("run",true);
}
function resume(action){
  perform(async()=>{
    if(dirty) throw Error("Apply node edits and start a new run before continuing.");
    inspect(await api("resume",{id:run.id,checksum:run.checksum,action,node:run.current}));
  });
}
function load(workflow,data){
  flow=structuredClone(workflow);
  $("name").value=flow.name||"";
  if(arguments.length===2) $("data").value=stringify(data);
  resetRun();active=flow.nodes[0].id;populate();graph();tab("node");
}
for(const tool of Object.keys(tools)) $("tool").add(new Option(human(tool),tool));
for(const id of ["node","input","run"]) $(id+"Tab").onclick=()=>tab(id);
$("name").oninput=()=>{flow.name=$("name").value;resetRun();graph()};
$("tool").onchange=()=>{
  $("args").value=stringify(tools[$("tool").value][1]);
  $("description").textContent=tools[$("tool").value][0];
};
$("nodePanel").oninput=()=>{dirty=true;$("summary").textContent="Unapplied edits"};
$("data").oninput=()=>{resetRun();graph()};
$("apply").onclick=()=>perform(async()=>{await apply();message("Node saved.")});
$("validate").onclick=()=>perform(async()=>{
  await apply();
  const result=await api("validate",{flow});
  message("Valid workflow. Execution order: "+result.order.join(" → "));
});
$("run").onclick=()=>perform(async()=>{
  await apply();
  inspect(await api("run",{flow,data:JSON.parse($("data").value)}));
});
$("add").onclick=()=>perform(async()=>{
  await apply();
  let number=1;
  while(find("step_"+number)) number++;
  const next={id:"step_"+number,tool:"record",args:{},needs:[active]};
  const updated={...flow,nodes:[...flow.nodes,next]};
  await api("validate",{flow:updated});
  flow=updated;resetRun();select(next.id);
  if(window.innerWidth>820) $("graph").querySelector('[aria-pressed="true"]').scrollIntoView({block:"nearest",inline:"nearest"});
  requestAnimationFrame(()=>$("nodeId").select());
});
$("remove").onclick=()=>perform(async()=>{
  if(flow.nodes.length<2||!confirm("Remove this node and its connections?")) return;
  const updated=structuredClone(flow);
  updated.nodes=updated.nodes.filter(n=>n.id!==active);
  for(const n of updated.nodes) if(n.needs) n.needs=n.needs.filter(dep=>dep!==active);
  try{await api("validate",{flow:updated})}
  catch(e){ throw Error("Remove references to this node first. "+e.message) }
  load(updated);
});
$("reset").onclick=()=>perform(async()=>{if(confirm("Restore the starting workflow and input?")) load(seed.flow,seed.data)});
$("export").onclick=()=>perform(async()=>{await apply();download("workflow.json",flow)});
$("checkpoint").onclick=()=>download("checkpoint.json",rawState,true);
$("results").onclick=()=>download("outputs.json",run.outputs);
$("saveResult").onclick=()=>download(active+".json",run.outputs[active]);
$("import").onclick=()=>{importType="workflow";$("file").click()};
$("loadData").onclick=()=>{importType="data";$("file").click()};
$("file").onchange=()=>{
  const file=$("file").files[0];$("file").value="";
  if(!file)return;
  perform(async()=>{
    if(file.size>1048576) throw Error("Select JSON up to 1 MiB.");
    const obj=JSON.parse(await file.text());
    if(importType==="data"){
      $("data").value=stringify(obj);resetRun();graph();tab("input");
    }else{
      await api("validate",{flow:obj});load(obj);
    }
  });
};
new ResizeObserver(graph).observe($("scroll"));
perform(async()=>{seed=await api("seed");load(seed.flow,seed.data)});
