#!/usr/bin/env python3
"""

    Greynir: Natural language processing for Icelandic

    Copyright (C) 2023 Miðeind ehf.

       This program is free software: you can redistribute it and/or modify
       it under the terms of the GNU General Public License as published by
       the Free Software Foundation, either version 3 of the License, or
       (at your option) any later version.
       This program is distributed in the hope that it will be useful,
       but WITHOUT ANY WARRANTY; without even the implied warranty of
       MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
       GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see http://www.gnu.org/licenses/.


    Tests for the tree processors in the processors/ directory

"""

from typing import Any, Dict, List, Set, Tuple, cast

import os
import sys
import json
import importlib

# Shenanigans to enable Pytest to discover modules in the
# main workspace directory (the parent of /tests)
basepath, _ = os.path.split(os.path.realpath(__file__))
mainpath = os.path.join(basepath, "..")
if mainpath not in sys.path:
    sys.path.insert(0, mainpath)

from reynir import tokenize  # noqa
from reynir.incparser import IncrementalParser  # noqa
from reynir.fastparser import Fast_Parser, ParseForestDumper  # noqa
from tree import Tree, Session  # noqa
from tree.util import TreeUtility  # noqa


from processor import Processor, TokenContainer  # noqa

import processors.entities as entities  # noqa
import processors.persons as persons  # noqa


def test_processors():
    """Try to import all tree/token processors by instantiating Processor object"""
    _ = Processor(processor_directory="processors")


class SessionShim:
    """Shim (wrapper) that fakes an SQLAlchemy session class"""

    def __init__(self):
        # Accumulate rows that are added to the session
        self.defs: Set[Any] = set()

    def execute(self, command: str):
        """Shim out SQLAlchemy execute() calls"""
        pass

    def add(self, row: Any) -> None:
        """Shim out SQLAlchemy add() calls"""
        raise NotImplementedError

    def check(self, t: Tuple[str, ...]):
        """Check whether the tuple t is in the defs set, and
        removes it if it is, or raises an exception otherwise"""
        self.defs.remove(t)

    def is_empty(self):
        return not self.defs

    def __contains__(self, t: Tuple[str, ...]):
        return t in self.defs


class EntitiesSessionShim(SessionShim):
    def add(self, row):
        self.defs.add((row.name, row.verb, row.definition))


class PersonsSessionShim(SessionShim):
    def add(self, row):
        self.defs.add((row.name, row.title, row.gender))


class LocationsSessionShim(SessionShim):
    def add(self, row):
        self.defs.add((row.name, row.kind))


def _make_tree(text: str) -> Tuple[Tree, str]:
    """Tokenize and parse text, create tree representation string
    from all the parse trees, return Tree object and token JSON."""
    toklist = tokenize(text)
    fp = Fast_Parser(verbose=False)
    ip = IncrementalParser(fp, toklist, verbose=False)

    pgs: List[List[Any]] = []
    # Dict of parse trees in string dump format,
    # stored by sentence index (1-based)
    trees: Dict[int, str] = dict()
    num_sent = 0
    for p in ip.paragraphs():
        pgs.append([])
        for sent in p.sentences():
            num_sent += 1
            num_tokens = len(sent)
            assert sent.parse(), "Sentence does not parse: " + sent.text
            # Obtain a text representation of the parse tree
            token_dicts = TreeUtility.dump_tokens(sent.tokens, sent.tree)
            # Create a verbose text representation of
            # the highest scoring parse tree
            assert sent.tree is not None
            tree = ParseForestDumper.dump_forest(sent.tree, token_dicts=token_dicts)
            # Add information about the sentence tree's score
            # and the number of tokens
            trees[num_sent] = "\n".join(
                ["C{0}".format(sent.score), "L{0}".format(num_tokens), tree]
            )
            pgs[-1].append(token_dicts)
    # Create a tree representation string out of
    # all the accumulated parse trees
    tree_string = "".join("S{0}\n{1}\n".format(key, val) for key, val in trees.items())
    tokens_json = json.dumps(pgs, separators=(",", ":"), ensure_ascii=False)

    tree = Tree()
    tree.load(tree_string)
    return tree, tokens_json


