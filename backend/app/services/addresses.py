"""Correct spelling in an address, so the technician, the owner and the customer all read the same thing."""

import re

# How people write each word when they type fast. Only words of an address, and never one that is also a name.
SPELLINGS = {
    "number": r"n[aeiou]+m+b[aeiou]*r",
    "House": r"h(?:ou|oo|au|uo|o|u)[sz]e|h(?:ou|au|uo)s",
    "Street": r"str[aeiou]{0,3}t+e?|st[aeiou]{1,2}rt|ste+t",
    "Phase": r"ph(?:a|ai|e|ei)[sz]e?|fa[sz]e",
    "Sector": r"s[ae](?:c|k|ck|q|x)t[aeiou]r",
    "Block": r"blo+c?[kq]|blo+c",
    "Flat": r"flat+e?|flet|falt",
    "Floor": r"fl(?:oo|oa|ou|o|u)r",
    "Plot": r"pl(?:oo|ou|o)t+|polt",
    "Shop": r"sho+p",
    "Road": r"r(?:oa|ao|ou|oo|o)d",
    "Apartment": r"ap+[aeiou]*r?t+[aeiou]?m[aeiou]n?t",
    "near": r"near|n(?:ee|ia|ae)r",
    "opposite": r"op+[aeiou]?[sz][aeiou]t+e?",
}
_WORDS = re.compile(
    r"\b(?:" + "|".join(f"(?P<w{n}>{pattern})" for n, pattern in enumerate(SPELLINGS.values())) + r")(?![a-z])",
    re.IGNORECASE,
)
_RIGHT = list(SPELLINGS)


def tidy(address: str) -> str:
    """ "hose numbar 14, strat 6" -> "House number 14, Street 6". Numbers, names and every other word stay as they are."""
    return _WORDS.sub(lambda found: _RIGHT[int(found.lastgroup[1:])], address)
