const byId=id=>document.getElementById(id);
let comparison=null;
byId("compare-run").onclick=async()=>{
 const button=byId("compare-run");button.disabled=true;byId("compare-status").textContent="Aligning...";
 try{
 const res=await fetch("/api/compare",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({reference:byId("compare-ref").value,query:byId("compare-query").value})});
 const r=await res.json();if(!res.ok)throw Error(typeof r.detail==="string"?r.detail:"Invalid input");
 comparison=r;byId("compare-output").hidden=false;
 byId("compare-summary").textContent=r.identity_percent+"% identity · "+r.matches+" matches · "+r.counts.substitution+" substitutions · "+r.counts.insertion+" inserted bases · "+r.counts.deletion+" deleted bases";
 const alignment=byId("compare-alignment");alignment.replaceChildren();
 for(let i=0;i<r.reference.length;i+=60){
 const block=document.createElement("pre");
 for(const [label,seq] of [["REF ",r.reference],["QRY ",r.query]]){
 block.append(document.createTextNode(label));
 for(let j=i;j<Math.min(i+60,seq.length);j++){const s=document.createElement("span");s.textContent=seq[j];s.style.color=r.reference[j]===r.query[j]?"#67e6ba":r.reference[j]==="-"||r.query[j]==="-"?"#efb75d":"#ff9e92";block.append(s)}
 block.append(document.createTextNode("\n"));
 }alignment.append(block);
 }
 const tbody=byId("compare-changes");tbody.replaceChildren();
 for(const c of r.changes){const tr=document.createElement("tr");for(const v of [c.type,c.reference_position,c.query_position,c.reference,c.query]){const td=document.createElement("td");td.textContent=v;tr.append(td)}tbody.append(tr)}
 byId("compare-method").textContent=r.method;byId("compare-status").textContent="Complete";
 }catch(e){byId("compare-status").textContent=e.message;byId("compare-output").hidden=true;comparison=null}finally{button.disabled=false}
};
byId("compare-export").onclick=()=>{if(!comparison)return;const u=URL.createObjectURL(new Blob([JSON.stringify(comparison,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=u;a.download="genelens-comparison.json";a.click();setTimeout(()=>URL.revokeObjectURL(u),500)};
