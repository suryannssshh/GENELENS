"""Research-only BLAST, ClinVar and PDB adapters."""
import json,re
from urllib.parse import urlencode
from urllib.request import Request
from .network import urlopen
from defusedxml import ElementTree as ET
from .analysis import clean_sequence
from .research import ncbi

def fetch(url,data=None):
    with urlopen(Request(url,data=data,headers={"User-Agent":"GeneLens/0.5"}),timeout=30) as r:
        b=r.read(5_000_001)
    if len(b)>5_000_000: raise ValueError("Response too large")
    return b.decode()

BLAST="https://blast.ncbi.nlm.nih.gov/Blast.cgi"
def validate_blast(sequence):
    s=clean_sequence(sequence)
    if not 30<=len(s)<=5000 or set(s)-set("ACGT"):
        raise ValueError("Use 30–5000 unambiguous DNA bases.")
    return s

def blast_submit(sequence):
    s=validate_blast(sequence)
    result=fetch(BLAST,urlencode({"CMD":"Put","PROGRAM":"blastn","DATABASE":"nt","QUERY":s,"HITLIST_SIZE":10,"MEGABLAST":"on"}).encode())
    rid=re.search(r"RID\s*=\s*([A-Z0-9-]+)",result)
    if not rid: raise RuntimeError("NCBI did not return a search ID.")
    return {"rid":rid.group(1),"poll_after":60}

def blast_status(rid):
    if not re.fullmatch(r"[A-Z0-9-]{5,40}",rid): raise ValueError("Invalid BLAST request ID.")
    info=fetch(BLAST+"?"+urlencode({"CMD":"Get","RID":rid,"FORMAT_OBJECT":"SearchInfo"}))
    status=re.search(r"Status=(\w+)",info)
    state=status.group(1) if status else "UNKNOWN"
    if state!="READY": return {"status":state,"hits":[]}
    if "ThereAreHits=no" in info: return {"status":"READY","hits":[]}
    xml=fetch(BLAST+"?"+urlencode({"CMD":"Get","RID":rid,"FORMAT_TYPE":"XML"}))
    root=ET.fromstring(xml)
    qlen=int(root.findtext(".//BlastOutput_query-len","0"))
    hits=[]
    for h in root.findall(".//Hit")[:10]:
        hs=h.find("Hit_hsps/Hsp")
        if hs is None: continue
        n=int(hs.findtext("Hsp_align-len","0"))
        start=int(hs.findtext("Hsp_query-from","0")); end=int(hs.findtext("Hsp_query-to","0"))
        hits.append({"accession":h.findtext("Hit_accession"),"hit_id":h.findtext("Hit_id"),"subject_start":int(hs.findtext("Hsp_hit-from","0")),"subject_end":int(hs.findtext("Hsp_hit-to","0")),"query_start":start,"query_end":end,"description":h.findtext("Hit_def"),"identity":round(100*int(hs.findtext("Hsp_identity","0"))/n,2) if n else None,"coverage":round(100*(abs(end-start)+1)/qlen,2) if qlen else None,"evalue":hs.findtext("Hsp_evalue"),"bit_score":hs.findtext("Hsp_bit-score")})
    return {"status":"READY","hits":hits,"note":"Identity and coverage describe the first reported HSP, not combined hit coverage. Similarity is not definitive organism identification."}

def variants(term):
    ids=json.loads(ncbi("esearch.fcgi",db="clinvar",term=term,retmax=10,retmode="json"))["esearchresult"]["idlist"]
    if not ids:return []
    records=json.loads(ncbi("esummary.fcgi",db="clinvar",id=",".join(ids),retmode="json"))["result"]
    out=[]
    for i in ids:
        r=records[i]; c=r.get("germline_classification") or r.get("clinical_significance") or {}
        out.append({"id":i,"title":r.get("title",""),"significance":c.get("description","Not reported"),"review":c.get("review_status","Not reported"),"url":"https://www.ncbi.nlm.nih.gov/clinvar/variation/"+i+"/"})
    return out

def structure(pdb):
    if not re.fullmatch(r"[0-9][A-Za-z0-9]{3}",pdb):raise ValueError("Enter a four-character PDB ID.")
    pdb=pdb.upper()
    r=json.loads(fetch("https://data.rcsb.org/rest/v1/core/entry/"+pdb))
    return {"id":pdb,"title":r.get("struct",{}).get("title",""),"methods":[x.get("method") for x in r.get("exptl",[])],"resolution":r.get("rcsb_entry_info",{}).get("resolution_combined",[]),"url":"https://www.rcsb.org/structure/"+pdb}
