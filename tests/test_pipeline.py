"""Pruebas automáticas (sin red). Ejecutar: TRIDENTE_DEMO=1 pytest -q"""
import os

os.environ["TRIDENTE_DEMO"] = "1"
os.environ["ELEVENLABS_API_KEY"] = ""  # las pruebas nunca gastan créditos

import math  # noqa: E402

import pytest  # noqa: E402

from pipeline.content import captions, script, timeline, tts  # noqa: E402
from pipeline.db import DEFAULT_SETTINGS  # noqa: E402
from pipeline.model import stats  # noqa: E402
from pipeline.model.engine import analyze_day, select  # noqa: E402
from pipeline.providers.odds import OddsBook, same_player  # noqa: E402
from pipeline.sources import DemoSource  # noqa: E402

DAY = "2026-11-28"


@pytest.fixture(scope="module")
def analysis():
    return analyze_day(DemoSource(DAY), DAY, DEFAULT_SETTINGS)


# ---------------------------------------------------------------- estadística
def test_nbinom_sums_to_one():
    total = sum(stats.nbinom_pmf(x, 4.2, 0.6) for x in range(200))
    assert math.isclose(total, 1.0, rel_tol=1e-9)


def test_posterior_shrinks_small_samples():
    big = stats.posterior([3] * 20, [90] * 20, prior_rate90=1.0)
    small = stats.posterior([3] * 2, [90] * 2, prior_rate90=1.0)
    assert big.rate90 > small.rate90 > 1.0  # poca muestra → más cerca del prior


def test_probability_monotonic_in_line():
    post = stats.posterior([2, 3, 1, 2, 4, 2, 3, 2], [90] * 8, 1.5)
    ps = [stats.prob_at_least(post, k, 1.0) for k in (1, 2, 3, 4)]
    assert ps == sorted(ps, reverse=True)


def test_ev_and_fair_odds():
    assert math.isclose(stats.expected_value(0.6, 1.8), 0.08)
    assert math.isclose(stats.fair_odds(0.5), 2.0)
    lo, hi = stats.wilson_interval(8, 10)
    assert lo < 0.8 < hi


# ---------------------------------------------------------------- motor
def test_engine_picks_are_diverse_and_justified(analysis):
    picks = analysis["picks"]
    assert 1 <= len(picks) <= 3
    assert len({p["fixture_id"] for p in picks}) == len(picks)  # 1 por partido
    for p in picks:
        assert p["reasons"] and p["facts"]["n10"] > 0
        assert 0 < p["prob"] < 1
        assert p["ref_odds"] is None and not p["odds_verified"]  # demo: nunca se inventan cuotas


def test_engine_uses_verified_odds_for_ev(analysis):
    c = dict(analysis["candidates"][0])
    c["ev"], c["score"] = 0.12, 9
    chosen = select([c] + analysis["candidates"][1:], 3)
    assert chosen[0]["player_id"] == c["player_id"]


def test_odds_name_matching():
    assert same_player("L. Yamal", "Lamine Yamal")
    assert not same_player("Pedri", "Gavi")
    book = OddsBook()
    book.add(1, "Lamine Yamal", "shots", 1.5, "1.80", "test")
    assert book.find(1, "L. Yamal", "shots", 1.5)["odd"] == 1.8
    assert book.find(1, "L. Yamal", "shots", 2.5) is None


# ---------------------------------------------------------------- guion
def test_validator_blocks_invented_numbers(analysis):
    picks = analysis["picks"]
    s = script.template_script(picks, analysis["summary"], [])
    assert script.validate(s, picks, analysis["summary"], []) == [] or all("palabras" in e for e in script.validate(s, picks, analysis["summary"], []))
    bad = dict(s, picks=[s["picks"][0] + " Ha marcado 37 goles."] + s["picks"][1:])
    assert any("37" in e for e in script.validate(bad, picks, analysis["summary"], []))


def test_validator_blocks_numbers_in_words(analysis):
    picks = analysis["picks"]
    s = script.template_script(picks, analysis["summary"], [])
    bad = dict(s, outro=s["outro"] + " Lleva cuarenta y tres seguidas.")
    assert any("43" in e for e in script.validate(bad, picks, analysis["summary"], []))


def test_validator_blocks_gambling_promises(analysis):
    picks = analysis["picks"]
    s = script.template_script(picks, analysis["summary"], [])
    bad = dict(s, hook="Apuesta segura en Bet365 hoy, dinero fácil.")
    errs = script.validate(bad, picks, analysis["summary"], [])
    assert sum("no permitida" in e for e in errs) >= 2


def test_validator_detects_repeated_hook(analysis):
    picks = analysis["picks"]
    s = script.template_script(picks, analysis["summary"], [])
    assert any("gancho" in e for e in script.validate(s, picks, analysis["summary"], [s["hook"]]))


# ---------------------------------------------------------------- voz y vídeo
def test_speakable_numbers_and_names():
    pron = {"szoboszlai": "Sobosláy"}
    assert tts.speakable("1,5", pron) == "uno coma cinco"
    assert tts.speakable("78%", pron) == "setenta y ocho por ciento"
    assert tts.speakable("8/10", pron) == "ocho de diez"
    assert tts.speakable("21:00,", pron) == "las nueve,"
    assert tts.speakable("Szoboszlai.", pron) == "Sobosláy."


def test_token_offsets_match_tts_text():
    text, toks = tts.build_tokens([("hook", "Hola 1,5 mundo."), ("intro", "Szoboszlai 78%")], {"szoboszlai": "Sobosláy"})
    for t in toks:
        assert text[t["c0"]:t["c1"]] == tts.speakable(t["t"], {"szoboszlai": "Sobosláy"})


def test_timeline_duration_bounds(analysis, tmp_path):
    picks = analysis["picks"]
    s = script.template_script(picks, analysis["summary"], [])
    segs = [("hook", s["hook"]), ("intro", s["intro"])] + [(f"pick{i+1}", t) for i, t in enumerate(s["picks"])] + [("outro", s["outro"])]
    v = tts.synthesize(segs, tmp_path / "v.mp3", {})
    props = timeline.build_props(DAY, picks, s, v, analysis["summary"], {"name": "T", "handle": "@t"}, "a.mp3", None, {}, True)
    dur = props["durationInFrames"] / 30
    assert 50 <= dur <= 60
    assert props["segments"][0]["start"] == 0 and props["segments"][-1]["end"] == pytest.approx(dur, abs=0.05)
    names = [x["type"] for x in props["segments"]]
    assert names[0] == "hook" and names[-1] == "outro" and names.count("pick") == len(picks)


def test_caption_has_disclaimer_and_max_5_hashtags(analysis):
    picks = analysis["picks"]
    s = script.template_script(picks, analysis["summary"], [])
    cap, tags = captions.build_caption(picks, s, analysis["summary"])
    assert "18" in cap and "jugarbien.es" in cap
    assert 1 <= len(tags) <= 5 and len(set(t.lower() for t in tags)) == len(tags)
    for p in picks:
        assert p["player_name"] in cap
