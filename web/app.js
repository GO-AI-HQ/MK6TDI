"use strict";
const $=id=>document.getElementById(id);
const node=(tag,text,cls)=>{const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e};
let all=[];
async function api(path,options){const r=await fetch(path,options);if(!r.ok){let detail;try{const body=await r.json();detail=typeof body.detail==="string"?body.detail:Array.isArray(body.detail)?body.detail.map(x=>x.loc.slice(1).join(" ")+": "+x.msg).join("; "):null}catch(_){}throw Error(detail||"The request could not be completed. Please try again.")}return r.json()}
function draw(){
 const observations=all.filter(r=>!["vehicle","catalog","fitment","costquote"].includes(r.kind));
 const miles=all.filter(x=>x.mileage!==null).sort((a,b)=>b.date.localeCompare(a.date)||b.id-a.id);
 $("odometer").textContent=miles.length?miles[0].mileage.toLocaleString()+" mi":"—";
 const metrics=[["Stored scans",all.filter(x=>x.kind==="scan").length],["Fault records",all.filter(x=>x.kind==="fault").length],["Recordings",all.filter(x=>x.kind==="chart").length],["Manual measurements",all.filter(x=>x.kind==="telemetry").length],["Recorded service costs","$"+all.filter(x=>x.kind==="maintenance").reduce((a,b)=>a+(b.cost||0),0).toFixed(2)]];
 $("metrics").replaceChildren(...metrics.map(([k,v])=>{const e=node("div","","metric");e.append(node("span",k,"eyebrow"),node("strong",v));return e}));
 $("ledger").replaceChildren(...(observations.length?observations.map(r=>{const e=node("article","","row");e.append(node("div",r.kind+" / "+r.confidence,"tag"),node("strong",r.title),node("p",r.date+(r.mileage!==null?" · "+r.mileage.toLocaleString()+" mi":"")+(r.code?" · "+r.code:"")+(r.value!==null?" · "+r.value+" "+(r.unit||""):"")+(r.cost!==null?" · $"+r.cost.toFixed(2):""),"muted"),node("p",r.condition,"muted"),node("div",r.kind==="chart"?"Original CSV preserved. Open the saved chart above.":r.notes,"note"));return e}):[node("p","No records entered yet.","muted")]));
 const groups=new Map();for(const r of all.filter(x=>x.kind==="telemetry"&&x.confidence==="confirmed")){const k=JSON.stringify([r.title,r.unit,r.condition]);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r)}
 $("trends").replaceChildren();for(const [k,rs] of groups){const [title,unit,condition]=JSON.parse(k);rs.sort((a,b)=>a.date.localeCompare(b.date)||a.id-b.id);const e=node("div","","row");e.append(node("strong",title+" ("+unit+")"),node("p",condition,"muted"),node("p",rs.map(r=>r.date+": "+r.value).join(" → "),"note"));if(rs.length>1){const ns="http://www.w3.org/2000/svg",s=document.createElementNS(ns,"svg"),line=document.createElementNS(ns,"polyline"),min=Math.min(...rs.map(r=>r.value)),max=Math.max(...rs.map(r=>r.value));s.setAttribute("viewBox","0 0 600 110");s.setAttribute("aria-label","Measurement trend");line.setAttribute("points",rs.map((r,i)=>(10+i*580/(rs.length-1))+","+(100-(r.value-min)*90/(max-min||1))).join(" "));line.setAttribute("fill","none");line.setAttribute("stroke","#90d6dc");line.setAttribute("stroke-width","3");s.append(line);e.append(s)}$("trends").append(e)}if(!groups.size)$("trends").append(node("p","No confirmed measurements yet.","muted"))
}
async function refresh(){all=await api("/api/records");draw();await renderDiagnostics();const a=await api("/api/assessment");$("assessment").replaceChildren(...(a.length?a.map(x=>{const e=node("div","","row");e.append(node("div",x.priority,"tag"),node("p",x.text));return e}):[node("p","No rule-based findings yet. This does not mean the vehicle is fault-free.","muted")]))}
$("record").elements.date.value=localDate();
$("record").addEventListener("submit",async e=>{e.preventDefault();const form=e.currentTarget,d=Object.fromEntries(new FormData(form));for(const k of ["mileage","value","cost"])d[k]=d[k]===""?null:Number(d[k]);for(const k of ["code","unit"])if(!d[k])d[k]=null;try{await api("/api/records",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d)});$("message").textContent="Record saved.";await refresh()}catch(err){$("message").textContent=err.message}});
$("scanfile").addEventListener("change",async e=>{const f=e.target.files[0];if(!f)return;if(f.size>50000){$("message").textContent="File exceeds 50 KB; split the scan into sections.";return}$("record").elements.notes.value=await f.text();$("kind").value="scan"});
$("lookup").addEventListener("submit",async e=>{e.preventDefault();const code=new FormData(e.currentTarget).get("code").trim();try{const x=await api("/api/fault/"+encodeURIComponent(code));$("fault").replaceChildren(node("h3",x.code));if(x.local){$("fault").append(node("p",x.local.title));for(const check of x.local.checks)$("fault").append(node("p","• "+check));const a=node("a","Reference");a.href=x.local.source;a.target="_blank";a.rel="noopener noreferrer";$("fault").append(a)}else $("fault").append(node("p","No local entry."));$("fault").append(node("p","OpenVAG: "+x.upstream_status,"muted"));if(x.upstream)$("fault").append(node("pre",JSON.stringify(x.upstream,null,2)))}catch(err){$("fault").replaceChildren(node("p",err.message))}});
$("export").addEventListener("click",()=>{const u=URL.createObjectURL(new Blob([JSON.stringify(all,null,2)],{type:"application/json"})),a=document.createElement("a");a.href=u;a.download="mechanic-private-backup.json";a.click();URL.revokeObjectURL(u)});
refresh().catch(err=>{$("message").textContent=err.message});

