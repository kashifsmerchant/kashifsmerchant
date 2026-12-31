function fixture(params) {
 const cases=[];
 for(let d=0;d<5;d++) for(let i=0;i<params.arrivals;i++) {
  const n=d*params.arrivals+i+1;
  const complex=(n*7%11)<4;
  const exception=((n*13+7)%100)<params.exceptionRate;
  const severity=exception?"Requires exception":complex?"Complex":"Routine";
  cases.push({id:"WR-"+String(n).padStart(3,"0"),arrival:d*1440+540+Math.floor(i*455/params.arrivals)+(n*19%Math.max(1,Math.min(12,Math.floor(455/params.arrivals)))),complex,exception,severity,detect:(n*37+11)%100,reworkRisk:(n*17+9)%100});
 }
 return cases;
}

function simulate(params,cases=fixture(params), days=5) {
 const horizon=(days-1)*1440+1020;
 const names=["Intake","Triage","Review","Exception desk","Approval","Fulfillment"];
 const staffing=[1,1,params.reviewers,params.exceptionStaff,params.approval?1:0,1];
 const stages=names.map((name,i)=>({name,staff:staffing[i],queue:[],workers:Array(staffing[i]).fill(null),busy:0,done:0,wait:0,waitCount:0,maxQueue:0,arrival:0}));
 const work=cases.map(c=>({...c,trace:[],status:"Scheduled",completed:null,escaped:false,reworked:false,exceptionResolved:false}));
 const scheduled=work.map(c=>({i:0,ready:c.arrival,c})).sort((a,b)=>a.ready-b.ready);
 const handoff=(i,c,t)=>{let next;
  if(i===2){const limit=Math.max(0,Math.min(100,params.depth-Math.max(0,params.automation-65)*.75)); if(c.exception&&c.detect<limit&&!c.exceptionResolved)next=3;else {if(c.exception&&!c.exceptionResolved)c.escaped=true;next=params.approval?4:5}}
  else if(i===3){c.exceptionResolved=true;if(!c.reworked&&c.reworkRisk<params.rework){c.reworked=true;next=1}else next=params.approval?4:5}
  else if(i===5){c.completed=t;c.status="Completed";return}
  else next=i+1;
  c.status="Handoff to "+names[next];scheduled.push({i:next,ready:t+params.handoff,c});
 };
 function minutes(i,c){return i===0?Math.max(4,Math.ceil((c.complex?19:15)*(1-params.automation/100))):i===1?(c.complex?13:9):i===2?Math.ceil((c.complex?25:16)*(0.5+params.depth/100*.65)):i===3?(c.complex?35:25):i===4?8:(c.complex?11:7);}
 const queueSeries=[];
 for(let t=0;t<horizon;t++){
  for(let j=scheduled.length-1;j>=0;j--)if(scheduled[j].ready<=t){const {i,ready,c}=scheduled.splice(j,1)[0];stages[i].queue.push({c,ready});c.status="Waiting at "+names[i];stages[i].arrival++}
  const open=t%1440>=540&&t%1440<1020;
  if(open){
   for(const s of stages)s.queue.sort((a,b)=>(params.discipline==="routine"?(a.c.complex||a.c.exception?1:0)-(b.c.complex||b.c.exception?1:0):0)||a.ready-b.ready||a.c.id.localeCompare(b.c.id));
   for(let i=0;i<stages.length;i++){
    const s=stages[i];s.maxQueue=Math.max(s.maxQueue,s.queue.length);
    for(let w=0;w<s.staff;w++){
     if(!s.workers[w]&&s.queue.length){const q=s.queue.shift();const dur=minutes(i,q.c);s.workers[w]={c:q.c,remain:dur,start:t,ready:q.ready};q.c.status="Working at "+s.name;s.wait+=t-q.ready;s.waitCount++;}
     const item=s.workers[w];if(!item)continue;s.busy++;item.remain--;if(item.remain===0){item.c.trace.push({stage:s.name,ready:item.ready,start:item.start,end:t+1,wait:item.start-item.ready,workMinutes:minutes(i,item.c)});s.done++;s.workers[w]=null;handoff(i,item.c,t+1);}
    }
   }
  }
  if(t%1440===1019)queueSeries.push({day:Math.floor(t/1440)+1,completed:work.filter(c=>c.completed!==null).length,backlog:work.filter(c=>c.arrival<=t&&c.completed===null).length});
 }
 const completed=work.filter(c=>c.completed!==null);const times=completed.map(c=>c.completed-c.arrival).sort((a,b)=>a-b);
 const pct=(a,q)=>a.length?a[Math.ceil(q*a.length)-1]:null;
 const median=times.length?times.length%2?times[(times.length-1)/2]:(times[times.length/2-1]+times[times.length/2])/2:null;
 const end=(days-1)*1440+1020;
 const age=work.map(c=>Math.max(0,(c.completed??end)-c.arrival)).sort((a,b)=>a-b);
 const pending=work.filter(c=>c.completed===null);
 const stageResults=stages.map(s=>({name:s.name,staff:s.staff,done:s.done,queue:s.queue.length,active:s.workers.filter(Boolean).length,util:s.staff?Math.round(s.busy/(days*480*s.staff)*100):0,maxQueue:s.maxQueue,meanWait:s.waitCount?Math.round(s.wait/s.waitCount):null,arrived:s.arrival}));
 return {params,completed:completed.length,backlog:pending.length,escaped:completed.filter(c=>c.escaped).length,median,p90:pct(times,.9),tailMin:pct(age,.9),oldestOpen:pending.length?Math.max(...pending.map(c=>Math.max(0,end-c.arrival))):0,avg:times.length?Math.round(times.reduce((a,b)=>a+b,0)/times.length):null,reworked:work.filter(c=>c.reworked).length,staffingMinutes:staffing.reduce((a,b)=>a+b)*days*480,stages:stageResults,queueSeries,cases:work};
}

export {fixture,simulate};