def test_entities():
    text = """

       Ég skipti við flugfélagið AirBerlin áður en það varð gjaldþrota.

       Danska byggingavörukeðjan Bygma hefur keypt íslenska
       verslunarfyrirtækið Húsasmiðjuna.

       Bandarísku fjárfestingarsjóðirnir Attestor Capital og Goldman Sachs
       eru hluthafar í Arion banka.

       Fosshótel, stór hótelkeðja, var rekin með tapi í fyrra.
       Lax, stór fiskur af ætt laxfiska, er veiddur í íslenskum ám.
       Silfraður lax, fiskur af ætt laxfiska, er veiddur í íslenskum ám.
       Ég ræddi við fulltrúa Norðuráls (álverksmiðjunnar í Hvalfirði) í gær.
       Ég ræddi við fulltrúa Norðuráls (í Hvalfirði) í gær.

       Primera Air var íslenskt flugfélag.
       Ef veðrið er gott þá fullyrði ég að Primera Air sé danskt flugfélag.

       Villeneuve-Loubet er franskt þorp.

       Það er hægt að fá bragðgóðan ís í ísbúðinni Valdísi úti á Granda.

       Í miðbæ Reykjavíkur er herrafataverslunin Geysir.

       Mér er sagt að Geysir sé hættur að gjósa.

       Geysir er hættur að gjósa.

       Geysir er gamall goshver.

       Fyrirtækið Apple-búðin selur Apple Mac tölvur.
       Fyrirtækið Origo selur IBM tölvur.

       Íslendingar stofnuðu skipafélagið Eimskipafélag Íslands.

    """

    tree, _ = _make_tree(text)
    session = EntitiesSessionShim()
    tree.process(cast(Session, session), entities)

    session.check(("Bygma", "er", "dönsk byggingavörukeðja"))
    session.check(("Húsasmiðjan", "er", "íslenskt verslunarfyrirtæki"))
    session.check(("Goldman Sachs", "er", "bandarískur fjárfestingarsjóður"))
    session.check(("Attestor Capital", "er", "bandarískur fjárfestingarsjóður"))
    session.check(("Primera Air", "var", "íslenskt flugfélag"))
    session.check(("Villeneuve-Loubet", "er", "franskt þorp"))
    session.check(("Valdís", "er", "ísbúð"))
    # Up to GreynirEngine 4.1.0 this came out as "rekin með tapi", with the
    # prepositional phrase attached to "rekin". Since 4.2.0 the phrase is
    # attached to the verb, which leaves "rekin" on its own. Neither is a
    # real definition of Fosshótel; the check pins what the processor does.
    session.check(("Fosshótel", "var", "rekin"))
    session.check(("Fosshótel", "er", "stór hótelkeðja"))
    session.check(("Norðurál", "er", "álverksmiðjan í Hvalfirði"))
    session.check(("Lax", "er", "stór fiskur af ætt laxfiska"))
    session.check(("Geysir", "er", "gamall goshver"))
    session.check(("Eimskipafélag Íslands", "er", "skipafélag"))
    session.check(("Origo", "er", "fyrirtæki"))
    session.check(("Apple-búðin", "er", "fyrirtæki"))
    session.check(("AirBerlin", "er", "flugfélag"))

    assert session.is_empty()

    text = """

    Ég segi að Kópavogur (vinalegur staður) og Hafnarfjörður (einstakur bær)
    séu efst á vinsældalistanum.

    Til samanburðar áttu þau nágrannasveitafélög höfuðborgarinnar sem koma þar næst,
    Kópavogur (436 félagslegar íbúðir) og Hafnarfjörður (245 félagslegar íbúðir)
    samtals 681 félagslega íbúð í lok árs 2016.

    """

    tree, _ = _make_tree(text)
    session = EntitiesSessionShim()
    tree.process(cast(Session, session), entities)

    session.check(("Kópavogur", "er", "vinalegur staður"))
    session.check(("Hafnarfjörður", "er", "einstakur bær"))

    # We are inter alia checking that the system is not inferring that
    # Kópavogur is '436 félagslegar íbúðir'.
    assert session.is_empty()