function renderChart(x){
 const s=x.summary;
 renderPlot(s);
 const host=$("chartsummary");host.replaceChildren(node("h3",s.samples+" samples / "+(s.duration_ms/1000).toFixed(2)+" sec"));
 if(s.profile){const p=s.profile;host.append(node("p","Profile candidate: "+(p.profile_candidate||"Unknown")+" · "+p.mapped_channels+" mapped channels","muted"));for(const w of p.warnings)host.append(node("p",w,"muted"))}
 for(const [name,v] of Object.entries(s.channels)){const e=node("div","","row");e.append(node("strong",name),node("p",v.numeric_samples?"Min "+v.min+" · Mean "+v.mean.toFixed(3)+" · Max "+v.max+" · Missing "+v.missing_or_nonnumeric:"No numeric samples","muted"));if(s.profile){const m=s.profile.channels.find(x=>x.raw_label===name)?.mapping;if(m)e.append(node("p",m.system+" · "+(m.expected_unit||"unit unknown")+" ("+m.unit_status+")"+(m.component?" · "+m.component:""),"muted"))}host.append(e)}
 if(s.profile)for(const [name,v] of Object.entries(s.profile.paired_comparisons))host.append(node("p",name+": mean absolute difference "+v.mean_absolute_error.toFixed(3)+" · "+v.paired_samples+" paired samples","muted"));
 for(const warning of s.warnings)host.append(node("p",warning,"muted"));
}
let activeChartId=null,chartRequest=0;
async function openSavedChart(id){
 const request=++chartRequest,host=$("chartplot");
 activeChartId=String(id);
 for(const button of $("chartlist").querySelectorAll("button"))button.setAttribute("aria-pressed",String(button.dataset.chartId===activeChartId));
 host.replaceChildren(node("p","Loading recorded telemetry…","muted"));
 try{
  const data=await api("/api/charts/"+encodeURIComponent(id));
  if(request!==chartRequest)return;
  renderChart(data);
 }catch(e){
  if(request!==chartRequest)return;
  host.replaceChildren(node("p","Telemetry graph unavailable: "+e.message));
  $("chartmessage").textContent=e.message;
 }
}
async function chartList(){
 const items=await api("/api/charts");
 $("chartlist").replaceChildren(...items.map(r=>{
  const b=node("button",r.date+" · "+r.title);b.type="button";
  b.dataset.chartId=String(r.id);b.setAttribute("aria-pressed",String(b.dataset.chartId===activeChartId));
  b.addEventListener("click",()=>openSavedChart(r.id));return b;
 }));
 if(!items.length){$("chartplot").replaceChildren(node("p","No recordings yet. Import a CSV to view telemetry.","muted"));return}
 if(!items.some(r=>String(r.id)===activeChartId))await openSavedChart(items[0].id);
}
$("chartimport").elements.date.value=localDate();
$("chartimport").addEventListener("submit",async e=>{e.preventDefault();const f=e.currentTarget.elements;try{if(f.file.files[0].size>50000)throw Error("Chart exceeds 50 KB");const x=await api("/api/charts",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({date:f.date.value,title:f.title.value,condition:f.condition.value,csv:await f.file.files[0].text()})});activeChartId=String(x.id);++chartRequest;renderChart(x);$("chartmessage").textContent=x.duplicate?"Already imported.":"Imported.";await chartList();await refresh()}catch(err){$("chartmessage").textContent=err.message}});
chartList().catch(e=>{$("chartmessage").textContent=e.message});

