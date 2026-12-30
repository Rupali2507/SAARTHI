"""Spoken numbers to digits, in English, Hindi and Hinglish. Plain dictionaries."""
# ruff: noqa: SIM905  (long word lists read better as text)

import re

# Position in the list is the value (0 to 99).
HINDI_ROMAN = """shunya ek do teen chaar paanch chhe saat aath nau das gyarah barah
terah chaudah pandrah solah satrah atharah unnis bees ikkis bais teis chaubis
pachees chhabbis sattais atthais untees tees ikattees battees taintees chauntees
paintees chhattees saintees adtees untalees chalees iktalees bayalees taintalees
chauvalees paintalees chhiyalees saintalees adtalees unchaas pachaas ikyavan bavan
tirpan chauvan pachpan chhappan sattavan atthavan unsath saath iksath basath
tirsath chausath painsath chhiyasath sadsath adsath unhattar sattar ikhattar
bahattar tihattar chauhattar pachhattar chhihattar satattar athhattar unasi assi
ikyasi bayasi tirasi chaurasi pachasi chhiyasi sattasi atthasi navasi nabbe
ikyanve banve tiranve chauranve pachanve chhiyanve sattanve atthanve
ninyanve""".split()
HINDI = """शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह
सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस
इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस
तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन
पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ
उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी
अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे
बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे""".split()
ENGLISH = """zero one two three four five six seven eight nine ten eleven twelve
thirteen fourteen fifteen sixteen seventeen eighteen nineteen""".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()

WORDS = {w: i for i, w in enumerate(HINDI_ROMAN)}
WORDS |= {w: i for i, w in enumerate(HINDI)}
WORDS |= {w: i for i, w in enumerate(ENGLISH)}
WORDS |= {w: 20 + 10 * i for i, w in enumerate(TENS)}
# Other common spellings.
WORDS |= {"char": 4, "panch": 5, "paach": 5, "पांच": 5, "che": 6, "chah": 6, "छः": 6}
WORDS |= {"pachis": 25, "pachas": 50, "dedh": 1.5, "डेढ़": 1.5, "dhai": 2.5, "ढाई": 2.5}

MULTIPLIERS = {"hundred": 100, "sau": 100, "सौ": 100}
MULTIPLIERS |= {
    "thousand": 1000,
    "hazaar": 1000,
    "hazar": 1000,
    "हज़ार": 1000,
    "हजार": 1000,
}
MODIFIERS = {"sawa": 0.25, "सवा": 0.25, "saadhe": 0.5, "sade": 0.5, "साढ़े": 0.5}
MODIFIERS |= {"paune": -0.25, "पौने": -0.25}
POINT = {"point", "dashmalav", "दशमलव", "पॉइंट"}
UNITS = {
    "bar": "bar",
    "बार": "bar",
    "psi": "psi",
    "kg": "kg",
    "kilo": "kg",
    "किलो": "kg",
    "v": "V",
    "volt": "V",
    "volts": "V",
    "वोल्ट": "V",
    "degree": "C",
    "degrees": "C",
    "celsius": "C",
    "डिग्री": "C",
}

TOKEN = re.compile(
    r"(?<![\w.])-?\d+(?:\.\d+)?|\d+(?:\.\d+)?|[a-z\u0900-\u0963\u0970-\u097f]+"
)


def _tokens(text: str) -> list[str]:
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())  # 1,200 -> 1200
    return TOKEN.findall(text)


def _value(token: str) -> float | None:
    if token.lstrip("-")[:1].isdigit():
        return float(token)
    return WORDS.get(token)


def _is_two(tokens: list[str], i: int) -> bool:
    """'do' is Hindi for two, but also an English verb."""
    around = tokens[max(i - 1, 0) : i] + tokens[i + 1 : i + 2]
    return len(tokens) == 1 or any(
        t in UNITS or t in POINT or t in MULTIPLIERS or t in MODIFIERS or t in WORDS
        for t in around
    )


def _whole(tokens: list[str], i: int) -> tuple[float, int] | None:
    """Read one number starting at i. Returns (value, next position)."""
    total, current, last = 0.0, None, None
    while i < len(tokens):
        token = tokens[i]
        value = _value(token)
        if token == "do" and not _is_two(tokens, i):
            value = None
        if token in MULTIPLIERS:
            scale = MULTIPLIERS[token]
            if scale == 100:
                current = (current or 1) * 100
            else:
                total, current = total + (current or 1) * scale, None
            last = "scale"
        elif value is not None:
            if current is None and last != "word":
                current = value
            elif last == "scale" and value < 100:
                current = (current or 0) + value
            elif last == "word" and current % 100 in range(20, 100, 10) and value < 10:
                current += value  # "twenty five"
            else:
                break  # a second, separate number
            last = "word"
        elif token == "and" and last == "scale":
            pass
        else:
            break
        i += 1
    if last is None:
        return None
    return total + (current or 0), i


def extract_numbers(text: str) -> list[float]:
    """Every number said. An empty list means: ask again, never guess."""
    tokens, found, i = _tokens(text), [], 0
    while i < len(tokens):
        modifier = MODIFIERS.get(tokens[i])
        sign = -1 if tokens[i] == "minus" else 1
        if modifier is not None or sign < 0:
            i += 1
        read = _whole(tokens, i)
        if read is None:
            if modifier is not None:
                return []  # "saadhe" with no number after it was misheard
            i += 1
            continue
        number, i = read
        if i < len(tokens) and tokens[i] in POINT:
            digits = ""
            i += 1
            while i < len(tokens):
                value = _value(tokens[i])
                if value is None or value != int(value) or value < 0:
                    break
                digits += tokens[i] if tokens[i].isdigit() else str(int(value))
                i += 1
            if not digits:
                return []
            number += float(f"0.{digits}")
        if tokens[i : i + 3] == ["and", "a", "half"]:
            number, i = number + 0.5, i + 3
        found.append(round(sign * (number + (modifier or 0)), 4))
    return found


def extract_unit(text: str) -> str | None:
    """The unit said, or None."""
    return next((UNITS[t] for t in _tokens(text) if t in UNITS), None)


def same_unit(said: str, expected: str) -> bool:
    """A pack may write "volts" or "Volt" for the unit heard as "V"."""
    wanted = expected.strip().lower()
    return said.lower() == UNITS.get(wanted, wanted).lower()


def format_number(number: float) -> str:
    return str(int(number)) if number.is_integer() else str(number)
