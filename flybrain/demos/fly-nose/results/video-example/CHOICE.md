# Video example: one randomly drawn held-out room

Drawn before looking at any per-field result:

    ids = sorted held-out field_ids with layout == "venue" in results/pop/trials.csv  (15 fields, venue-5000 .. venue-5014)
    numpy.random.default_rng(20261205).choice(ids)  ->  venue-5014

Venue layout only, because only those fields are in the ARKit floor frame of the RoomPlan scan
(the other layouts are synthetic rooms). Runs come from the latest version (population-coded nose,
commit 038af2c), network seed 0, the tuned settings frozen for the held-out run.
The hand-picked venue5045 export (not a held-out field, chosen because the connectome won) is a
separate, non-typical example.
