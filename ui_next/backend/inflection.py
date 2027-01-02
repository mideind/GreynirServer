"""Words in BÍN, the Database of Icelandic Morphology, and their inflection tables"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from collections import defaultdict

from settings import NoIndexWords

from .common import BIN

Table = Dict[str, Any]

CASES = [("NF", "Nefnifall"), ("ÞF", "Þolfall"), ("ÞGF", "Þágufall"), ("EF", "Eignarfall")]
CATEGORY_NAMES = {
    "kk": "nafnorð, karlkyn", "kvk": "nafnorð, kvenkyn", "hk": "nafnorð, hvorugkyn",
    "so": "sagnorð", "lo": "lýsingarorð", "fs": "forsetning", "st": "samtenging",
    "ao": "atviksorð", "fn": "fornafn", "pfn": "persónufornafn",
    "abfn": "afturbeygt fornafn", "to": "töluorð", "gr": "greinir",
    "nhm": "nafnháttarmerki", "uh": "upphrópun",
}  # fmt: skip


def is_indexed(lemma: str, cat: str) -> bool:
    """Whether the words table can have this word. Prepositions, conjunctions,
    pronouns and adverbs are never stored there, nor are the very common verbs,
    nouns and adjectives listed in config/Index.conf, as they say nothing about
    what an article is about. Don't offer to look those up in the news."""
    return (
        cat in NoIndexWords.CATEGORIES_TO_INDEX
        and (lemma.replace("-", ""), cat) not in NoIndexWords.SET
    )


def as_written(lemma: str, text: str) -> str:
    """The lemma with only those hyphens that are also in the text. The parser adds
    hyphens at the joints of compounds that it has split by itself, as in
    "tækni-vandræði", while that in "tarot-spil" is the author's own."""
    out = ""
    for ch in lemma:
        if ch != "-" or text[len(out) : len(out) + 1] == "-":
            out += ch
    return out


def find_entry(lemma: str, cat: str, form: str, mark: str) -> Tuple[int, str]:
    """Find the BÍN entry that a word belongs to, as (id, compound prefix).
    A lemma and category don't always settle it: "brenna" is two verbs, one
    with the past tense "brann" and the other with "brenndi". The inflected
    form together with its grammatical tag does, so go by those if we can.
    Without a form, the lemma is taken to be spelled as it should be shown."""
    prefix, base = "", lemma
    while True:
        stem = as_written(prefix, form or lemma)
        f = form[len(stem) :] if form.lower().startswith(stem.lower()) else ""
        ids: List[int] = []
        for w in dict.fromkeys(x for x in (f, f.lower(), f.capitalize()) if x):
            for e in BIN.lookup(w)[1]:
                if e.bin_id and (e.ord, e.ofl, e.mark) == (base, cat, mark):
                    ids.append(e.bin_id)
        # lookup_lemmas() doesn't know words without a singular ("tengsl")
        for e in BIN.lookup_lemmas(base)[1] + BIN.lookup(base)[1]:
            if e.bin_id and (e.ord, e.ofl) == (base, cat):
                ids.append(e.bin_id)
        if ids:
            return ids[0], stem
        if "-" not in base:
            # Links from the words table have lost their hyphens: let BÍN's
            # compound analysis tell us where the joints are
            split = [e.ord for e in BIN.lookup(base)[1] if e.ofl == cat and "-" in e.ord]
            if prefix or not split:
                return 0, ""
            base = split[0]
        # Compounds that were put together on the fly carry hyphens in their
        # lemma; only the last part inflects
        head, base = base.split("-", 1)
        prefix += head + "-"


SUBJECTS = {
    "": "ég þú hún við þið þau",
    "SP": "ég þú hún við þið þau",
    "OP-ÞF": "mig þig hana okkur ykkur þau",
    "OP-ÞGF": "mér þér henni okkur ykkur þeim",
    "OP-EF": "mín þín hennar okkar ykkar þeirra",
    "OP-það": "það það það það það það",
}
VOICES = {"GM": "germynd", "MM": "miðmynd"}
MOODS = {"FH": "Framsöguháttur", "VH": "Viðtengingarháttur"}
# Adjectives have well over a hundred forms. Up front we show how the word
# compares and its strong positive forms; the rest goes into named groups.
DEGREES = [
    ("FSB", "Sterk beyging", ""), ("FVB", "Veik beyging", "Veik beyging"),
    ("MST", "Miðstig", "Miðstig"), ("ESB", "Efsta stig, sterk beyging", "Efsta stig"),
    ("EVB", "Efsta stig, veik beyging", "Efsta stig"),
]  # fmt: skip


