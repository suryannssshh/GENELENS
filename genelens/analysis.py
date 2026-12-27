"""Pure sequence analysis functions for GeneLens.

ORF coordinates are 1-based inclusive. Ambiguous IUPAC DNA characters are
accepted but excluded from GC percentage denominators.
"""
from collections import Counter

IUPAC = set("ACGTRYSWKMBDHVN")
COMPLEMENT = str.maketrans("ACGTRYSWKMBDHVN", "TGCAYRSWMKVHDBN")
CODONS = dict(zip(
    ("TTT TTC TTA TTG TCT TCC TCA TCG TAT TAC TAA TAG TGT TGC TGA TGG "
     "CTT CTC CTA CTG CCT CCC CCA CCG CAT CAC CAA CAG CGT CGC CGA CGG "
     "ATT ATC ATA ATG ACT ACC ACA ACG AAT AAC AAA AAG AGT AGC AGA AGG "
     "GTT GTC GTA GTG GCT GCC GCA GCG GAT GAC GAA GAG GGT GGC GGA GGG").split(),
    list("FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG")
))
STOPS = {"TAA", "TAG", "TGA"}
MAX_BASES = 1_000_000

def clean_sequence(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Sequence must be text.")
    seq = "".join(value.upper().split())
    if not seq:
        raise ValueError("Please enter a DNA sequence.")
    if len(seq) > MAX_BASES:
        raise ValueError(f"Maximum sequence length is {MAX_BASES:,} bases.")
    invalid = sorted(set(seq) - IUPAC)
    if invalid:
        raise ValueError("Invalid DNA symbols: " + ", ".join(invalid))
    return seq

def reverse_complement(seq: str) -> str:
    return seq.translate(COMPLEMENT)[::-1]

def translate(seq: str, frame: int = 0) -> str:
    return "".join(CODONS.get(seq[i:i+3], "X") for i in range(frame, len(seq)-2, 3))

def find_orfs(seq: str, minimum_amino_acids: int = 1, max_results: int = 200) -> list[dict]:
    import heapq
    candidates = []
    n = len(seq)
    for strand, oriented in (("+", seq), ("-", reverse_complement(seq))):
        for frame in range(3):
            stop = None
            last = frame + 3 * ((len(oriented)-3-frame)//3)
            for pos in range(last, frame-1, -3):
                codon = oriented[pos:pos+3]
                if codon in STOPS:
                    stop = pos
                elif codon == "ATG" and stop is not None:
                    aa = (stop-pos)//3
                    if aa >= minimum_amino_acids:
                        a,b = (pos+1,stop+3) if strand=="+" else (n-stop-2,n-pos)
                        candidates.append((aa,a,b,strand,frame,pos,stop))
    selected = heapq.nsmallest(max_results,candidates,key=lambda x:(-x[0],x[1],x[3]))
    result = []
    for aa,a,b,strand,frame,pos,stop in selected:
        oriented = seq if strand=="+" else reverse_complement(seq)
        result.append({"strand":strand,"frame":frame+1,"start":a,"end":b,
                       "amino_acids":aa,"protein":translate(oriented[pos:stop+3])})
    return result

def analyze(value: str) -> dict:
    seq = clean_sequence(value)
    counts = Counter(seq)
    denom = sum(counts[b] for b in "ACGT")
    reverse = reverse_complement(seq)
    warnings = []
    if denom < len(seq):
        warnings.append("GC and AT percentages exclude ambiguous bases.")
    if not denom:
        warnings.append("No unambiguous bases; GC and AT percentages are undefined.")
    return {
        "sequence":seq, "length":len(seq),
        "counts":{b:counts[b] for b in "ACGT"},
        "ambiguous_count":len(seq)-denom,
        "gc_percent":round(100*(counts["G"]+counts["C"])/denom,2) if denom else None,
        "at_percent":round(100*(counts["A"]+counts["T"])/denom,2) if denom else None,
        "gc_denominator":denom,
        "reverse_complement":reverse, "rna":seq.replace("T","U"),
        "frames":{**{"+"+str(i+1):translate(seq,i) for i in range(3)},
                  **{"-"+str(i+1):translate(reverse,i) for i in range(3)}},
        "orfs":find_orfs(seq), "warnings":warnings,
        "scope":"Research and educational use only; not for clinical diagnosis."
    }

def parse_fasta(content: str, max_records: int = 30) -> list[tuple[str,str]]:
    records, header, parts = [], None, []
    for number, raw in enumerate(content.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith(">"):
            if header is not None:
                records.append((header, clean_sequence("".join(parts))))
                if len(records) > max_records:
                    raise ValueError("FASTA file contains too many sequences.")
            header, parts = line[1:].strip() or f"Sequence {len(records)+1}", []
        elif header is None:
            raise ValueError(f"Expected a FASTA header on line {number}.")
        else:
            parts.append(line)
    if header is not None:
        records.append((header, clean_sequence("".join(parts))))
    if not records:
        raise ValueError("No FASTA sequences found.")
    if len(records) > max_records:
        raise ValueError("FASTA file contains too many sequences.")
    return records
