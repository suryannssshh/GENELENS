"""Public NCBI lookups and basic protein analysis."""
import json
import re
from urllib.request import Request
from .network import urlopen
from urllib.parse import urlencode
from collections import Counter
from .analysis import parse_fasta, clean_sequence, translate

BASE="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
def ncbi(endpoint, **params):
    url=BASE+endpoint+"?"+urlencode({"tool":"GeneLens",**params})
    with urlopen(Request(url,headers={"User-Agent":"GeneLens/0.3"}),timeout=15) as response:
        data=response.read(2_000_001)
    if len(data)>2_000_000: raise ValueError("NCBI response too large.")
    return data.decode("utf-8")

def search_genes(term):
    # Prefer exact gene symbols over broad full-text matches.
    match=re.fullmatch(r"([A-Za-z][A-Za-z0-9-]{0,30})(?:\s+AND\s+human\[Organism\])?",term.strip(),re.IGNORECASE)
    if match:
        term=match.group(1)+"[Gene Name]"+(" AND Homo sapiens[Organism]" if "AND" in term.upper().split() else "")
    ids=json.loads(ncbi("esearch.fcgi",db="gene",term=term,retmax=10,retmode="json"))["esearchresult"]["idlist"]
    if not ids: return []
    result=json.loads(ncbi("esummary.fcgi",db="gene",id=",".join(ids),retmode="json"))["result"]
    return [{"id":i,"symbol":result[i].get("name"),"description":result[i].get("description"),"organism":result[i].get("organism",{}).get("scientificname"),"summary":result[i].get("summary",""),"url":"https://www.ncbi.nlm.nih.gov/gene/"+i} for i in ids]

def reference(accession):
    if not re.fullmatch(r"[A-Za-z0-9_]{1,40}(?:\.[0-9]+)?",accession): raise ValueError("Enter a valid nucleotide accession.")
    fasta=ncbi("efetch.fcgi",db="nuccore",id=accession,rettype="fasta",retmode="text",seq_start=1,seq_stop=2000)
    name,seq=parse_fasta(fasta,max_records=1)[0]
    return {"name":name,"sequence":seq,"accession":accession,"note":"First up to 2,000 bases of the requested record; may be partial.","url":"https://www.ncbi.nlm.nih.gov/nuccore/"+accession}

def protein(dna):
    seq=clean_sequence(dna)
    if len(seq)>30000: raise ValueError("Maximum 30,000 DNA bases.")
    p=translate(seq)
    if not p: raise ValueError("At least three bases required.")
    return {"translation":p,"residues":len(p.replace("*","")),"stop_codons":p.count("*"),"composition":dict(sorted(Counter(p.replace("*","")).items())),"note":"Forward frame +1, standard genetic code; X denotes ambiguous codons. Not a confirmed protein."}

def gc_windows(dna,window=50):
    seq=clean_sequence(dna)
    if len(seq)>100000: raise ValueError("Maximum 100,000 bases.")
    result=[]
    for i in range(0,len(seq),window):
        s=seq[i:i+window]; n=sum(s.count(b) for b in "ACGT")
        result.append({"start":i+1,"end":i+len(s),"gc":round(100*(s.count("G")+s.count("C"))/n,2) if n else None})
    return result

def publications(term):
    ids=json.loads(ncbi("esearch.fcgi",db="pubmed",term=term,retmax=10,retmode="json"))["esearchresult"]["idlist"]
    if not ids: return []
    result=json.loads(ncbi("esummary.fcgi",db="pubmed",id=",".join(ids),retmode="json"))["result"]
    return [{"id":i,"title":result[i].get("title",""),"journal":result[i].get("source",""),"date":result[i].get("pubdate",""),"url":"https://pubmed.ncbi.nlm.nih.gov/"+i+"/"} for i in ids]
