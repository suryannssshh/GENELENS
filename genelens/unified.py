"""Unified research profiles. Never substitute an unrelated structure."""
import hashlib
from urllib.request import Request
from .network import urlopen
from .analysis import analyze,clean_sequence,parse_fasta
from .compare import compare

def normalize(value):
    return parse_fasta(value,max_records=1)[0][1] if value.lstrip().startswith(">") else clean_sequence(value)

def profile(value):
    seq=normalize(value)
    if len(seq)>5000: raise ValueError("Unified analysis supports up to 5,000 bases.")
    result=analyze(seq)
    candidates=[o for o in result["orfs"] if "X" not in o["protein"]]
    candidate=candidates[0] if candidates else None
    protein=candidate["protein"].rstrip("*") if candidate else ""
    eligible=bool(20<=len(protein)<=400)
    return {"dna":result,"candidate":candidate,"protein":protein,"fold_eligible":eligible,
            "sequence_id":hashlib.sha256(seq.encode()).hexdigest(),
            "note":"Longest complete unambiguous ATG-to-stop ORF across both strands is a candidate, not a confirmed coding region. Structure search requires at least 25 residues."}

def paired(a,b):
    a,b=normalize(a),normalize(b)
    alignment=compare(a,b)
    return {"profiles":[profile(a),profile(b)],"alignment":alignment}

def structure_matches(value):
    import json,re
    p=profile(value)
    protein=p["protein"]
    if len(protein)<25: raise ValueError("Candidate protein must have at least 25 residues.")
    def get(url,body=None):
        req=Request(url,data=json.dumps(body).encode() if body else None,headers={"Content-Type":"application/json","User-Agent":"GeneLens/0.6"})
        with urlopen(req,timeout=25) as response:
            raw=response.read(2000001)
        if len(raw)>2000000: raise RuntimeError("Response too large.")
        return json.loads(raw) if raw else {}
    query={"query":{"type":"terminal","service":"sequence","parameters":{"evalue_cutoff":0.001,"identity_cutoff":0.3,"sequence_type":"protein","value":protein}},"return_type":"polymer_entity","request_options":{"paginate":{"start":0,"rows":5},"results_content_type":["experimental"],"scoring_strategy":"sequence","results_verbosity":"verbose"}}
    results=[]
    for h in get("https://search.rcsb.org/rcsbsearch/v2/query",query).get("result_set",[]):
        identifier=h["identifier"]
        if not re.fullmatch(r"[0-9A-Z]{4}_[0-9]+",identifier): continue
        entry,entity=identifier.split("_")
        meta=get("https://data.rcsb.org/rest/v1/core/polymer_entity/"+entry+"/"+entity)
        info=get("https://data.rcsb.org/rest/v1/core/entry/"+entry)
        matches=[m for s in h.get("services",[]) for n in s.get("nodes",[]) for m in n.get("match_context",[])]
        results.append({"pdb_id":entry,"entity":entity,"name":meta.get("rcsb_polymer_entity",{}).get("pdbx_description","Unknown"),"organisms":[x.get("ncbi_scientific_name") for x in meta.get("rcsb_entity_source_organism",[]) if x.get("ncbi_scientific_name")],"chains":meta.get("rcsb_polymer_entity_container_identifiers",{}).get("auth_asym_ids",[]),"methods":[x.get("method") for x in info.get("exptl",[])],"resolution":info.get("rcsb_entry_info",{}).get("resolution_combined",[]),"alignment":matches[0] if matches else {},"url":"https://www.rcsb.org/structure/"+entry})
    return {"sequence_id":p["sequence_id"],"protein":protein,"results":results,"note":"Experimental PDB matches ranked by sequence similarity, not measured shape similarity or a prediction of your sample."}

def linked_variants(value,accession,start):
    """Only annotate exact forward reference matches; no inferred clinical calls."""
    import re,json
    from .research import ncbi
    seq=normalize(value)
    if not re.fullmatch(r"(?:NM|NR|NC|NG)_[0-9]+\.[0-9]+",accession): raise ValueError("Versioned RefSeq accession required.")
    if start<1: raise ValueError("Invalid reference coordinate.")
    raw=ncbi("efetch.fcgi",db="nuccore",id=accession,rettype="fasta",retmode="text",seq_start=start,seq_stop=start+len(seq)-1)
    actual=parse_fasta(raw,max_records=1)[0][1]
    if actual!=seq: return {"results":[],"note":"Input does not exactly match this reference interval; no variant assertions assigned."}
    # ClinVar nucleotide HGVS uses transcript coding coordinates, not raw transcript offsets.
    # Restrict to genomic RefSeq records and exact genomic HGVS substitutions.
    if not accession.startswith("NC_"): return {"results":[],"note":"Exact transcript match established; coding-coordinate mapping is not implemented."}
    ids=json.loads(ncbi("esearch.fcgi",db="clinvar",term=accession+"[All Fields] AND "+str(start)+":"+str(start+len(seq)-1)+"[ChrPos]",retmax=20,retmode="json"))["esearchresult"]["idlist"]
    if not ids:return {"results":[],"note":"No records in bounded accession search."}
    records=json.loads(ncbi("esummary.fcgi",db="clinvar",id=",".join(ids),retmode="json"))["result"]
    out=[]
    for i in ids:
        r=records[i]
        # Only exact genomic HGVS in the returned record, never infer from gene name.
        for m in re.finditer(re.escape(accession)+r":g\.(\d+)([ACGT])>([ACGT])",json.dumps(r)):
            pos=int(m.group(1))
            if start<=pos<start+len(seq) and seq[pos-start]==m.group(2):
                c=r.get("germline_classification") or r.get("clinical_significance") or {}
                out.append({"id":i,"hgvs":m.group(0),"significance":c.get("description","Not reported"),"url":"https://www.ncbi.nlm.nih.gov/clinvar/variation/"+i+"/"})
    return {"results":list({x["hgvs"]:x for x in out}.values()),"note":"Known substitutions within exact reference interval, not variants detected in your input. Bounded first 20 interval search records; absence is not evidence of absence."}

def structure_difference(a,b):
    """Compare intramolecular CA distances, invariant to rotation/translation."""
    import math
    def coords(p):
        return [tuple(float(l[i:i+8]) for i in (30,38,46)) for l in p.splitlines() if l.startswith("ATOM  ") and l[12:16].strip()=="CA"]
    x,y=coords(a),coords(b)
    if len(x)!=len(y) or not 2<=len(x)<=400: raise ValueError("Equal-length candidate proteins required for position-wise structural comparison.")
    if not all(math.isfinite(n) and abs(n) < 10000 for point in x+y for n in point):
        raise ValueError("Invalid PDB coordinates.")
    errors=[(math.dist(x[i],x[j])-math.dist(y[i],y[j]))**2 for i in range(len(x)) for j in range(i)]
    return {"distance_rmsd_angstrom":round(math.sqrt(sum(errors)/len(errors)),3),"residues":len(x),"note":"CA pairwise distance RMS difference, not superposed coordinate RMSD. Assumes corresponding residue positions; predictions may be uncertain."}
