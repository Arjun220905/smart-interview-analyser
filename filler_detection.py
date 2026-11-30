import re


def count_filler_words(text):
    return len(re.findall(r"\b(?:um|uh|like|basically|actually)\b", text, re.IGNORECASE))
