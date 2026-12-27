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
    return {"pdb":pdb,"protein":protein,"sequence_id":p["sequence_id"],"mean_confidence":round(sum(confidence)/len(confidence),2),"method":"ESMFold computational prediction; confidence from CA B-factor field, not experimental validation."}
