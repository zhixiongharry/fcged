import csv, openpyxl, json
from collections import Counter
wb=openpyxl.load_workbook('data/v1.0-proposed/coding/validation/round1_answers.xlsx'); ws=wb['Author Validation']
H={}
for r in list(ws.iter_rows(values_only=True))[1:]:
    if r[0]: H[r[0]]={'underlying_conduct_status':r[5],'geo_mechanism_primary':r[6],'mechanism_evidence':r[7],'note':r[15]}
for r in csv.DictReader(open('data/v1.0-proposed/coding/validation/round1_remaining5.csv')):
    g=r['geo_mechanism_primary']; h=r['mechanism_evidence_as_entered']
    if g in ('ND','none_documented'): h='NA'  # codebook: grade NA when channel ND/none
    H[r['id']]={'underlying_conduct_status':r['underlying_conduct_status'],'geo_mechanism_primary':g,'mechanism_evidence':h,'note':''}
V={r['id']:r for r in csv.DictReader(open('data/v1.0-proposed/fcged_actions_v1.csv'))}
# first pass
FP={}
import glob
for f in sorted(glob.glob('data/v1.0-proposed/coding/first_pass_batch*.csv')):
    for r in csv.DictReader(open(f)): FP[r['id']]=r
def kappa(a,b):
    n=len(a); po=sum(x==y for x,y in zip(a,b))/n
    ca,cb=Counter(a),Counter(b); pe=sum(ca[k]*cb[k] for k in set(a)|set(b))/n/n
    return po,(po-pe)/(1-pe) if pe<1 else 1.0
fields=['underlying_conduct_status','geo_mechanism_primary','mechanism_evidence']
coded=[i for i in H if H[i]['geo_mechanism_primary']]
print('coded',len(coded),'not coded',[i for i in H if not H[i]['geo_mechanism_primary']])
out={}
for ref,name in [(V,'final_v1'),(FP,'first_pass')]:
    for f in fields:
        a=[H[i][f] for i in coded]; b=[ref[i].get(f,'') for i in coded]
        po,k=kappa(a,b); out[(name,f)]=(po,k)
        print(name,f,f'{sum(x==y for x,y in zip(a,b))}/{len(a)}',round(po,3),round(k,3))
print('\nDisagreements vs final v1:')
for i in coded:
    d=[(f,H[i][f],V[i][f]) for f in fields if H[i][f]!=V[i][f]]
    if d: print(i,V[i]['subject'][:40],d)
print()
spec=lambda x: x not in ('none_documented','cross_border_unspecified','ND',None,'')
for ref,name in [(V,'final_v1'),(FP,'first_pass')]:
    a=[spec(H[i]['geo_mechanism_primary']) for i in coded]; b=[spec(ref[i]['geo_mechanism_primary']) for i in coded]
    po,k=kappa(a,b); print(name,'specific-channel yes/no',sum(x==y for x,y in zip(a,b)),'/',len(a),round(k,3),'validator yes',sum(a),'ai yes',sum(b))
    m=lambda x:'none_documented' if x=='cross_border_unspecified' else x
    a=[m(H[i]['geo_mechanism_primary']) for i in coded]; b=[m(ref[i]['geo_mechanism_primary']) for i in coded]
    po,k=kappa(a,b); print(name,'channel w/ cross_border merged into none',sum(x==y for x,y in zip(a,b)),'/',len(a),round(k,3))
