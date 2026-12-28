from .analysis import clean_sequence

def compare(reference, query):
    a,b=clean_sequence(reference),clean_sequence(query)
    if len(a)>2000 or len(b)>2000:
        raise ValueError("Comparison supports up to 2,000 bases per sequence.")
    if set(a+b)-set("ACGT"):
        raise ValueError("Comparison requires unambiguous A/C/G/T bases.")
    n,m=len(a),len(b)
    trace=[bytearray(m+1) for _ in range(n+1)]
    prev=[-2*j for j in range(m+1)]
    for j in range(1,m+1): trace[0][j]=2
    for i in range(1,n+1):
        cur=[-2*i]+[0]*m
        trace[i][0]=1
        for j in range(1,m+1):
            d=prev[j-1]+(2 if a[i-1]==b[j-1] else -1)
            u=prev[j]-2
            l=cur[j-1]-2
            best=max(d,u,l)
            cur[j]=best
            trace[i][j]=0 if best==d else 1 if best==u else 2
        prev=cur
    score=prev[m]
    x,y=[],[]
    i,j=n,m
    while i or j:
        t=trace[i][j]
        if t==0:
            x.append(a[i-1]);y.append(b[j-1]);i-=1;j-=1
        elif t==1:
            x.append(a[i-1]);y.append("-");i-=1
        else:
            x.append("-");y.append(b[j-1]);j-=1
    x,y="".join(reversed(x)),"".join(reversed(y))
    matches=0; changes=[]; pos=0; qpos=0
    for col,(r,q) in enumerate(zip(x,y),1):
        pos+=r!="-";qpos+=q!="-"
        if r==q: matches+=1;continue
        kind="insertion" if r=="-" else "deletion" if q=="-" else "substitution"
        changes.append({"type":kind,"reference_position":pos,"query_position":qpos,"reference":r,"query":q,"alignment_column":col})
    return {"reference":x,"query":y,"identity_percent":round(100*matches/len(x),2),"matches":matches,"alignment_length":len(x),"score":score,"changes":changes,"counts":{k:sum(c["type"]==k for c in changes) for k in ("substitution","insertion","deletion")},"method":"Needleman-Wunsch global alignment; match +2, mismatch -1, gap -2. Insertions use preceding reference coordinate (0 before first base). Ties resolved diagonal, deletion, insertion. Differences are not clinical variant calls."}