def test_persons():
    text = """

    Katrín Jakobsdóttir, forsætisráðherra, var á Alþingi í dag ásamt Helga Hrafni
    þingmanni og Jóni Jónssyni, sérstökum álitsgjafa Sameinuðu þjóðanna.

    Jói Biden bandaríkjaforseti segir að Albert Bourla, forstjóri
    Pfizer, vilji afhenda um tvo milljarða skammta á næstu 18 mánuðum.

    Nikulás Tesla, serbneskur uppfinningamaður, lagði grunninn að riðstraumskerfum.

    Lofthæna Guðrúnardóttir, lektor við Háskóla Íslands og rektor Listaháskólans,
    tók til máls á ráðstefnunni.

    Jónína Jónsdóttir (kennari í Háskólanum í Brandenburg) tók einnig til máls.

    Jónas Guðmundsson, sviðsstjóri hjá Ríkisskattstjóra, hafði mikið um málið að segja.

    "Það er ótrúlegt hve margir heita Jó-eitthvað," samkvæmt Jóhönnu Jóhannsdóttur, forstöðumanni hjá Háskólanum í Reykjavík.

    """

    tree, _ = _make_tree(text)
    session = PersonsSessionShim()
    tree.process(cast(Session, session), persons)

    session.check(("Katrín Jakobsdóttir", "forsætisráðherra", "kvk"))
    session.check(("Helgi Hrafn", "þingmaður", "kk"))
    session.check(("Jón Jónsson", "sérstakur álitsgjafi Sameinuðu þjóðanna", "kk"))
    session.check(("Jói Biden", "bandaríkjaforseti", "kk"))
    session.check(("Albert Bourla", "forstjóri Pfizer", "kk"))
    session.check(("Nikulás Tesla", "serbneskur uppfinningamaður", "kk"))
    session.check(
        (
            "Lofthæna Guðrúnardóttir",
            "lektor við Háskóla Íslands og rektor Listaháskólans",
            "kvk",
        )
    )
    session.check(("Jónína Jónsdóttir", "kennari í Háskólanum í Brandenburg", "kvk"))
    session.check(("Jónas Guðmundsson", "sviðsstjóri hjá Ríkisskattstjóra", "kk"))
    session.check(
        ("Jóhanna Jóhannsdóttir", "forstöðumaður hjá Háskólanum í Reykjavík", "kvk")
    )

    assert session.is_empty()


