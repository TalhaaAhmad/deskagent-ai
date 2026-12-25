"""Finds dangerous situations in code, before the AI sees the message.

It is better to hand over one harmless chat than to miss one fire.
"""

import re

MESSAGE = (
    "Ye khatarnak ho sakta hai. AC ya machine ko haath na lagayein. Mumkin ho to main switch band karein "
    "aur door rahein. Aag ho to 1122 par call karein. Hamari team aap se rabta karegi.\n"
    "This may be dangerous. Don't touch the unit, switch off the mains if it is safe, and stay away. "
    "If there is a fire, call 1122. Our team will contact you."
)

SMELL = r"(boo?|bu|badboo?|badbu|smell\w*|mehak)"
PATTERNS = [
    rf"\b(jal(?!di)\w*|burn\w*|gas)\b.{{0,20}}\b{SMELL}\b",
    rf"\b{SMELL}\b.{{0,20}}\b(jal(?!di)\w*|burn\w*|gas)\b",
    r"\bjal (rah[aie]|rhi|rha)\b",
    r"\bon fire\b|\bfire\b(?!\s*(place|wall))|\baag\b|\baagh\b",
    r"\bdhu+w?a+n?\b|\bdho+w?an\b|\bsmok(e|ing)\b",
    r"\bspark\w*\b|\bchin?gari\w*\b|\bshola\w*\b",
    r"\bgas\b.{0,15}\b(leak\w*|lik)\b|\bleak\w*\b.{0,15}\bgas\b",
    r"\b(current|curent|karant|karent|bijli)\b.{0,20}\b(lag\w*|mar(ta|ti|a|i)?|jhat\w*|aa rah\w*)\b",
    r"\b(electric\w*)?\s*shock\w*\b|\bjhatk\w+\b|\belectrocut\w*\b",
    r"\b(short circuit|shot circuit|explo\w+|blast|dhamak\w+|phat gay\w+)\b",
    r"جل(?!د)|آگ(?![ےاہ])|دھوا|دھواں|چنگار|کرنٹ|جھٹک|گیس.{0,15}(لیک|بو)|شارٹ سرکٹ|دھماک",
]
DANGER = re.compile("|".join(PATTERNS), re.IGNORECASE | re.DOTALL)


def is_danger(text: str) -> bool:
    return bool(DANGER.search(text))