async function showOpenVAG(){try{const s=await api("/api/integrations/openvag");const e=$("openvagstatus");e.replaceChildren(node("p","OpenVAG: "+s.status+(s.mode?" · "+s.mode:"")));if(s.counts)e.append(node("pre",JSON.stringify(s.counts,null,2)));if(s.status!=="available")e.append(node("p","Reference corpus not available. Local fault notes remain accessible; unavailable is not the same as no fault.","muted"));}catch(err){$("openvagstatus").textContent=err.message}}
$("componentlookup").addEventListener("submit",async e=>{e.preventDefault();const id=new FormData(e.currentTarget).get("identifier").trim();const host=$("componentresult");try{const x=await api("/api/components/"+encodeURIComponent(id));host.replaceChildren(node("p",x.status),node("p",x.caution,"muted"));if(x.data)host.append(node("pre",JSON.stringify(x.data,null,2)))}catch(err){host.textContent=err.message}});
showOpenVAG();

function localDate(){const d=new Date();return [d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-")}
const formatNumber=v=>v===null||v===undefined?"—":Number(v).toLocaleString(undefined,{maximumFractionDigits:3});
async function renderDiagnostics(){
 const host=$("diagnostics");
 try{
  const d=await api("/api/diagnostics");
  host.replaceChildren(node("p",d.disclaimer,"muted"),node("p",d.chart_count+" saved recordings · "+d.numeric_recording_samples+" parsed samples","muted"));
  for(const c of Object.values(d.controller_identities||{})){
   host.append(node("p","Controller "+c.module+" · "+c.description+" · "+c.software_number+" / "+c.software_version,"muted"));
  }
  for(const cluster of d.fault_event_clusters||[]){
   host.append(node("p","Shared fault mileage "+cluster.event_odometer_km+" km · modules "+cluster.modules.join(", "),"tag"),node("p",cluster.caution,"muted"));
  }
  for(const session of d.recording_analysis||[]){
   const detail=node("details","");detail.append(node("summary",session.title+" · "+session.samples+" samples"),node("p",session.condition,"muted"));
   for(const [name,metric] of Object.entries(session.metrics)){
    detail.append(node("strong",name.replaceAll("_"," ")),node("pre",JSON.stringify(metric,null,2),"note"));
   }
   host.append(detail);
  }
  if(d.invalid_chart_ids.length)host.append(node("p","Unreadable chart records: "+d.invalid_chart_ids.join(", "),"tag"));
  for(const c of d.components){
   const e=node("article","","row");e.append(node("div",c.priority+" · "+c.status,"tag"),node("h3",c.component),node("p",c.assessment));
   if(c.evidence.length){
    const details=node("details","");details.append(node("summary","Evidence ("+c.evidence.length+")"));
    for(const v of c.evidence){
     const label=v.parameter||v.code||v.title;
     let desc=v.type+" · "+v.date+" · "+v.confidence+" · record "+v.record_id;
     if(v.type==="chart channel")desc+=" · min "+formatNumber(v.min)+" / mean "+formatNumber(v.mean)+" / max "+formatNumber(v.max)+" "+(v.unit||"(raw units)")+" · "+v.unit_status+" · "+v.numeric_samples+"/"+v.samples+" numeric samples"+(v.condition?" · "+v.condition:"");
     if(v.type==="paired comparison")desc+=" · mean absolute error "+formatNumber(v.mean_absolute_error)+" · "+v.paired_samples+" paired samples";
     if(v.type==="reported quote")desc+=" · quoted $"+formatNumber(v.cost);
     details.append(node("strong",label),node("p",desc,"muted"));
    }
    e.append(details);
   }else e.append(node("p","No matching stored evidence.","muted"));
   const ul=node("ul","");for(const check of c.next_checks)ul.append(node("li",check));e.append(ul);
   for(const ref of c.references){const a=node("a","Reference ↗");a.href=ref;a.target="_blank";a.rel="noopener noreferrer";e.append(a,document.createTextNode(" "))}
   host.append(e);
  }
 }catch(e){host.textContent="Assessment unavailable: "+e.message}
}
function renderPlot(s){
 const host=$("chartplot");host.replaceChildren(node("h3","Interactive telemetry explorer"));
 const channels=s.channel_order.filter(n=>s.channels[n].numeric_samples>0);
 if(!channels.length){host.append(node("p","No numeric channels to plot.","muted"));return}
 const select=node("select","");select.setAttribute("aria-label","Primary measurement");
 const compare=node("select","");compare.setAttribute("aria-label","Comparison measurement");
 function option(select,value,label){const o=node("option",label);o.value=value;select.append(o)}
 const unit=n=>s.profile?.channels.find(x=>x.raw_label===n)?.mapping?.expected_unit||null;
 const desc=n=>s.profile?.channels.find(x=>x.raw_label===n)?.mapping?.id||n;
 for(const n of channels)option(select,n,desc(n));
 option(compare,"","No comparison");for(const n of channels)option(compare,n,desc(n));
 const boostA=channels.find(n=>desc(n)==="boost_actual"),boostB=channels.find(n=>desc(n)==="boost_requested");
 if(boostA&&boostB){select.value=boostA;compare.value=boostB}
 const controls=node("div","","pair");const l1=node("label","Primary channel"),l2=node("label","Comparison channel");l1.append(select);l2.append(compare);controls.append(l1,l2);host.append(controls);
 const chart=node("div","","plot-area"),readout=node("p","","muted");host.append(chart);
 const slider=node("input","");slider.type="range";slider.min="0";slider.max=String(s.samples-1);slider.value="0";slider.step="1";
 const label=node("label","Sample cursor");label.append(slider);host.append(label,readout);
 const ns="http://www.w3.org/2000/svg";
 function el(tag,attrs={},text){const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;return e}
 function drawPlot(){
  chart.replaceChildren();
  const chosen=[select.value,...(compare.value&&compare.value!==select.value?[compare.value]:[])];
  const together=chosen.length===2&&unit(chosen[0])&&unit(chosen[0])===unit(chosen[1]);
  const groups=together?[chosen]:chosen.map(n=>[n]);
  const t0=s.timestamps_ms[0],duration=Math.max(1,s.timestamps_ms.at(-1)-t0),x=t=>54+(t-t0)/duration*650;
  for(const group of groups){
   const indexes=group.map(n=>s.channel_order.indexOf(n));
   const vals=s.series.flatMap(r=>indexes.map(i=>r[i])).filter(Number.isFinite);
   let min=Math.min(...vals),max=Math.max(...vals);if(max===min){min-=1;max+=1}
   const y=v=>165-(v-min)/(max-min)*135;
   const svg=el("svg",{viewBox:"0 0 730 205",role:"img","aria-label":group.map(desc).join(" versus ")+" time series"});
   for(let i=0;i<=4;i++){const v=min+(max-min)*i/4,yy=y(v);svg.append(el("line",{x1:54,x2:704,y1:yy,y2:yy,stroke:"#344457"}),el("text",{x:49,y:yy+4,"text-anchor":"end",fill:"#a0adbf","font-size":10},formatNumber(v)))}
   for(let i=0;i<=4;i++){const xx=54+650*i/4;svg.append(el("text",{x:xx,y:185,"text-anchor":"middle",fill:"#a0adbf","font-size":10},(duration*i/4000).toFixed(1)+"s"))}
   for(let g=0;g<indexes.length;g++){const index=indexes[g],color=g?"#f4c987":"#90d6dc";let path="",started=false;for(let i=0;i<s.samples;i++){const v=s.series[i][index];if(!Number.isFinite(v)){started=false;continue}path+=(started?"L":"M")+x(s.timestamps_ms[i]).toFixed(2)+","+y(v).toFixed(2);started=true}svg.append(el("path",{d:path,fill:"none",stroke:color,"stroke-width":1.8,"stroke-linejoin":"round"}))}
   const i=Number(slider.value),xx=x(s.timestamps_ms[i]);svg.append(el("line",{x1:xx,x2:xx,y1:27,y2:165,stroke:"#e5eaf1","stroke-dasharray":"4 3"}));
   for(let g=0;g<indexes.length;g++){const v=s.series[i][indexes[g]];if(Number.isFinite(v))svg.append(el("circle",{cx:xx,cy:y(v),r:4,fill:g?"#f4c987":"#90d6dc"}))}
   chart.append(node("p",group.map((n,i)=>(i===0?"Cyan: ":"Amber: ")+desc(n)+" ["+(unit(n)||"raw units")+"]").join(" · "),"muted"),svg);
  }
  const i=Number(slider.value);
  readout.textContent="Sample "+(i+1)+" / "+s.samples+" · "+((s.timestamps_ms[i]-t0)/1000).toFixed(3)+" s · "+chosen.map(n=>desc(n)+": "+formatNumber(s.series[i][s.channel_order.indexOf(n)])+" "+(unit(n)||"")).join(" · ");
 }
 select.addEventListener("change",drawPlot);compare.addEventListener("change",drawPlot);slider.addEventListener("input",drawPlot);drawPlot();
 host.append(node("p","Recorded samples only; missing values break lines. Expected units are not encoded in CSV. Different or unknown units use separate axes.","muted"));
}

async function renderRepositories(){
 const host=$("repositories");
 try{
  const result=await api("/api/integrations");
  host.replaceChildren(node("p",result.scope,"muted"));
  for(const r of result.repositories){
   const e=node("article","","row"),a=node("a",r.name);
   a.href=r.source;a.target="_blank";a.rel="noopener noreferrer";
   e.append(a,node("div",r.integration+" · "+r.runtime,"tag"),node("p",r.capability),node("p","Dependency: "+r.dependency,"muted"),node("p","Pinned: "+r.revision.slice(0,12),"muted"));
   if(r.runtime_validation?.checked_at)e.append(node("p","Runtime checked: "+r.runtime_validation.checked_at+" · "+(r.runtime_validation.verified_reads?.length||r.runtime_validation.checks?.length||0)+" checks · no vehicle data","muted"));
   if(r.offline_example){
    const details=node("details"),summary=node("summary","Open offline tool"),form=node("form"),label=node("label","Input (synthetic example; replace only with data you are authorized to use)"),input=node("textarea"),button=node("button","Run offline preview"),output=node("div");
    input.value=JSON.stringify(r.offline_example,null,2);input.rows=8;input.maxLength=60000;input.required=true;
    label.append(input);form.append(label,button);details.append(summary,node("p",r.dependency,"muted"),form,output);
    form.addEventListener("submit",async event=>{
     event.preventDefault();button.disabled=true;output.replaceChildren(node("p","Running offline preview…"));
     try{const value=JSON.parse(input.value),result=await api("/api/integrations/offline/"+encodeURIComponent(r.name),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(value)});output.replaceChildren(node("p",result.notice,"muted"),node("pre",JSON.stringify(result.result,null,2)));}
     catch(error){output.replaceChildren(node("p",error.message));}finally{button.disabled=false;}
    });
    e.append(details);
   }
   host.append(e);
  }
 }catch(err){host.textContent=err.message}
}
$("labelpreview").addEventListener("submit",async e=>{
 e.preventDefault();const host=$("labelresults");
 try{
  const result=await api("/api/labels/preview",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(Object.fromEntries(new FormData(e.currentTarget)))});
  host.replaceChildren(node("p",result.fields.length+" candidate fields · "+result.conflicts.length+" conflicts · "+result.unsupported_lines.length+" unsupported lines"));
  for(const warning of result.warnings)host.append(node("p",warning,"muted"));
  if(result.conflicts.length)host.append(node("p","Conflicting fields excluded: "+result.conflicts.join(", ")));
  for(const field of result.fields)host.append(node("p",field.block+" — "+field.label+(field.context?" · "+field.context:"")));
 }catch(err){host.textContent=err.message}
});
renderRepositories();
async function showLabelBundle(){
 try{
  const profiles=await api("/api/profiles"),host=$("labelbundlestatus");host.replaceChildren();
  for(const profile of Object.values(profiles)){
   const pack=profile.label_bundle?.application;if(!pack)continue;
   host.append(node("p",pack.name+" · "+pack.description_count+" descriptions · "+(pack.controller_identity_matches?"recorded controller matched":"controller identity needs review")),node("p",pack.applicability,"muted"));
  }
 }catch(err){$("labelbundlestatus").textContent=err.message}
}
$("labeldownload").addEventListener("click",async e=>{
 const button=e.currentTarget;button.disabled=true;
 try{
  const data=await api("/api/labels/bundle"),url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"})),a=node("a","");
  a.href=url;a.download="mechanic-controller-labels.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }catch(err){$("labelbundlestatus").textContent=err.message}finally{button.disabled=false}
});
showLabelBundle();
$("validateruntimes").addEventListener("click",async e=>{
 const button=e.currentTarget;button.disabled=true;$("runtimemessage").textContent="Checking installed simulators and offline workers…";
 try{await api("/api/integrations/validate",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});await renderRepositories();$("runtimemessage").textContent="Runtime checks completed. These results do not establish vehicle or controller compatibility."}
 catch(err){$("runtimemessage").textContent=err.message}finally{button.disabled=false}
});

