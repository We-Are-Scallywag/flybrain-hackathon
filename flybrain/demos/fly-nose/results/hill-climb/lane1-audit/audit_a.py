import numpy as np, hashlib
from fly_nose.model import FlyNose, load_variant
from fly_nose.encoder import Advert
cfg={"split_apl":True,"encoding":"orn_noise","rssi_sd_db":6.0,"p_detect":0.7,"noise_seed":618099}
seed=61080
odors=[[Advert(("mfr:004c","svc:3","app:a"),-70.0)],[Advert(("mfr:0001","name:ff"),-55.0)]]
st={}
for v in ("connectome","rewired","random"):
    pk=load_variant(v,seed)
    n=FlyNose(pk,seed,lane3=cfg)
    s0=n._noise_rng.bit_generator.state['state']['state']
    d=n._drive(odors)
    st[v]=dict(glom=hashlib.md5(n.orn_glom.tobytes()).hexdigest()[:8], neg=int((n.orn_glom<0).sum()), n_orn=len(n.orn_glom),
       rng_after_init=s0, drive=hashlib.md5(d.tobytes()).hexdigest()[:8], cal=n.calibration['kc_active_fraction'],
       pn_in_from_orn=None)
    W=pk.W; o=n.idx["ORN"]; p=n.idx["PN"]
    B=(W[np.ix_(p,o)]!=0)
    # fraction of a PN's ORN inputs coming from its single most common glomerulus
    frac=[]
    for i in range(B.shape[0]):
        src=n.orn_glom[B[i]]; src=src[src>=0]
        if len(src): frac.append(np.bincount(src).max()/len(src))
    st[v]['pn_glom_purity']=round(float(np.mean(frac)),3); st[v]['pn_with_orn_input']=len(frac); st[v]['orn_pn_edges']=int(B.sum())
for v,x in st.items(): print(v,x)