def paradigm(bin_id: int, prefix: str, cat: str) -> Tuple[List[Table], Optional[Table]]:
    """Inflection tables from BÍN, as {title, group, columns, rows: [{label, cells}]},
    where a cell is a list of {tag, form}. The tag tells apart forms that are
    spelled alike. 'group' names the group that a less common table is folded into.
    Adjectives also get an overview of how they compare, which is returned
    separately since its forms are all in the other tables too."""
    forms: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for k in BIN.lookup_id(bin_id) if bin_id else []:
        # Alternative forms are tagged with a trailing digit, e.g. ÞGFET2
        pair = (k.mark, prefix + k.bmynd)
        key = k.mark.rstrip("23")
        if pair[1] not in [f for _, f in forms[key]]:
            forms[key].append(pair)
    if cat == "abfn":
        # Not in BÍN's inflection tables, but there are only the three
        for c, f in (("ÞF", "sig"), ("ÞGF", "sér"), ("EF", "sín")):
            forms[c] = [(c, f)]
    out: List[Table] = []
    comparison: Optional[Table] = None

    def table(
        title: str,
        cols: List[Tuple[str, str]],
        rws: List[Tuple[str, str]],
        fmt: str,
        group: str = "",
    ) -> None:
        body = [(lab, [forms.get(fmt.format(r=r, c=c), []) for c, _ in cols]) for r, lab in rws]
        body = [b for b in body if any(b[1])]
        keep = [ix for ix in range(len(cols)) if any(b[1][ix] for b in body)]
        if body:
            out.append(
                dict(
                    title=title,
                    group=group or None,
                    columns=[cols[ix][1] for ix in keep],
                    rows=[
                        dict(
                            label=lab,
                            cells=[[dict(tag=t, form=f) for t, f in c[ix]] for ix in keep],
                        )
                        for lab, c in body
                    ],
                )
            )

    genders = [("KK", "Karlkyn"), ("KVK", "Kvenkyn"), ("HK", "Hvorugkyn")]
    numbers = [("ET", "eintala"), ("FT", "fleirtala")]
    if cat in ("kk", "kvk", "hk"):
        for num, nn in numbers:
            cols = [(num, "án greinis"), (num + "gr", "með greini")]
            table(nn.capitalize(), cols, CASES, "{r}{c}")
    elif cat == "so":
        tenses = [("NT", "nútíð"), ("ÞT", "þátíð")]
        ends = ["1P-ET", "2P-ET", "3P-ET", "1P-FT", "2P-FT", "3P-FT"]
        for pre, subj in SUBJECTS.items():
            persons = list(zip(ends, subj.split()))
            for mood, mn in MOODS.items():
                for v, vn in VOICES.items():
                    title = "{0}, {1}".format(mn, vn)
                    extra = ""
                    if pre.startswith("OP"):
                        extra = "Ópersónuleg beyging"
                    elif pre:
                        extra = "Spurnarmyndir"
                    if extra:
                        title += ", " + extra.lower()
                    fmt = (pre + "-" if pre else "") + v + "-" + mood + "-{c}-{r}"
                    table(title, tenses, persons, fmt, extra or (mn if mood == "VH" else ""))
            if not pre:
                nonfinite = [
                    ("NH", "Nafnháttur"), ("SAGNB", "Sagnbót"), ("BH-ST", "Boðháttur, stýfður"),
                    ("BH-ET", "Boðháttur, et."), ("BH-FT", "Boðháttur, ft."),
                ]  # fmt: skip
                table("Aðrir hættir", list(VOICES.items()), nonfinite, "{c}-{r}")
        table("Lýsingarháttur nútíðar", [("LHNT", "")], [("", "Allar myndir")], "{c}{r}", "Lýsingarháttur")
        for deg, dn in (("SB", "sterk"), ("VB", "veik")):
            for num, nn in numbers:
                title = "Lýsingarháttur þátíðar, {0} beyging, {1}".format(dn, nn)
                table(title, genders, CASES, "LHÞT-" + deg + "-{c}-{r}" + num, "Lýsingarháttur")
    elif cat == "lo" and any(m[:3] in ("FSB", "FVB", "MST", "ESB", "EVB") for m in forms):
        steps = [("FSB", "Frumstig"), ("MST", "Miðstig"), ("ESB", "Efsta stig")]
        table("Stigbreyting", genders, steps, "{r}-{c}-NFET")
        if out:
            comparison = out.pop()
            if len(comparison["rows"]) == 1:
                comparison = None  # It has only the one degree
        for deg, dn, group in DEGREES:
            for num, nn in numbers:
                title = "{0}, {1}".format(dn, nn)
                table(title, genders, CASES, deg + "-{c}-{r}" + num, group)
    else:
        for num, nn in numbers:
            table(nn.capitalize(), genders, CASES, "{c}-{r}" + num)
        table("Beyging", numbers, CASES, "{r}{c}")
        table("Beyging", [("", "")], CASES, "{r}{c}")
    return out, comparison


def inflection(
    lemma: str, category: str, *, form: str = "", tag: str = "", bin_id: int = 0
) -> Dict[str, Any]:
    """How a word inflects. The form and its tag, or a BÍN id, single out one
    of several words that are spelled alike."""
    found, prefix = find_entry(lemma, category, form, tag)
    if bin_id and any(k.ofl == category for k in BIN.lookup_id(bin_id)):
        found = bin_id
    tables, comparison = paradigm(found, prefix, category)
    return dict(
        binId=found or None,
        # With a prefix, the tables were made by our compounder on the pattern of
        # the word's last part. The word itself isn't in BÍN, so don't claim
        # that it is, but name the word that served as the pattern.
        pattern=BIN.lookup_id(found)[0].ord if found and prefix else None,
        comparison=comparison,
        tables=tables,
    )
