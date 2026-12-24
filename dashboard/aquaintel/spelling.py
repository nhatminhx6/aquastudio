"""Tell a misspelled word from a different word.

One wrong letter usually makes another real Vietnamese word (hồ / hộ, công / Congo), so plain
edit distance is useless here. Only the mistakes people really make are accepted.
"""
from functools import lru_cache
import re
import unicodedata

from .classification import TAXONOMY
from .prices import fold

SYLLABLE = re.compile(r'(?:ngh|ng|nh|gh|gi|kh|ph|qu|th|tr|ch|[bcdghklmnpqrstvx])?'
                      r'(?:uye|uya|uoi|uou|ieu|yeu|oai|oay|oeo|uay|uyu|ai|ao|au|ay|eo|eu|ia|ie|ye|iu|oa|oe|oi|ua|ue|ui|uo|uu|uy|[aeiouy])'
                      r'(?:ch|ng|nh|[cmnpt])?')
# Spellings that sound alike, start of word then end of word.
STARTS = (('ngh', 'ng'), ('gh', 'g'), ('tr', 'ch'), ('gi', 'd'), ('r', 'd'), ('x', 's'), ('k', 'c'), ('f', 'ph'))
ENDS = (('ng', 'n'), ('y', 'i'))
# Real names are not misspellings of each other: tiger is not timer.
NAMES = {fold(w) for group in TAXONOMY.values() for name, aliases in group['entities'].items()
         for text in (name, *aliases) for w in re.findall(r'[^\W\d_]+', text)}


def marks(word):
    """Accents of a word. Hỏi and ngã are mixed up so often that they count as one."""
    return sorted('\u0309' if c == '\u0303' else c for c in unicodedata.normalize('NFD', word.replace('đ', 'd\u0335')) if ord(c) > 127)


def sound(word):
    word = fold(word)
    for old, new in STARTS:
        if word.startswith(old) and not (old == 'k' and word.startswith('kh')):
            word = new+word[len(old):]
            break
    for old, new in ENDS:
        if word.endswith(old):
            return word[:-len(old)]+new
    return word


def near(a, b):
    """One letter added, dropped, changed, or two swapped."""
    if len(a) > len(b):
        a, b = b, a
    i = next((i for i, c in enumerate(a) if c != b[i]), len(a))
    if len(a) < len(b):
        return len(b)-len(a) == 1 and a[i:] == b[i+1:]
    return a[i+1:] == b[i+1:] or a[i:i+2] == b[i:i+2][::-1] and a[i+2:] == b[i+2:]


@lru_cache(maxsize=65536)
def typo(want, word, alone):
    """Is `word` a misspelling of `want`? `alone` means no other word backs the match up."""
    a, b = fold(want), fold(word)
    if a.isdigit() or b.isdigit() or min(len(a), len(b)) < 2:
        return False
    real = [bool(SYLLABLE.fullmatch(w)) for w in (a, b)]
    if not alone and real[0] and real[1]:
        one, two = marks(want), marks(word)
        if a == b:
            # A mark was left out, or hỏi and ngã were swapped.
            return one == two or bool(one and two) and (set(one) < set(two) or set(two) < set(one))
        return one == two and sound(want) == sound(word)
    if min(len(a), len(b)) < 4 or a == b or real[1] and (alone or a in NAMES) or b in NAMES and a in NAMES:
        return False
    if re.sub(r'(.)\1+', r'\1', a) == re.sub(r'(.)\1+', r'\1', b):
        return True
    return max(len(a), len(b)) > (5 if alone else 4) and near(a, b)
