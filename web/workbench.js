"use strict";
let workbenchData=null;
const costMoney=n=>n===null||n===undefined?"Unknown":moneyCents(n);
function inputCents(value){
 const text=value.trim();if(!text)return null;
 if(!/^\d+(?:\.\d{1,2})?$/.test(text))throw Error("Enter dollar amounts with at most two decimal places.");
 const [whole,fraction=""]=text.split(".");return Number(whole)*100+Number(fraction.padEnd(2,"0"));
}
function costScope(){
 const form=$("costquote"),installed=form.elements.scope.value==="installed repair";
 $("installedcosts").hidden=!installed;form.elements.shop.required=installed;
}
function beginCostQuote(sourceId){
 if(!workbenchData)return;
 const form=$("costquote");form.reset();form.elements.source_id.value=sourceId;
 form.elements.destination_zip.value=workbenchData.vehicle.pricing_zip||"";
 form.elements.observed_on.value=localDate();form.elements.observed_on.max=localDate();
 const offer=workbenchData.offers.find(o=>o.source_id===sourceId);
 if(offer&&freshOffer(offer))form.elements.unit_price_cents.value=(offer.item_price_cents/100).toFixed(2);
 $("costmessage").textContent="Record this supplier's checkout or written quote. Blank charges remain unknown.";
 $("costentry").open=true;costScope();$("completecost").scrollIntoView({behavior:"smooth",block:"start"});
}
function quoteTable(quotes,comparison){
 const wrap=node("div","","table-wrap"),table=node("table","","cost-table"),head=node("thead",""),tr=node("tr","");
 for(const title of ["Supplier / shop","Scope","Cash due","Checks remaining"])tr.append(node("th",title));head.append(tr);table.append(head);
 const body=node("tbody","");
 for(const q of quotes){
  const row=node("tr","");row.dataset.quoteId=String(q.record_id);
  const supplier=node("td",""),scope=node("td",""),amount=node("td",""),checks=node("td","");
  for(const [cell,label] of [[supplier,"Supplier / shop"],[scope,"Scope"],[amount,"Cash due"],[checks,"Checks remaining"]])cell.dataset.label=label;
  supplier.append(node("strong",q.supplier+(q.shop?" / "+q.shop:"")),node("p",q.brand+" "+q.part_number,"muted"));
  const detail=node("details","","quote-detail");detail.append(node("summary","Line items & evidence"));
  detail.append(node("p","Item subtotal: "+costMoney(q.parts_subtotal_cents),"muted"));
  for(const [key,label] of Object.entries(comparison.money_fields))if(q.scope==="installed repair"||!["hardware_cents","consumables_cents","labor_cents"].includes(key))detail.append(node("p",label+": "+costMoney(q[key]),"muted"));
  for(const [label,value] of [["Possible core refund",costMoney(q.potential_core_refund_cents)],["Conditional net after refund",costMoney(q.conditional_net_cents)],["Observed",q.observed_on],["Comparison valid through",q.comparison_until+" · "+q.validity_basis],["Basis",q.basis+" · "+q.reference],["Item price origin",q.price_origin],["Parts warranty",q.parts_warranty||"Not confirmed"],["Labor warranty",q.labor_warranty||"Not confirmed"],["Stock",q.availability],["Repair findings",q.diagnosis_reference||"Not recorded"],["Notes",q.notes||"None entered"]])detail.append(node("p",label+": "+value,"muted"));
  supplier.append(detail);scope.append(node("p",q.scope),node("p",q.quantity+" item(s) · "+q.condition+" · ZIP "+q.destination_zip,"muted"));
  amount.append(node("strong",costMoney(q.cash_due_cents)));
  if(!q.complete)amount.append(node("p",q.known_component_count?"Known subtotal "+costMoney(q.known_subtotal_cents)+" · incomplete":"No quote amounts recorded","muted"));
  if(q.missing_components.length)checks.append(node("p","Missing: "+q.missing_components.join(", "),"muted"));
  checks.append(node("p",q.ready_for_review?"Ready for owner review":q.review_gates.join(" · "),q.ready_for_review?"confirmed":"muted"));
  if(q.superseded)checks.append(node("p","Superseded observation","muted"));
  row.append(supplier,scope,amount,checks);body.append(row);
 }
 table.append(body);wrap.append(table);return wrap;
}
function renderCosts(data){
 const c=data.cost_comparison;if(!c)return;
 const active=c.quotes.filter(q=>!q.superseded&&q.current_vehicle),ready=active.filter(q=>q.ready_for_review);
 $("costsummary").replaceChildren(node("p",active.length?active.length+" active quote(s) · "+ready.length+" ready for owner review · "+(c.destination_zip?"delivery ZIP "+c.destination_zip:"set a delivery ZIP"):"No complete-cost quotes recorded yet. Add a checkout or shop quote from a part row.","muted"));
 const host=$("costcomparisons");host.replaceChildren();
 for(const group of c.comparisons){
  const block=node("div","","comparison-group");block.append(node("h3",group.scope+" · quantity "+group.quantity+" · ZIP "+group.destination_zip));
  const best=c.quotes.find(q=>q.record_id===group.lowest_complete_quote_id),review=c.quotes.find(q=>q.record_id===group.ready_quote_id);
  if(review)block.append(node("p","Lowest current complete quote ready for review: "+review.supplier+(review.shop?" / "+review.shop:"")+" · "+costMoney(review.cash_due_cents),"confirmed"));
  else if(best)block.append(node("p","Lowest current complete cash total: "+costMoney(best.cash_due_cents)+" · "+best.supplier+". Fitment, stock or warranty checks may remain.","muted"));
  else block.append(node("p","No current complete total in this comparison.","muted"));
  if(group.cash_spread_cents!==null)block.append(node("p","Cash-total spread across "+group.complete_quote_count+" comparable quotes: "+costMoney(group.cash_spread_cents)+". Compare warranty and exclusions before choosing.","muted"));
  block.append(quoteTable(c.quotes.filter(q=>group.quote_ids.includes(q.record_id)),c));host.append(block);
 }
 const historical=c.quotes.filter(q=>q.superseded||!q.current_vehicle);
 if(historical.length){const detail=node("details","","catalog-explanation");detail.append(node("summary","Other / superseded observations ("+historical.length+")"),quoteTable(historical,c));host.append(detail)}
 host.append(node("p",c.policy,"muted"));
 const form=$("costquote"),select=form.elements.source_id,previous=select.value;select.replaceChildren();
 for(const offer of data.offers){const o=node("option",offer.supplier+" · "+offer.brand+" "+offer.part_number);o.value=offer.source_id;select.append(o)}
 if(data.offers.some(o=>o.source_id===previous))select.value=previous;
 if(!form.elements.destination_zip.value)form.elements.destination_zip.value=data.vehicle.pricing_zip||"";
 if(!form.elements.observed_on.value)form.elements.observed_on.value=localDate();form.elements.observed_on.max=localDate();
 form.querySelector("button").disabled=!data.vehicle.vin||!data.vehicle.profile_saved||!data.vehicle.catalog_supported||!data.offers.length;
}
function careEntry(item){const e=node("div","","care-row");e.append(node("strong",item.title),node("p",item.reason,"muted"));return e}
function renderCare(plan){
 if(!plan)return;
 $("caregoal").textContent="Last recorded: "+(plan.current_mileage===null?"unknown mileage":plan.current_mileage.toLocaleString()+" mi")+" · goal: another "+plan.additional_miles_goal.toLocaleString()+" mi"+(plan.target_mileage===null?" · save the profile to fix the starting mileage":" · target odometer "+plan.target_mileage.toLocaleString()+" mi from baseline "+plan.baseline_mileage.toLocaleString()+" mi");
 const saved=$("carelegacy");saved.replaceChildren();
 if(plan.unclassified_history?.length){
  saved.append(node("p",plan.unclassified_history.length+" existing service "+(plan.unclassified_history.length===1?"statement needs":"statements need")+" date, mileage and vehicle verification. Review these before scheduling repeat work.","muted"));
  const detail=node("details","","catalog-explanation");detail.append(node("summary","Previously reported work in your ledger ("+plan.unclassified_history.length+")"));
  for(const record of plan.unclassified_history){const entry=node("div","","care-row");entry.append(node("strong",record.title),node("p","Record "+record.record_id+" · ledger date "+record.date+" · "+record.confidence,"muted"),node("p",record.notes||"No further notes recorded.","muted"),node("p",record.date_role+". Not used to calculate a due date.","muted"));detail.append(entry)}
  saved.append(detail);
 }
 if(!plan.supported){$("carebuckets").replaceChildren(node("p","Resolve the vehicle application before using this interval plan.","muted"));$("careitems").replaceChildren();$("caremilestones").replaceChildren();$("servicehistory").querySelector("button").disabled=true;return}
 $("servicehistory").querySelector("button").disabled=!workbenchData?.vehicle?.vin||!workbenchData?.vehicle?.profile_saved;
 const groups={"Review now":[],"Plan next":[],"Monitor":[]};
 for(const task of plan.diagnostic_priorities){const key=task.priority==="P0"?"Review now":task.priority==="P1"?"Plan next":"Monitor";groups[key].push({title:task.title,reason:task.inspection})}
 for(const item of plan.items){
  let key=item.status==="due for review"||item.status==="mileage conflict"?"Review now":item.status==="monitor"?"Monitor":"Plan next";
  if(item.id==="timing_belt"&&item.status==="history needed")key="Review now";
  const details=item.due_mileage!==null?" · next mileage "+item.due_mileage.toLocaleString():"";
  groups[key].push({title:item.label,reason:item.status+details+(item.due_date?" · next date "+item.due_date:"")});
 }
 const buckets=$("carebuckets");buckets.replaceChildren();
 for(const [title,items] of Object.entries(groups)){
  const col=node("section","","care-column");col.append(node("h3",title+" ("+items.length+")"));
  for(const item of items.slice(0,4))col.append(careEntry(item));
  if(items.length>4){const more=node("details","","catalog-explanation");more.append(node("summary","More ("+(items.length-4)+")"));for(const item of items.slice(4))more.append(careEntry(item));col.append(more)}
  if(!items.length)col.append(node("p","No items in this planning category.","muted"));buckets.append(col);
 }
 const itemHost=$("careitems");itemHost.replaceChildren();
 for(const item of plan.items){const detail=node("details","","care-service");detail.append(node("summary",item.label+" · "+item.status),node("p",item.note,"muted"));
  const last=item.last_documented;
  detail.append(node("p",last?"Last documented: "+last.completed_on+" · "+(last.mileage===null?"mileage unknown":last.mileage.toLocaleString()+" mi")+" · "+last.reference:"No documented service anchor.","muted"));
  if(item.latest_reported&&!last)detail.append(node("p","Reported history: "+item.latest_reported.completed_on+" · "+item.latest_reported.reference+". Not used to establish a documented due date.","muted"));
  detail.append(node("p",item.basis,"muted"),catalogLink(item.source,"Factory reference ↗"));itemHost.append(detail)}
 const future=$("caremilestones");future.replaceChildren(node("h3","Mileage projections"));
 if(!plan.milestones.length)future.append(node("p","Document service anchors to populate future mileage milestones.","muted"));
 else for(const m of plan.milestones)future.append(node("p",m.mileage.toLocaleString()+" mi · "+m.label+" · "+m.basis,"muted"));
 $("carebasis").textContent=plan.projection_note;
 const form=$("servicehistory"),previous=form.elements.namedItem("item").value;form.elements.namedItem("item").replaceChildren();
 for(const item of plan.service_types){const o=node("option",item.label);o.value=item.id;form.elements.namedItem("item").append(o)}
 if(plan.service_types.some(i=>i.id===previous))form.elements.namedItem("item").value=previous;
 if(!form.elements.completed_on.value)form.elements.completed_on.value=localDate();form.elements.completed_on.max=localDate();
}
function renderWorkbench(data){
 workbenchData=data;renderCosts(data);renderCare(data.care_plan);
}
$("costquote").elements.scope.addEventListener("change",costScope);
$("costquote").elements.source_id.addEventListener("change",e=>beginCostQuote(e.target.value));
$("costquote").addEventListener("submit",async e=>{
 e.preventDefault();const form=e.currentTarget,button=form.querySelector("button"),payload=Object.fromEntries(new FormData(form));button.disabled=true;
 try{
  payload.quantity=Number(payload.quantity);payload.valid_until=payload.valid_until||null;payload.zero_costs_confirmed=form.elements.zero_costs_confirmed.checked;
  for(const key of Object.keys(payload).filter(k=>k.endsWith("_cents")))payload[key]=inputCents(payload[key]);
  if(payload.scope==="delivered part")for(const key of ["hardware_cents","consumables_cents","labor_cents"])payload[key]=null;
  const data=await api("/api/procurement/quotes",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  renderCatalog(data);$("costmessage").textContent=data.duplicate?"This observation is already saved.":"Quote saved. Unknown charges remain unknown.";
 }catch(err){$("costmessage").textContent=err.message}finally{button.disabled=false}
});
$("servicehistory").addEventListener("submit",async e=>{
 e.preventDefault();const form=e.currentTarget,button=form.querySelector("button"),payload=Object.fromEntries(new FormData(form));button.disabled=true;
 for(const key of ["mileage","next_due_mileage"])payload[key]=payload[key]===""?null:Number(payload[key]);payload.next_due_date=payload.next_due_date||null;
 try{const result=await api("/api/maintenance/services",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});renderCare(result);$("servicemessage").textContent=result.duplicate?"This service entry is already saved.":"Service history saved.";await loadCatalog()}catch(err){$("servicemessage").textContent=err.message}finally{button.disabled=false}
});
$("decisionbrief").addEventListener("click",()=>{
 if(!workbenchData)return;
 const d=workbenchData,v=d.vehicle,c=d.cost_comparison,p=d.care_plan;
 const lines=["MECHANIC — decision brief",[v.year,v.make,v.model,v.engine_code,v.transmission].join(" "),"VIN ending "+(v.vin?v.vin.slice(-6):"not recorded"),"No purchase or repair authorization.","","DIAGNOSTIC NEXT STEPS",...d.work_order.tasks.flatMap(t=>[t.title,t.inspection,"Evidence: "+t.evidence_ids.join(", "),""]),"COST OBSERVATIONS"];
 for(const q of c?.quotes||[])lines.push(q.supplier+(q.shop?" / "+q.shop:"")+" — "+q.scope+" — ZIP "+q.destination_zip,"Cash due: "+costMoney(q.cash_due_cents)+"; known subtotal: "+costMoney(q.known_subtotal_cents),"Missing: "+q.missing_components.join(", "),"Checks: "+q.review_gates.join("; "),"Reference: "+q.reference+"; observed "+q.observed_on,"");
 lines.push("MAINTENANCE PLAN",p?.projection_note||"");for(const i of p?.items||[])lines.push(i.label+": "+i.status+(i.due_mileage!==null?"; next mileage "+i.due_mileage:"")+(i.due_date?"; next date "+i.due_date:""));
 for(const r of p?.unclassified_history||[])lines.push("Legacy service statement: "+r.title+"; record "+r.record_id,"Ledger date: "+r.date+"; completion timing unverified.",r.notes||"");
 const url=URL.createObjectURL(new Blob([lines.join("\n")],{type:"text/plain;charset=utf-8"})),a=node("a","");a.href=url;a.download="mechanic-decision-brief.txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
costScope();if(typeof catalogData!=="undefined"&&catalogData)renderWorkbench(catalogData);