def test_person_titles():
    """Check which titles are accepted, and in what form they are stored"""
    accepted = {
        # In the nominative
        "forseta Íslands": "forseti Íslands",
        "sérstökum álitsgjafa Sameinuðu þjóðanna": "sérstakur álitsgjafi Sameinuðu þjóðanna",
        "1. varaforseti Alþingis": "1. varaforseti Alþingis",
        "forstjóra Marels hf.": "forstjóri Marels hf.",
        "ritstjóri Fótbolta.net": "ritstjóri Fótbolta.net",
        "umhverfis- , orku- og loftslagsráðherra": "umhverfis-, orku- og loftslagsráðherra",
        "nýs félags- og vinnumálaráðherra": "nýr félags- og vinnumálaráðherra",
        # Former ministers must not be put back in office
        "fv. forsætisráðherra": "fyrrverandi forsætisráðherra",
        "fyrrv. forsætisráðherra": "fyrrverandi forsætisráðherra",
        "þá forseti lýðveldisins": "þáverandi forseti lýðveldisins",
        "þáv. menntamálaráðherra": "þáverandi menntamálaráðherra",
        "áður framkvæmdastjóri Landsbankans": "fyrrverandi framkvæmdastjóri Landsbankans",
        "formanni Flokks fólksins og félagsmálaráðherra": "formaður Flokks fólksins og "
        "félagsmálaráðherra",
        # Without the text that follows, or what is only true for a while
        "forstjóra Icelandair , í samtali við mbl.is": "forstjóri Icelandair",
        "formaður VR í skriflegu svari við fyrirspurn": "formaður VR",
        "móðir drengs sem er veikur": "móðir drengs",
        "77 ára kennari á eftirlaunum": "kennari á eftirlaunum",
        "25 ára gömlum framherja Vals": "framherji Vals",
        "21 árs leikmaður Vals": "leikmaður Vals",
        "einnig stuðningsmaður KR": "stuðningsmaður KR",
        "nú forsætisráðherra": "forsætisráðherra",
        # Words that are listed one by one, since their endings are ambiguous
        "skólaliða í Breiðholti": "skólaliði í Breiðholti",
        "rafvirki": "rafvirki",
        "bókaútgefanda": "bókaútgefandi",
        "kafara hjá Köfunarþjónustunni": "kafari hjá Köfunarþjónustunni",
        "nýdoktor við Háskóla Íslands": "nýdoktor við Háskóla Íslands",
        "staðarhaldara í Viðey": "staðarhaldari í Viðey",
        "teiknara": "teiknari",
        "tónleikahaldara": "tónleikahaldari",
    }
    for text, title in accepted.items():
        assert persons.clean_title(text) == title, text

    rejected = (
        "",
        "--",
        "142",
        "( 1880 - 1919 )",
        "Friðriksson",
        "Ajax",
        "hvítkál",
        "slökkviliði",
        "mannvirki",
        "flugvöllur forsetans",
        "þeir innanríkisráðherrar",
        "ekki læknir",
        "eins og læknir",
        "utanríkis og þróunarsamvinnuráðherra",
        "ein dóttir",
        "verjandi hans",
        "glæpamaður",
        "var í láni hjá Fjarðabyggð 2015",
    )
    for text in rejected:
        assert persons.clean_title(text) is None, text


def test_locations():
    text = """

    Hans starfaði á Fiskislóð 31b en bjó á Öldugötu 4 í miðbæ höfuðborgar Íslands.   
    Rússland og Norður-Kórea keppa í glímu á föstudaginn.
    Liverpool og Manchester eru borgir í Englandi sem stækkuðu báðar mikið
    á tímum iðnbyltingar.

    Hvannadalshnjúkur í Öræfajökli er hæsti tindur landsins þótt ekki allir viðurkenni
    það, eða sjálfstæði Palestínu. Húsið stóð á sléttunni. Mark Hollendingsins útkljáði
    viðureignina í Svarfaðardal.

    """
    _, tokens_json = _make_tree(text)

    session = LocationsSessionShim()

    # Import locations processor module
    pmod = importlib.import_module("processors.locations")

    tc = TokenContainer(tokens_json, "", 1.0)
    tc.process(cast(Session, session), pmod)

    session.check(("Fiskislóð 31b", "address"))
    session.check(("Öldugata 4", "address"))
    session.check(("Ísland", "country"))
    session.check(("Rússland", "country"))
    session.check(("Norður-Kórea", "country"))
    session.check(("Liverpool", "placename"))
    session.check(("Manchester", "placename"))
    session.check(("England", "country"))
    session.check(("Hvannadalshnjúkur", "placename"))
    session.check(("Öræfajökull", "placename"))
    session.check(("Palestína", "country"))
    session.check(("Svarfaðardalur", "placename"))

    assert session.is_empty()


if __name__ == "__main__":
    """Run tests via command line invocation."""
    test_entities()
    test_persons()
    test_locations()
