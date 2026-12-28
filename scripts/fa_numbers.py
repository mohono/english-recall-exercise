"""Write the Persian numbers used in TED-Ed narration, keeping Latin names intact."""
import re


_SMALL = (
    "صِفْر", "یِک", "دُو", "سِه", "چَهار", "پَنْج", "شِش", "هَفْت", "هَشْت", "نُه",
    "دَه", "یازْدَه", "دَوازْدَه", "سیزْدَه", "چَهارْدَه", "پانْزْدَه", "شانْزْدَه",
    "هِفْدَه", "هِجْدَه", "نوزْدَه",
)
_TENS = ("", "", "بیسْت", "سی", "چِهِل", "پَنْجاه", "شَصْت", "هَفْتاد", "هَشْتاد", "نَوَد")
_HUNDREDS = ("", "صَد", "دُویسْت", "سیصَد", "چَهارْصَد", "پانْصَد", "شِشْصَد",
             "هَفْتْصَد", "هَشْتْصَد", "نُهْصَد")
_NUMBER = re.compile(r"[۰-۹]+(?:٬[۰-۹]+)*(?:٫[۰-۹]+)?٪?")
_PERCENT = re.compile(r" دَ?رْ?صَ?د")


def _integer(n):
    if n < 20:
        return _SMALL[n]
    if n < 100:
        head, rest = _TENS[n // 10], n % 10
    elif n < 1000:
        head, rest = _HUNDREDS[n // 100], n % 100
    else:
        thousands, rest = divmod(n, 1000)
        head = "هِزار" if thousands == 1 else _integer(thousands) + " هِزار"
    return head + (" وُ " + _integer(rest) if rest else "")


def _read_number(match):
    token = match.group()
    whole, _, digits = token.removesuffix("٪").partition("٫")
    if "٬" in whole and not re.fullmatch(r"[۰-۹]{1,3}(?:٬[۰-۹]{3})+", whole):
        raise ValueError(f"Check thousands separators in {token}")
    n = int(whole.replace("٬", ""))
    if n >= 1_000_000 or len(digits) > 3:
        raise ValueError(f"Check the spoken form of {token}")
    words = _integer(n)
    if digits == "۵" and n:
        words += " وُ نیم"
    elif digits:
        # Count decimal places before parsing the digits. ۰٫۰۹۵ is 95 thousandths.
        unit = {1: "دَهُم", 2: "صَدُم", 3: "هِزارُم"}[len(digits)]
        fraction = _integer(int(digits)) + " " + unit
        words = words + " مُمَیِّزِ " + fraction if n else fraction
        if token.endswith("٪") or _PERCENT.match(match.string, match.end()):
            words += "ِ"
    if token.endswith("٪"):
        words += " دَرْصَد"
    # Keep suffixes joined in forms such as ۳۵سالگی and ۲۴۰نفره.
    if match.string[match.end():match.end() + 1].isalpha():
        words += "\u200c"
    return words


def spell_numbers(text):
    # ASCII digits in H5N1, A320, S&P 500 and 4K belong to the Latin expression.
    return _NUMBER.sub(_read_number, text)
