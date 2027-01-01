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


    This module handles queries related to currencies and exchange rates.

"""

# TODO: Bug: "30 dollarar eru 3.801 krónUR." [!!!] Fix using is_plural
# TODO: Answer for exch rate should be of the form ISK 2000 = USD 14,65
# TODO: "hvað eru 10 evrur í íslenskum krónum"
# TODO: "Hvert er gengi krónunnar?"

from typing import Any, Dict, List, Mapping, Optional, Sequence, cast

import cachetools
import random
import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from icespeak import gssml
import requests

from queries import Query, QueryStateDict
from queries.util import (
    iceformat_float,
    gen_answer,
    is_plural,
    read_grammar_file,
)
from tree import Result, Node, NonterminalNode


# Lemmas of keywords that could indicate that the user is trying to use this module
TOPIC_LEMMAS: Sequence[str] = [
    "gengi",
    "gengisvísitala",
    "gjaldmiðill",
    "króna",
    "pund",
    "sterlingspund",
    "dollari",
    "evra",
    "rand",
    "jen",
    "júan",
    "franki",
    "dalur",
    "bandaríkjadalur",
    "kanadadalur",
    "rúbla",
]


def help_text(lemma: str) -> str:
    """Help text to return when query processor is unable to parse a query but
    one of the above lemmas is found in it"""
    return "Ég get svarað ef þú spyrð til dæmis: {0}?".format(
        random.choice(
            (
                "Hvert er gengi dollarans",
                "Hvert er gengi evru gagnvart dollara",
                "Hvað eru tíu þúsund krónur margar evrur",
                "Hvað er einn dollari margar krónur",
                "Hvað eru sextán hundruð krónur mikið í evrum",
                "Hvað eru hundrað danskar krónur í evrum",
                "Hvert er gengi pundsins gagnvart krónunni",
                "Hvað eru sex rúblur mikið",
            )
        )
    )


_CURRENCY_QTYPE = "Currency"

# Indicate that this module wants to handle parse trees for queries,
# as opposed to simple literal text strings
HANDLE_TREE = True

# The grammar nonterminals this module wants to handle
QUERY_NONTERMINALS = {"QCurrency"}

# The context-free grammar for the queries recognized by this plug-in module
GRAMMAR = read_grammar_file("currency")

NON_KVK_CURRENCY_GENDERS: Mapping[str, str] = {
    # KK
    "USD": "kk",
    "CHF": "kk",
    "CAD": "kk",
    # HK
    "GBP": "hk",
    "JPY": "hk",
    "PLN": "hk",
    "CNY": "hk",
    "RMB": "hk",
    "ZAR": "hk",
}


def add_currency(curr: str, result: Result) -> None:
    if "currencies" not in result:
        result.currencies = []
    rn = cast(List[str], cast(Any, result).currencies)
    rn.append(curr)


def QCurrency(node: Node, params: QueryStateDict, result: Result) -> None:
    """Currency query"""
    result.qtype = "Currency"
    result.qkey = result._canonical


def QCurNumberWord(node: Node, params: QueryStateDict, result: Result) -> None:
    if isinstance(result._canonical, (int, float)):
        if "numbers" not in result:
            result["numbers"] = []
        result["numbers"].append(result._canonical)


def QCurUnit(node: Node, params: QueryStateDict, result: Result) -> None:
    """Obtain the ISO currency code from the last three
    letters in the child nonterminal name."""
    child = cast(NonterminalNode, node.child)
    currency = child.nt_base[-3:]
    add_currency(currency, result)


def QCurExchangeRate(node: Node, params: QueryStateDict, result: Result) -> None:
    result.op = "exchange"
    result.desc = result._text


def QCurGeneralRate(node: Node, params: QueryStateDict, result: Result) -> None:
    result.op = "general"
    result.desc = result._text


def QCurGeneralCost(node: Node, params: QueryStateDict, result: Result) -> None:
    result.op = "general"
    result.desc = result._text


def QCurCurrencyIndex(node: Node, params: QueryStateDict, result: Result) -> None:
    result.op = "index"
    result.desc = result._text
    add_currency("GVT", result)


def QCurConvertAmount(node: Node, params: QueryStateDict, result: Result) -> None:
    # Hvað eru [X] margir [Y] - this is the X part
    amount: Optional[Node] = node.first_child(lambda n: n.has_t_base("amount"))
    if amount is not None:
        # Found an amount terminal node
        amt = amount.contained_amount
        if amt:
            result.amount, curr = amt
            add_currency(curr, result)
    elif "numbers" in result:
        # Number words
        result.amount = result.numbers[0]
    else:
        # Error!
        result.amount = 0
        # In this case, we assume that a QCurUnit node was present
        # and the currency code has thus already been picked up
    result.desc = result._text


def QCurConvertTo(node: Node, params: QueryStateDict, result: Result) -> None:
    # Hvað eru [X] margir [Y] - this is the Y part
    result.currency = result._nominative


def QCurMuch(node: Node, params: QueryStateDict, result: Result) -> None:
    # 'Hvað eru þrír dollarar mikið [í evrum]?'
    # We assume that this means conversion to ISK if no currency is specified
    if "currency" not in result:
        result.currency = "krónur"
        add_currency("ISK", result)


def QCurAmountConversion(node: Node, params: QueryStateDict, result: Result) -> None:
    result.op = "convert"


_CURR_CACHE_TTL = 3600  # seconds
_CURR_TIMEOUT = 5  # seconds

# Reference rates from the Central Bank of Iceland: the latest value of each time series
_CBI_URL = (
    "https://www.sedlabanki.is/xmltimeseries/Default.aspx"
    "?DagsFra=LATEST&GroupID=9&Type=xml"
)
# The time series that contain mid rates
_CBI_SERIES: Mapping[str, str] = {
    "4055": "USD",
    "4061": "DKK",
    "4064": "EUR",
    "4085": "JPY",
    "4088": "CAD",
    "4091": "NOK",
    "4103": "GBP",
    "4106": "CHF",
    "4109": "SEK",
}
# Series that are no longer updated keep their last value, so we need to check its age.
# This allows for long holidays.
_CBI_MAX_AGE = timedelta(days=14)

# The European Central Bank has rates, versus the euro, for some additional currencies
_ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"


def _fetch_xml(url: str) -> ET.Element:
    resp = requests.get(url, timeout=_CURR_TIMEOUT)
    resp.raise_for_status()
    return ET.fromstring(resp.content)


def _fetch_cbi_rates() -> Dict[str, float]:
    """Fetch the rates of the Central Bank of Iceland, in ISK"""
    rates: Dict[str, float] = {}
    oldest = datetime.now() - _CBI_MAX_AGE
    for series in _fetch_xml(_CBI_URL).iter("TimeSeries"):
        currency = _CBI_SERIES.get(series.get("ID", ""))
        date = series.findtext(".//Entry/Date")
        value = series.findtext(".//Entry/Value")
        if currency and date and value:
            # The date is in the form 12/30/2026 12:00:00 AM
            if datetime.strptime(date.split()[0], "%m/%d/%Y") >= oldest:
                rates[currency] = float(value)
    return rates


def _fetch_ecb_rates(eur_isk: float) -> Dict[str, float]:
    """Fetch the rates of the European Central Bank, converted to ISK"""
    return {
        el.attrib["currency"]: eur_isk / float(el.attrib["rate"])
        for el in _fetch_xml(_ECB_URL).iter()
        if "currency" in el.attrib and "rate" in el.attrib
    }


# Failures are not cached, so that we recover from them as soon as possible
@cachetools.cached(cachetools.TTLCache(1, _CURR_CACHE_TTL))
def _fetch_exchange_rates_or_raise() -> Dict[str, float]:
    rates = _fetch_cbi_rates()
    if "EUR" not in rates:
        raise ValueError("No current rate for the euro")
    try:
        # The rates of the Icelandic bank take precedence
        rates = {**_fetch_ecb_rates(rates["EUR"]), **rates}
    except Exception as e:
        # We can do without the additional currencies
        logging.warning(f"Error fetching exchange rate data from {_ECB_URL}: {e}")
    rates.pop("ISK", None)
    return rates


def _fetch_exchange_rates() -> Optional[Dict[str, float]]:
    """Fetch the ISK value of each currency, or None if that fails"""
    try:
        return _fetch_exchange_rates_or_raise()
    except Exception as e:
        logging.warning(f"Error fetching exchange rate data from {_CBI_URL}: {e}")
        return None


def fetch_exchange_rates() -> Optional[Dict[str, float]]:
    """Fetch exchange rate data using cache"""
    return _fetch_exchange_rates()


def _query_exchange_rate(curr1: str, curr2: str) -> Optional[float]:
    """Returns exchange rate of two ISO 4217 currencies"""
    # print("Gengi {0} gagnvart {1}".format(curr1, curr2))

    # A currency is always worth 1 of itself
    if curr1 == curr2:
        return 1

    # Get exchange rate data
    xr = _fetch_exchange_rates()
    if xr is None:
        return None

    # Make a copy, since the original is in the cache
    xr = {**xr, "ISK": 1.0}

    # ISK currency index (basket), 'gengisvísitala'
    if curr1 == "GVT" and "GVT" in xr:
        return xr["GVT"]
    # Foreign currency vs. foreign currency
    elif curr1 in xr and curr2 in xr and xr[curr2] != 0:
        return xr[curr1] / xr[curr2]

    return None


def _clean_voice_answer(s: str) -> str:
    """Clean up potential errors in speech recognised text."""
    s = s.replace("slot í", "slotí")
    s = s.replace(" dollars ", " Bandaríkjadals ")
    return s


def sentence(state: QueryStateDict, result: Result) -> None:
    """Called when sentence processing is complete"""
    q: Query = state["query"]
    if "qtype" in result and "op" in result:
        # Successfully matched a query type
        val = None
        target_currency = "ISK"
        target_gender = None
        suffix = ""
        verb = "er"

        if result.op == "index":
            # target_currency = "GVT"
            val = _query_exchange_rate("GVT", "")
            target_gender = "kk"
        elif result.op == "exchange":
            # 'Hvert er gengi evru gagnvart dollara?'
            # The answer is an amount in the latter currency
            target_currency = result.currencies[1]
            val = _query_exchange_rate(result.currencies[0], result.currencies[1])
            target_gender = "kk"
        elif result.op == "general":
            # 'Hvert er gengi dollarans?'
            val = _query_exchange_rate(result.currencies[0], "ISK")
            if val:
                suffix = "krónur" if is_plural(val) else "króna"
        elif result.op == "convert":
            # 'Hvað eru 100 evrur margar krónur?'
            suffix = result.currency  # 'krónur'
            verb = "eru" if is_plural(result.amount) else "er"
            target_currency = result.currencies[1]
            val = _query_exchange_rate(result.currencies[0], result.currencies[1])
            val = val * result.amount if val else None
        else:
            raise Exception(f"Unknown operator: {result.op}")

        if val:
            if target_currency == "ISK" and val >= 10:
                # For ISK, round to whole numbers
                val = round(val, 0)
            elif val >= 0.1:
                val = round(val, 2)
            else:
                # One króna is less than a hundredth of most other currencies
                val = round(val, 4)
            answer = iceformat_float(val)
            response = dict(answer=answer)
            if target_gender is None:
                target_gender = NON_KVK_CURRENCY_GENDERS.get(target_currency, "kvk")
            from_gender = NON_KVK_CURRENCY_GENDERS.get(result.currencies[0], "kvk")
            voice_answer = "{0} {1} {2}{3}.".format(
                gssml(result.desc, type="floats", gender=from_gender),
                verb,
                gssml(
                    val,
                    type="float",
                    case="nf",
                    gender=target_gender,
                    comma_null=(target_currency != "ISK"),
                ),
                (" " + suffix) if suffix else "",
            ).capitalize()
            voice_answer = _clean_voice_answer(voice_answer)
            q.set_answer(response, answer, voice_answer)
            q.set_source("Seðlabanki Íslands")
        else:
            # FIXME: This error could occur under circumstances where something
            # other than currency lookup failed. Refactor.
            # Ekki tókst að fletta upp gengi
            q.set_answer(*gen_answer("Ekki tókst að fletta upp gengi gjaldmiðla"))

        q.set_key(target_currency)
        # Store the amount in the query context
        q.set_context({"amount": {"currency": target_currency, "number": val}})
        q.set_qtype(_CURRENCY_QTYPE)

        return

    q.set_error("E_QUERY_NOT_UNDERSTOOD")
