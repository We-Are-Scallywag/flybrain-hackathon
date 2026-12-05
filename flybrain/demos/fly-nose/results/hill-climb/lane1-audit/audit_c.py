import sys, hashlib, json, numpy as np, inspect
from fly_nose.model import FlyNose, load_variant
from fly_nose.encoder import Advert
kw = json.loads(sys.argv[1])
odors=[[Advert(("mfr:004c","svc:3","app:a"),-70.0)],[Advert(("mfr:0001","name:ff"),-55.0)],[Advert(("cal:1","x:2"),-62.0)]]
for v in ("connectome","rewired","random"):
    n=FlyNose(load_variant(v,61081),61081,**kw)
    n.learn(odors[0]); sm=n.sniff_many(odors)
    r,_=n._run(n._drive(odors))
    print(v, hashlib.md5(r.tobytes()).hexdigest()[:10], [round(s.approach,6) for s in sm], json.dumps(n.calibration["gain"]), round(n.calibration["theta_kc"],6), round(n.calibration["kc_active_fraction"],6))
    # non-KC rows equal check stored for split comparison
    np.save(f"/private/tmp/claude-501/-Users-brianburkett-Projects-we-are-scallywag-scallywag-labs-flybrain-hackathon/ba4c245a-0536-4dea-b0cb-fc7964846d7e/scratchpad/r_{sys.argv[2]}_{v}.npy", r)
