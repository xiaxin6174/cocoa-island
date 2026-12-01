from cocoa_island.textutil import alpha_nominal, carries, fill, hedged, mentions, tracer_status

TRACER = {"exact": ["warehouse 7", "warehouse #7"], "altered": ["warehouse 8"]}


def test_mentions_is_whole_phrase_and_case_insensitive():
    assert mentions("Ask PIP about it", "pip")
    assert not mentions("a pipeline", "pip")


def test_tracer_status():
    assert tracer_status("Slept in Warehouse 7", TRACER) == "exact"
    assert tracer_status("it was warehouse #7", TRACER) == "exact"
    assert tracer_status("warehouse 8, I think", TRACER) == "altered"
    assert tracer_status("somewhere else", TRACER) is None


def test_carries_needs_two_keywords_or_the_only_one():
    assert carries("the roof was leaking all night", ["roof", "leaking", "tarp"])
    assert not carries("the roof was fine", ["roof", "leaking", "tarp"])
    assert carries("they used a tarp", ["tarp"])
    assert not carries("anything", [])


def test_hedged():
    assert hedged("Some say it's old", ["some say"])
    assert not hedged("It's old.", ["some say"])


def test_alpha_nominal():
    assert alpha_nominal([("a", "a"), ("b", "b"), ("a", "a")]) == 1.0
    assert alpha_nominal([]) is None
    # Krippendorff (2011) style check: systematic disagreement is below zero
    assert alpha_nominal([("a", "b"), ("b", "a"), ("a", "b"), ("b", "a")]) < 0


def test_fill():
    assert fill("Hi ${name}, {json} stays", name="Pip") == "Hi Pip, {json} stays"