let repairWork=null;
const moneyCents=c=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(c/100);
async function renderRepair(){
 const host=$("repairplan");
 try{
  const d=await api("/api/repair");repairWork=d.work_order;
  renderRockAuto(d.rockauto);
  host.replaceChildren(node("p",repairWork.caution,"muted"),node("p",repairWork.catalog_applicability,"tag"));
  for(const task of repairWork.tasks){
   const e=node("article","","row");
   e.append(node("div",task.priority,"tag"),node("strong",task.title),node("p",task.inspection),node("p","Validation: "+task.validation,"muted"),node("p","Evidence records: "+task.evidence_ids.join(", "),"muted"));
   host.append(e);
  }
  for(const part of repairWork.parts){
   const e=node("article","","row");e.append(node("strong",part.part),node("p",part.references.join(" · ")||"Confirm exact specification"),node("p",part.fitment,"muted"),node("p",part.condition));
   for(const url of part.sources){const a=node("a","Reference ↗");a.href=url;a.target="_blank";a.rel="noopener noreferrer";e.append(a,document.createTextNode(" "))}
   host.append(e);
  }
  host.append(node("h3","Supplier inquiry list"));
  for(const s of repairWork.suppliers){const a=node("a",s.name+" — "+s.price_status);a.href=s.url;a.target="_blank";a.rel="noopener noreferrer";const p=node("p","");p.append(a,document.createTextNode(" · "+s.availability_status+(s.note?" · "+s.note:"")));host.append(p)}
  host.append(node("h3","Labor overlap"),node("p",repairWork.labor_overlap.caution,"muted"));
  const qhost=$("repairquotes");qhost.replaceChildren(node("p",d.quotes.caution,"muted"));
  for(const [scope,quotes] of Object.entries(d.quotes.by_scope)){
   qhost.append(node("h3",d.quotes.scope_labels[scope]));
   for(const q of quotes){const e=node("article","","row");e.append(node("strong",q.supplier+" · "+moneyCents(q.cash_due_cents)),node("p",q.date+" · "+q.fitment+" · "+q.condition+" · "+q.availability),node("p","Conditional net after refund: "+moneyCents(q.net_if_full_stated_refund_cents)),node("p",q.potential_overlap_saving_cents===null?"Overlap not entered":"Labor difference: "+moneyCents(q.potential_overlap_saving_cents)+" ("+q.overlap_status+")"),node("p","Warranty: "+(q.warranty||"unknown")+" · "+q.source,"muted"),node("p",q.notes));qhost.append(e)}
  }
  for(const q of d.quotes.historical_unitemized){qhost.append(node("p","Historical, unitemized: "+q.title+" · "+(q.cost===null?"unknown":moneyCents(Math.round(q.cost*100)))+" · not directly comparable","muted"))}
  const charts=await api("/api/charts"),form=$("repaircompare");
  for(const key of ["before_id","after_id"]){const sel=form.elements[key];sel.replaceChildren();for(const chart of charts){const o=node("option",chart.date+" · "+chart.title);o.value=String(chart.id);sel.append(o)}}
 }catch(err){host.textContent=err.message}
}
$("repairquote").elements.date.value=localDate();
$("repairquote").addEventListener("submit",async e=>{
 e.preventDefault();const form=e.currentTarget,p=Object.fromEntries(new FormData(form));
 for(const k of Object.keys(p).filter(k=>k.endsWith("_cents"))){if(p[k]===""){if(k==="standalone_labor_cents"){p[k]=null;continue}return}p[k]=Math.round(Number(p[k])*100)}
 p.overlap_confirmed_by_shop=p.overlap_confirmed_by_shop==="true";
 try{const q=await api("/api/repair/quotes",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(p)});$("repairquotemessage").textContent="Saved quote · cash due "+moneyCents(q.cash_due_cents);await renderRepair();await refresh()}catch(err){$("repairquotemessage").textContent=err.message}
});
$("workorderdownload").addEventListener("click",()=>{
 if(!repairWork)return;
 const lines=[repairWork.title,repairWork.caution,"",...repairWork.tasks.flatMap(t=>[t.priority+" — "+t.title,t.inspection,"Validation: "+t.validation,"Evidence: "+t.evidence_ids.join(", "),"References: "+t.references.join(" "),t.authorization,""]),"Candidate parts — confirm fitment:",...repairWork.parts.flatMap(p=>[p.part+": "+p.references.join(", "),p.fitment,p.condition,p.sources.join(" "),""]),repairWork.labor_overlap.caution];
 const url=URL.createObjectURL(new Blob([lines.join("\n")],{type:"text/plain;charset=utf-8"})),a=document.createElement("a");a.href=url;a.download="mechanic-proposed-work-order.txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
$("repaircompare").addEventListener("submit",async e=>{
 e.preventDefault();const p=new URLSearchParams(new FormData(e.currentTarget)),host=$("repaircomparison");
 try{const result=await api("/api/repair/compare?"+p.toString());host.replaceChildren(node("p",result.caution,"muted"));for(const c of result.channels)host.append(node("p",c.raw_label+": "+formatNumber(c.before_mean)+" → "+formatNumber(c.after_mean)+" (delta "+formatNumber(c.delta)+")"))}catch(err){host.textContent=err.message}
});
renderRepair();

function renderRockAuto(s){
 const form=$("rockautolookup");
 $("rockautostatus").replaceChildren(node("p",s.status,"tag"),node("p",s.price_status,"muted"),node("p",s.caution,"muted"));
 if(s.last_checked_at)$("rockautostatus").append(node("p","Last request: "+s.last_checked_at+(s.last_success_at?" · last success: "+s.last_success_at:""),"muted"));
 const select=form.elements.part_number;select.replaceChildren();
 for(const part of s.part_numbers){const o=node("option",part);o.value=part;select.append(o)}
 form.querySelector("button").disabled=!(s.automated_lookup_enabled??s.status.startsWith("configured"));
}
$("rockautolookup").addEventListener("submit",async e=>{
 e.preventDefault();const form=e.currentTarget,host=$("rockautoresults"),button=form.querySelector("button");
 button.disabled=true;
 try{
  const d=await api("/api/repair/rockauto/lookup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(Object.fromEntries(new FormData(form)))});
  host.replaceChildren(node("p",d.status,"tag"),node("p",d.caution,"muted"));
  if(d.status==="results"||d.status==="no results returned"){
   $("rockautostatus").firstElementChild.textContent="Live catalog lookup responded in this session";
   if(d.retrieved_at)host.append(node("p","Retrieved: "+d.retrieved_at,"muted"));
  }else if(d.status==="unavailable"){
   $("rockautostatus").firstElementChild.textContent="Latest catalog lookup unavailable";
  }
  for(const r of d.listings){const entry=node("article","","row");entry.append(node("strong",r.manufacturer+" "+r.part_number),node("p",r.description),node("p","Price and stock unverified · "+r.fitment,"muted"));
   for(const url of [r.catalog_url,r.detail_url]){if(url){const a=node("a","Catalog reference ↗");a.href=url;a.target="_blank";a.rel="noopener noreferrer";entry.append(a,document.createTextNode(" "))}}
   host.append(entry);
  }
 }catch(err){host.textContent=err.message}finally{button.disabled=false}
});
