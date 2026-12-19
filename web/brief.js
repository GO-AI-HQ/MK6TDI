"use strict";
let shopBriefData=null;
async function loadShopBrief(){
 const host=$("shopbrief");
 try{
  const d=await api("/api/repair/brief");shopBriefData=d;host.replaceChildren();
  const scan=d.scan,codes=scan.codes.map(c=>c.reported_forms.join(" / ")).join(", ");
  if(d.owner_report)host.append(node("p","Owner report · "+d.owner_report.date+": "+d.owner_report.notes));
  host.append(node("p",scan.status+(scan.captured_on?" · "+scan.captured_on+" · "+scan.source:""),"muted"));
  if(codes)host.append(node("p","Reported codes: "+codes));
  host.append(node("p",scan.note,"muted"));
  const grid=node("div","","care-grid");
  for(const p of d.priorities){
   const card=node("article","","care-column");card.append(node("p",p.priority+" · "+p.component,"eyebrow"),node("h3",p.diagnosis_status),node("p",p.request),node("p",p.evidence_count+" observations · latest "+(p.latest_evidence_date||"unknown"),"muted"));
   const more=node("details","");more.append(node("summary","Why this is on the list"),node("p",p.working_assessment),node("p","Evidence records: "+p.evidence_ids.join(", "),"muted"));card.append(more);grid.append(card);
  }
  if(!d.priorities.length)grid.append(node("p","Add a scan or symptom record to build the inspection request.","muted"));host.append(grid);
  const shortlist=node("details","","catalog-explanation");shortlist.append(node("summary","Parts shortlist & current cost observations"));
  for(const part of d.parts){
   const block=node("section","","care-row");block.append(node("h3",part.label),node("p",part.before_buying,"muted"));
   for(const o of part.candidates){const row=node("p","");row.append(catalogLink(o.url,o.brand+" "+o.part_number+" · "+o.supplier),document.createTextNode(" — "+costMoney(o.item_price_cents)+" item only · "+o.price_status));block.append(row,node("p",o.fitment+" · checked "+catalogTime(o.retrieved_at),"muted"));}
   if(!part.current_quotes.length)block.append(node("p","Delivered / installed total: unknown. Request an itemized quote.","muted"));
   for(const q of part.current_quotes)block.append(node("p",q.supplier+(q.shop?" / "+q.shop:"")+" · "+q.scope+" · qty "+q.quantity+" · "+q.condition+" · "+costMoney(q.cash_due_cents)),node("p","Missing / checks: "+[...q.missing_components,...q.review_gates].join("; "),"muted"));
   shortlist.append(block);
  }
  host.append(shortlist,node("p",d.request),node("p",d.limits,"muted"));
 }catch(error){host.replaceChildren(node("p",error.message));}
}
for(const [id,suffix,filename] of [["shoptext","txt","mechanic-workshop-request.txt"],["shopprint","html","mechanic-workshop-request.html"]]){
 $(id).addEventListener("click",async()=>{
  try{const response=await fetch("/api/repair/brief."+suffix);if(!response.ok)throw Error("Could not download the workshop request.");const url=URL.createObjectURL(await response.blob()),a=node("a","");a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  catch(error){$("shopmessage").textContent=error.message;}
 });
}
$("briefrefresh").addEventListener("click",async e=>{
 const button=e.currentTarget;button.disabled=true;$("shopmessage").textContent="Refreshing reviewed suppliers…";
 try{for(const part of shopBriefData?.parts||[])await api("/api/procurement/refresh",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({family:part.family})});await loadShopBrief();await loadCatalog();$("shopmessage").textContent="Supplier checks finished. Unavailable prices and missing checkout charges stay unknown.";}
 catch(error){$("shopmessage").textContent=error.message;}finally{button.disabled=false;}
});
$("currentscanfile").addEventListener("change",async e=>{
 const file=e.target.files[0];if(!file)return;
 if(file.size>50000){$("scanreportmessage").textContent="Use a plaintext report up to 50 KB.";e.target.value="";return;}
 $("scanreport").elements.text.value=await file.text();
});
const scanForm=$("scanreport");scanForm.elements.captured_on.value=localDate();scanForm.elements.captured_on.max=localDate();
scanForm.addEventListener("submit",async e=>{
 e.preventDefault();const payload=Object.fromEntries(new FormData(scanForm)),button=scanForm.querySelector("button");button.disabled=true;payload.mileage=payload.mileage?Number(payload.mileage):null;
 try{const result=await api("/api/scans",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});$("scanreportmessage").textContent=(result.duplicate?"This report is already saved. ":"Report saved. ")+result.notice;await loadShopBrief();await loadCatalog();}
 catch(error){$("scanreportmessage").textContent=error.message;}finally{button.disabled=false;}
});
loadShopBrief();
