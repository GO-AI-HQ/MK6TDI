"use strict";
let catalogData=null,catalogRequest=0;
const catalogTime=value=>value?new Date(value).toLocaleString():"Not checked";
const freshOffer=o=>Boolean(o.live&&o.retrieved_at&&Date.now()-Date.parse(o.retrieved_at)>=0&&Date.now()-Date.parse(o.retrieved_at)<=900000);
function openDiagnosticEvidence(){
 $("evidenceworkspace").open=true;
 $("evidenceworkspace").scrollIntoView({behavior:"smooth",block:"start"});
}
$("openevidence").addEventListener("click",openDiagnosticEvidence);
function catalogLink(url,label){const a=node("a",label);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a}
function offerDetails(o,vehicle){
 const details=node("details","","offer-details");
 details.append(node("summary","Part details & fitment"));
 for(const [label,value] of [["Scope",o.scope],["Condition",o.condition],["Fitment",o.fitment],["Warranty",o.warranty],["Shipping","Not confirmed"],["Tax","Not confirmed"],["Core deposit","Not confirmed"],["Checked",catalogTime(o.retrieved_at)],["Price source",o.price_status]])details.append(node("p",label+": "+value,"muted"));
 if(o.fitment_evidence){
  details.append(node("p","Supplier confirmation recorded · "+o.fitment_evidence.date,"confirmed"),node("p",o.fitment_evidence.reference,"muted"),node("p","OE reference: "+(o.fitment_evidence.oe_reference||"Not recorded"),"muted"));
 }else{
  const form=node("form","","fitment-form"),reference=node("input",""),date=node("input",""),message=node("p","","muted");
  reference.name="reference";reference.minLength=5;reference.maxLength=500;reference.required=true;reference.placeholder="Supplier email, quote or confirmation reference";
  date.name="confirmation_date";date.type="date";date.required=true;date.value=localDate();date.max=localDate();
  const refLabel=node("label","Record confirmation from this supplier"),dateLabel=node("label","Confirmation date"),oeLabel=node("label","OE reference confirmed by the supplier"),supLabel=node("label","Supersession reference, if different"),oe=node("input",""),sup=node("input","");refLabel.append(reference);dateLabel.append(date);oe.required=true;oe.maxLength=100;sup.maxLength=500;oeLabel.append(oe);supLabel.append(sup);
  const submit=node("button","Record VIN fitment confirmation");submit.type="submit";
  if(!vehicle.vin||!vehicle.profile_saved){submit.disabled=true;message.textContent="Save the private vehicle VIN before recording supplier confirmation."}
  form.append(refLabel,dateLabel,oeLabel,supLabel,submit,message);
  form.addEventListener("submit",async e=>{e.preventDefault();submit.disabled=true;try{
   const result=await api("/api/procurement/fitment",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({source_id:o.source_id,reference:reference.value,confirmation_date:date.value,oe_reference:oe.value,supersession_reference:sup.value})});
   renderCatalog(result);$("catalogmessage").textContent="Supplier confirmation saved for this exact part and vehicle identity.";
  }catch(err){message.textContent=err.message;submit.disabled=false}});
  details.append(form);
 }
 return details;
}
function offerCard(o,choice,vehicle){
 const e=node("article","","offer-card"+(o.source_id===choice?" recommended":""));e.dataset.sourceId=o.source_id;
 if(o.source_id===choice)e.append(node("span","VALUE PICK TO VERIFY","value-label"));
 const main=node("div","","offer-main"),identity=node("div","","offer-identity"),pricing=node("div","","offer-pricing");
 if(o.image_url){const image=node("img","");image.className="product-image";image.src=o.image_url;image.alt=o.brand+" "+o.part_number+" — supplier product image";image.loading="lazy";image.referrerPolicy="no-referrer";image.addEventListener("error",()=>image.replaceWith(node("div","No image","product-image empty")),{once:true});main.append(image)}
 else main.append(node("div","No supplier image","product-image empty"));
 identity.append(node("p",o.brand,"eyebrow"),node("h4",o.part_number),node("p",o.supplier,"muted"),node("p",o.fitment_evidence?"Supplier VIN confirmation recorded":"Application matched · confirm VIN fitment",o.fitment_evidence?"confirmed":"fitment-label"));
 pricing.append(node("strong",o.item_price_cents===null?"Check seller":moneyCents(o.item_price_cents),"offer-price"));
 const badge=node("p",o.item_price_cents===null?o.price_status:(freshOffer(o)?"Current supplier item price":"Previous price · refresh required"),"offer-age");badge.dataset.sourceId=o.source_id;pricing.append(badge);
 pricing.append(node("p",(o.availability==="unknown"?"Stock not reported":o.availability)+" · "+o.condition,"stock-label"),node("p","Item only · delivery costs pending","muted"),catalogLink(o.url,"Check supplier ↗"));
 main.append(identity,pricing);e.append(main,offerDetails(o,vehicle));const compare=node("button","Add complete-cost quote");compare.type="button";compare.className="secondary-button";compare.addEventListener("click",()=>beginCostQuote(o.source_id));e.append(compare);return e;
}
function recommendationEvidence(data){
 const detail=node("details","","recommendation-evidence"),c=data.evidence;
 detail.append(node("summary","Why this is on the plan"));
 if(c){
  detail.append(node("p",c.assessment));
  for(const v of c.evidence||[]){
   let text=v.parameter||v.code||v.title||v.type;
   if(Number.isFinite(v.mean))text+=" · recorded mean "+formatNumber(v.mean)+" "+(v.unit||"raw units");
   detail.append(node("p",text+" · "+v.date+" · "+v.confidence+" · record "+v.record_id,"muted"));
  }
  for(const check of c.next_checks||[])detail.append(node("p",check,"muted"));
 }else detail.append(node("p","No matching diagnostic evidence is stored. A catalog listing does not establish a repair need.","muted"));
 const button=node("button","Open charts & full diagnostics");button.type="button";button.addEventListener("click",openDiagnosticEvidence);detail.append(button);
 return detail;
}
function renderCatalog(data,hydrateProfile=false){
 catalogData=data;
 if(typeof renderWorkbench==="function")renderWorkbench(data);
 const v=data.vehicle;
 $("vehicleline").textContent=[v.year,v.make,v.model,v.engine_code||"engine unconfirmed",v.transmission||"transmission unconfirmed",v.vin?"VIN ending "+v.vin.slice(-6):"VIN needed"].join(" · ");
 $("longevitygoal").textContent=data.goal;
 $("vinstatus").textContent=v.vin_status+" · "+v.profile_basis+" · "+v.vin_decode.status+(v.conflicts.length?" · "+v.conflicts.join("; "):"");
 $("qualitypolicy").textContent=data.quality_policy;$("catalogexclusions").textContent=data.excluded_note;
 const profileForm=$("vehicleprofile");
 if(hydrateProfile||!profileForm.dataset.loaded){for(const element of profileForm.elements){if(element.name&&v[element.name]!==undefined)element.value=v[element.name]}profileForm.dataset.loaded="true"}
 const actions=$("actionbrief");actions.replaceChildren();
 const tasks=data.work_order.tasks.slice(0,3);
 if(!tasks.length)actions.append(node("p","Import a current scan or record an observation to build the next-step plan.","muted"));
 for(const task of tasks){const d=node("details","","action-card");d.append(node("summary",task.title),node("p",task.inspection),node("p","Afterward: "+task.validation,"muted"),node("p",task.evidence_ids.length+" linked evidence records","muted"));actions.append(d)}
 const rec=data.recommendation,selected=data.offers.find(o=>o.source_id===rec.source_id),freshChoice=selected&&freshOffer(selected);
 const value=$("valuechoice");value.replaceChildren(node("p","THE VALUE DECISION","eyebrow"),node("h3",freshChoice?selected.brand+" "+selected.part_number+" · "+selected.supplier:rec.title),node("p",freshChoice?rec.reason:"No fresh, comparable offer is available. Refresh prices or check a supplier directly."),node("p","Next: "+rec.next_step,"muted"),recommendationEvidence(data));
 const host=$("catalogoffers");host.replaceChildren();
 if(!v.catalog_supported){host.append(node("p","The saved vehicle application needs review before these parts can be shown. Check vehicle identity and controller evidence.","muted"));$("vehicledetails").open=true;return}
 for(const tier of data.tiers){
  const column=node("section","","tier-column");column.append(node("h3",tier.label),node("p",tier.description,"muted"));
  const offers=data.offers.filter(o=>o.tier===tier.id&&(!$("stockonly").checked||o.availability==="in stock"));
  if(!offers.length)column.append(node("p",tier.id==="economy"?"No economy option with sufficient application and quality evidence is listed yet.":"No reviewed options under this filter.","empty-tier"));
  offers.sort((a,b)=>(a.item_price_cents??Infinity)-(b.item_price_cents??Infinity));
  const current=offers.filter(freshOffer),primary=(current.length?current:offers).slice(0,2),other=offers.filter(o=>!primary.includes(o));
  for(const offer of primary)column.append(offerCard(offer,freshChoice?rec.source_id:null,v));
  if(other.length){const more=node("details","","other-suppliers");more.append(node("summary","More reviewed suppliers ("+other.length+")"));for(const offer of other)more.append(offerCard(offer,freshChoice?rec.source_id:null,v));column.append(more)}
  host.append(column);
 }
 if(!$("catalogmessage").dataset.busy)$("catalogmessage").textContent=data.refreshed_at?"Last supplier check: "+catalogTime(data.refreshed_at)+". Current-price window: 15 minutes.":"No price check yet. Refresh supplier prices to retrieve current offers.";
}
async function loadCatalog(hydrate=false){
 const request=++catalogRequest,family=$("catalogfamily").value;
 try{const data=await api("/api/procurement?family="+encodeURIComponent(family));if(request===catalogRequest)renderCatalog(data,hydrate)}catch(err){$("catalogmessage").textContent="Parts comparison unavailable: "+err.message}
}
$("catalogfamily").addEventListener("change",()=>loadCatalog());
$("stockonly").addEventListener("change",()=>{if(catalogData)renderCatalog(catalogData)});
$("refreshprices").addEventListener("click",async()=>{
 const button=$("refreshprices"),message=$("catalogmessage"),request=++catalogRequest,family=$("catalogfamily").value;
 button.disabled=true;message.dataset.busy="true";message.textContent="Checking reviewed suppliers for this application…";
 try{const data=await api("/api/procurement/refresh",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({family})});if(request===catalogRequest){renderCatalog(data);message.textContent=(data.cache_used?"Using the current cached offers. ":"Supplier check completed. ")+data.offers.filter(o=>o.live).length+" current prices; unavailable sources are labelled."}}
 catch(err){message.textContent=err.message}finally{button.disabled=false;delete message.dataset.busy}
});
$("vehicleprofile").addEventListener("submit",async e=>{
 e.preventDefault();const form=e.currentTarget,button=form.querySelector("button"),payload=Object.fromEntries(new FormData(form));
 payload.year=Number(payload.year);payload.additional_miles_goal=Number(payload.additional_miles_goal);button.disabled=true;
 try{await api("/api/vehicle",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});$("vehiclemessage").textContent="Private profile saved. VIN confirmation remains specific to each supplier and part.";await loadCatalog(true)}catch(err){$("vehiclemessage").textContent=err.message}finally{button.disabled=false}
});
setInterval(()=>{
 if(!catalogData)return;
 for(const label of document.querySelectorAll(".offer-age")){const o=catalogData.offers.find(x=>x.source_id===label.dataset.sourceId);if(o&&o.item_price_cents!==null&&!freshOffer(o))label.textContent="Previous price · refresh required"}
 const selected=catalogData.offers.find(o=>o.source_id===catalogData.recommendation.source_id);
 if(selected&&!freshOffer(selected)){
  $("valuechoice").querySelector("h3").textContent="Refresh prices before comparing value";
  $("valuechoice").querySelectorAll("p")[1].textContent="The supplier price has aged out of the current-price window. Its previous value remains visible for reference.";
  for(const e of document.querySelectorAll(".offer-card.recommended"))e.classList.remove("recommended");
  for(const e of document.querySelectorAll(".value-label"))e.remove();
 }
},30000);
loadCatalog(true);
