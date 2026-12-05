"""Time single observations through the team's dense model and a post-calibration CSR copy."""
import hashlib
import json
import os
import platform
import time

import numpy as np
import scipy
from scipy.sparse import csr_matrix

from fly_nose.build import pack_file
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant


def main():
    pack = load_variant("connectome")
    model = FlyNose(pack, seed=0)
    target = ("uuid:00000000-0000-4000-8000-000000000001",)
    decoy = ("uuid:00000000-0000-4000-8000-000000000002",)
    model.learn([Advert(target, -60)])
    inputs = [[]]
    for level in range(-90, -49, 5):
        inputs.extend([[Advert(target, level)], [Advert(decoy, level)],
                       [Advert(target, level), Advert(decoy, -55)]])
    # Exercise each chosen matrix even when the team model defaults to its own CSR.
    model.use_sparse = False
    dense = pack.W
    sparse = csr_matrix(dense)
    outputs = {}
    times = {"dense": [], "csr": []}
    for name, matrix in (("dense", dense), ("csr", sparse)):
        model.W = matrix
        outputs[name] = [model.sniff(row) for row in inputs]
    # Interleave timed blocks and reverse representation order every other pass.
    for rep in range(4):
        order = [("dense", dense), ("csr", sparse)]
        for name, matrix in order[::1 if rep % 2 == 0 else -1]:
            model.W = matrix
            model.sniff(inputs[1])
            for row in inputs:
                tick = time.perf_counter_ns()
                model.sniff(row)
                times[name].append((time.perf_counter_ns() - tick) / 1e6)
    paired = list(zip(outputs["dense"], outputs["csr"], strict=True))
    results = dict(host=platform.node(), arch=platform.machine(), python=platform.python_version(),
                   numpy=np.__version__, scipy=scipy.__version__, blas_threads=os.getenv("OPENBLAS_NUM_THREADS"),
                   pack_sha256=hashlib.sha256(pack_file().read_bytes()).hexdigest(),
                   neurons=pack.n_neurons, pairs=sparse.nnz, synapses=int(pack.counts.sum()),
                   roles=pack.metadata["role_counts"], nonempty_density=sparse.nnz / dense.size,
                   dense_weight_bytes=dense.nbytes,
                   csr_weight_bytes=sparse.data.nbytes + sparse.indices.nbytes + sparse.indptr.nbytes,
                   tested_inputs=len(inputs), calls_per_backend=len(times["dense"]),
                   differing_KC_bits=sum(int(np.sum(a.kc_active != b.kc_active)) for a,b in paired),
                   max_approach_abs_error=max(abs(a.approach - b.approach) for a,b in paired),
                   max_intensity_abs_error=max(abs(a.intensity - b.intensity) for a,b in paired),
                   time_ms={k: dict(p50=float(np.median(v)), p95=float(np.percentile(v, 95)), raw=v)
                            for k,v in times.items()})
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
