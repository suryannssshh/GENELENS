"""Unified research profiles. Never substitute an unrelated structure."""
import hashlib
from urllib.request import Request,urlopen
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
            "note":"Longest complete unambiguous ATG-to-stop ORF across both strands is a candidate, not a confirmed coding region. Folding supports 20–400 residues."}

def paired(a,b):
    a,b=normalize(a),normalize(b)
    alignment=compare(a,b)
    return {"profiles":[profile(a),profile(b)],"alignment":alignment}

def fold(value):
    p=profile(value)
    if not p["fold_eligible"]: raise ValueError("No eligible complete candidate protein (20–400 residues).")
    protein=p["protein"]
    import os,json
    token=os.environ.get("BIOLM_TOKEN")
    provider="BioLM ESMFold" if token else "ESMFold Atlas"
    if token:
        req=Request("https://biolm.ai/api/v3/esmfold/predict/",data=json.dumps({"items":[{"sequence":protein}]}).encode(),headers={"Authorization":"Token "+token,"Content-Type":"application/json"})
        with urlopen(req,timeout=90) as r:
            raw=r.read(3_500_001)
        if len(raw)>3_500_000: raise RuntimeError("Prediction response too large.")
        try:
            result=json.loads(raw)["results"][0]
            pdb=result["pdb"]
            if not isinstance(pdb,str): raise TypeError()
        except (ValueError,KeyError,IndexError,TypeError):
            raise RuntimeError("Invalid BioLM prediction response.") from None
    else:
        req=Request("https://api.esmatlas.com/foldSequence/v1/pdb/",data=protein.encode(),headers={"Content-Type":"text/plain","User-Agent":"GeneLens/0.6"})
        with urlopen(req,timeout=90) as r:
            pdb=r.read(3_000_001).decode()
    if len(pdb)>3_000_000: raise RuntimeError("Prediction too large.")
    from .analysis import CODONS
    aa3=dict(zip("ALA CYS ASP GLU PHE GLY HIS ILE LYS LEU MET ASN PRO GLN ARG SER THR VAL TRP TYR".split(),"ACDEFGHIKLMNPQRSTVWY"))
    ca=[line for line in pdb.splitlines() if line.startswith("ATOM  ") and line[12:16].strip()=="CA"]
    if "".join(aa3.get(line[17:20],"X") for line in ca)!=protein:
        raise RuntimeError("Prediction coordinates do not match submitted protein.")
    confidence=[float(line[60:66]) for line in ca]
    return {"pdb":pdb,"protein":protein,"sequence_id":p["sequence_id"],"mean_confidence":round(sum(confidence)/len(confidence),2),"provider":provider,"method":provider+" computational prediction; confidence from CA B-factor field, not experimental validation."}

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
    errors=[(math.dist(x[i],x[j])-math.dist(y[i],y[j]))**2 for i in range(len(x)) for j in range(i)]
    return {"distance_rmsd_angstrom":round(math.sqrt(sum(errors)/len(errors)),3),"residues":len(x),"note":"CA pairwise distance RMS difference, not superposed coordinate RMSD. Assumes corresponding residue positions; predictions may be uncertain."}
