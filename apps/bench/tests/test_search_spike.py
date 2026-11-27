import numpy as np
from kestrel_bench.search_spike import make_event, search


def test_search_finds_planted_face_first():
    event = make_event(2_000)
    noise = np.random.default_rng(2).standard_normal(event.shape[1]) * 0.02
    selfie = (event[1234].astype(np.float32) + noise)[None, :]
    for matrix in (event, event.astype(np.float32)):
        hits = search(matrix, selfie)
        assert hits[0] == 1234
        assert len(hits) < 5  # random unit vectors in 512-d sit near cosine 0
