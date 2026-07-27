"""Peer-selection tests: pure ranking logic + the SIC-listing parser."""

from pathlib import Path

from edgarval.peers import PeerCandidate, parse_company_list, select_peers

ATOM = Path(__file__).parent / "fixtures" / "sic_atom_sample.xml"


def test_parse_company_list_from_atom():
    pairs = parse_company_list(ATOM.read_text(encoding="utf-8"))
    ciks = {c for c, _ in pairs}
    assert "0000320193" in ciks and "0000047217" in ciks
    names = dict(pairs)
    assert names["0000320193"].startswith("Apple")
    assert len(pairs) == 4


def cand(cik, rev, margin, name="X"):
    return PeerCandidate(cik10=cik, name=name, revenue=rev, ebit_margin=margin)


def test_closer_candidate_ranks_first():
    target_rev, target_margin = 100.0, 0.25
    cands = [
        cand("1", 110.0, 0.26),   # very close
        cand("2", 250.0, 0.10),   # bigger, low margin
    ]
    ranked = select_peers(target_rev, target_margin, cands)
    assert ranked[0].candidate.cik10 == "1"
    assert ranked[0].score < ranked[1].score


def test_size_band_excludes_out_of_range():
    ranked = select_peers(100.0, 0.25, [
        cand("big", 500.0, 0.25),     # 5x -> outside default band of 3
        cand("ok", 200.0, 0.25),      # 2x -> inside
    ])
    ciks = [s.candidate.cik10 for s in ranked]
    assert "ok" in ciks and "big" not in ciks


def test_excludes_target_and_incomplete():
    ranked = select_peers(100.0, 0.25, [
        cand("self", 100.0, 0.25),
        cand("nomargin", 100.0, None),
        cand("good", 120.0, 0.24),
    ], exclude_ciks={"self"})
    ciks = [s.candidate.cik10 for s in ranked]
    assert ciks == ["good"]


def test_max_peers_cap():
    cands = [cand(str(i), 100.0 + i, 0.25) for i in range(20)]
    ranked = select_peers(100.0, 0.25, cands, max_peers=5)
    assert len(ranked) == 5


def test_margin_weight_prefers_similar_margin():
    # same size, different margin -> the closer-margin one wins
    ranked = select_peers(100.0, 0.30, [
        cand("far", 100.0, 0.10),
        cand("near", 100.0, 0.29),
    ])
    assert ranked[0].candidate.cik10 == "near"
