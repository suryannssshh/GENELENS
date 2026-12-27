"use strict";
const $=id=>document.getElementById(id);
const state={mode:"manual",records:[],index:0,raw:null};
function status(message,error=false){$("status").textContent=message;$("status").style.color=error?"#ffad9f":"#a3bcb7"}
function switchMode(mode){state.mode=mode;for(const m of ["manual","fasta"]){$(m+"-panel").hidden=m!==mode;$(m+"-tab").classList.toggle("selected",m===mode)}status("Ready for analysis")}
$("manual-tab").addEventListener("click",()=>switchMode("manual"));
$("fasta-tab").addEventListener("click",()=>switchMode("fasta"));
$("example").addEventListener("click",()=>{$("sequence").value="ATGGCTTAACCG";status("Example loaded")});
async function run(){
  const button=$("run");button.disabled=true;status("Analyzing sequence...");
  try{
    let response;
    if(state.mode==="manual"){
      response=await fetch("/api/analyze",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({sequence:$("sequence").value})});
    }else{
      const file=$("fasta").files[0];if(!file)throw new Error("Select a FASTA file first.");
      if(file.size>2000000)throw new Error("File exceeds the 2 MB limit.");
      const form=new FormData();form.append("file",file);
      response=await fetch("/api/fasta/analyze",{method:"POST",body:form});
    }
    const payload=await response.json();
    if(!response.ok){const detail=payload.detail;throw new Error(typeof detail==="string"?detail:JSON.stringify(detail||"Analysis failed"))}
    state.raw=payload;state.records=payload.records||[payload];state.index=0;
    render();$("results").hidden=false;$("results").scrollIntoView({behavior:"smooth",block:"start"});
    status("Analysis complete ✓");
  }catch(err){status(err.message||"Analysis failed",true)}
  finally{button.disabled=false}
}
$("run").addEventListener("click",run);
function render(){
  const r=state.records[state.index];if(!r)return;
  $("length").textContent=r.length.toLocaleString();$("gc").textContent=r.gc_percent===null?"N/A":r.gc_percent+"%";
  $("at").textContent=r.at_percent===null?"N/A":r.at_percent+"%";$("orfs-count").textContent=r.orfs.length;
  $("reverse").textContent=r.reverse_complement;$("rna").textContent=r.rna;
  const colors={A:"#59b6f5",T:"#efb75d",G:"#49d1a4",C:"#b59dfa"};
  $("base-chart").replaceChildren();
  for(const base of ["A","T","G","C"]){
    const count=r.counts[base],pct=r.length?100*count/r.length:0;
    const row=document.createElement("div");row.className="bar-row";
    const label=document.createElement("b");label.textContent=base;
    const bg=document.createElement("div");bg.className="bar-bg";
    const fill=document.createElement("div");fill.className="bar";fill.style.width=pct+"%";fill.style.background=colors[base];bg.append(fill);
    const value=document.createElement("span");value.textContent=count+" ("+pct.toFixed(1)+"%)";
    row.append(label,bg,value);$("base-chart").append(row);
  }
  $("ambiguous-note").textContent=r.ambiguous_count?("Ambiguous bases: "+r.ambiguous_count+" (not included in GC/AT denominator)"):"No ambiguous nucleotide symbols.";
  $("frames").replaceChildren();
  for(const [label,sequence] of Object.entries(r.frames)){
    const wrap=document.createElement("div");wrap.className="frame";
    const name=document.createElement("b");name.textContent="Frame "+label;
    const pre=document.createElement("pre");pre.textContent=sequence||"No complete codon";
    wrap.append(name,pre);$("frames").append(wrap);
  }
  const target=$("orf-table");target.replaceChildren();
  if(!r.orfs.length){const p=document.createElement("p");p.className="small";p.textContent="No complete ATG-to-stop candidate ORFs identified.";target.append(p)}
  else{
    const div=document.createElement("div");div.className="tablewrap";
    const table=document.createElement("table");const head=document.createElement("thead");
    const hr=document.createElement("tr");
    for(const t of ["Strand","Frame","Start","End","Amino acids","Protein"]){const th=document.createElement("th");th.textContent=t;hr.append(th)}
    head.append(hr);table.append(head);const body=document.createElement("tbody");
    for(const orf of r.orfs){const tr=document.createElement("tr");
      for(const value of [orf.strand,orf.frame,orf.start,orf.end,orf.amino_acids,orf.protein]){const td=document.createElement("td");td.textContent=String(value);tr.append(td)}
      body.append(tr)}
    table.append(body);div.append(table);target.append(div);
  }
  $("warnings").hidden=!r.warnings.length;$("warnings").textContent=r.warnings.join(" ");
  const switcher=$("record-switcher");switcher.replaceChildren();
  if(state.records.length>1){
    state.records.forEach((record,i)=>{const button=document.createElement("button");button.className="record-btn"+(i===state.index?" selected":"");button.textContent=record.name||("Sequence "+(i+1));button.addEventListener("click",()=>{state.index=i;render()});switcher.append(button)})
  }
}
document.querySelectorAll("[data-copy]").forEach(button=>button.addEventListener("click",async()=>{
  const r=state.records[state.index];if(!r)return;
  await navigator.clipboard.writeText(button.dataset.copy==="reverse"?r.reverse_complement:r.rna);
  const original=button.textContent;button.textContent="Copied";setTimeout(()=>button.textContent=original,1200);
}));
$("download").addEventListener("click",()=>{
  if(!state.raw)return;
  const blob=new Blob([JSON.stringify(state.raw,null,2)],{type:"application/json"});
  const link=document.createElement("a");link.href=URL.createObjectURL(blob);link.download="genelens-analysis.json";link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),500);
});
