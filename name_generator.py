"""
Phonetic-aware game name generator.

Public API:
  generate_names(...)         -- main function, returns ranked candidates
  print_results(...)          -- pretty-print a results list
  print_clusters(...)         -- pretty-print phonetic groupings
  VIBES                       -- dict of vibe presets you can introspect or extend
"""
import random
import math
import string
from itertools import permutations
from collections import Counter, defaultdict
from functools import lru_cache

# --- Optional dependencies ---
try:
    from wordfreq import zipf_frequency
    HAS_WORDFREQ = True
except ImportError:
    HAS_WORDFREQ = False

try:
    import nltk
    from nltk.corpus import brown
    HAS_NLTK = True
except ImportError:
    HAS_NLTK = False

try:
    import jellyfish
    HAS_JELLYFISH = True
except ImportError:
    HAS_JELLYFISH = False


VOWELS = set("aeiou")

# --- Lazy-loaded n-gram tables ---

_BIGRAMS = None
_TRIGRAMS = None
_STARTERS = None
_ENDERS = None
_BIGRAM_TOTAL = 0
_TRIGRAM_TOTAL = 0


def _ensure_ngrams(verbose=False):
    """Load Brown corpus n-grams on first use."""
    global _BIGRAMS, _TRIGRAMS, _STARTERS, _ENDERS, _BIGRAM_TOTAL, _TRIGRAM_TOTAL
    if _BIGRAMS is not None:
        return

    if not HAS_NLTK:
        # Fallback: hand-curated bigrams
        _BIGRAMS = Counter({
            "th": 100, "he": 95, "in": 90, "er": 88, "an": 85, "re": 82,
            "on": 80, "at": 78, "en": 76, "nd": 75, "ti": 73, "es": 72,
            "or": 70, "te": 68, "of": 67, "ed": 66, "is": 65, "it": 64,
            "al": 63, "ar": 62, "st": 61, "to": 60, "nt": 59, "ng": 58,
        })
        _TRIGRAMS = Counter()
        _STARTERS = Counter()
        _ENDERS = Counter()
    else:
        # Try to load Brown; download if missing
        try:
            brown.words()
        except LookupError:
            nltk.download("brown", quiet=not verbose)

        if verbose:
            print("Loading Brown corpus n-grams (first run only)...")
        _BIGRAMS = Counter()
        _TRIGRAMS = Counter()
        _STARTERS = Counter()
        _ENDERS = Counter()
        for word in brown.words():
            w = word.lower()
            if not w.isalpha() or len(w) < 2:
                continue
            for i in range(len(w) - 1):
                _BIGRAMS[w[i:i+2]] += 1
            for i in range(len(w) - 2):
                _TRIGRAMS[w[i:i+3]] += 1
            _STARTERS[w[:2]] += 1
            _ENDERS[w[-2:]] += 1
        if verbose:
            print(f"  Loaded {len(_BIGRAMS):,} unique bigrams")

    _BIGRAM_TOTAL = sum(_BIGRAMS.values()) or 1
    _TRIGRAM_TOTAL = sum(_TRIGRAMS.values()) or 1


# --- Vibe presets ---

VIBES = {
    "generic": {
        "real_word_weight": 30, "compound_weight": 40,
        "bigram_weight": 1.0, "fantasy_bonus": 0, "scifi_bonus": 0,
        "edge_bonus": 1.0, "alternation_bonus": 1.0,
    },
    "fantasy": {
        "real_word_weight": 5, "compound_weight": 15,
        "bigram_weight": 0.7, "fantasy_bonus": 50, "scifi_bonus": 0,
        "edge_bonus": 1.5, "alternation_bonus": 0.8,
    },
    "scifi": {
        "real_word_weight": 5, "compound_weight": 10,
        "bigram_weight": 0.6, "fantasy_bonus": 0, "scifi_bonus": 50,
        "edge_bonus": 1.0, "alternation_bonus": 0.7,
    },
    "brandable": {
        "real_word_weight": 0, "compound_weight": 0,
        "bigram_weight": 1.2, "fantasy_bonus": 10, "scifi_bonus": 5,
        "edge_bonus": 1.5, "alternation_bonus": 1.5,
    },
}

FANTASY_BIGRAMS = {"ae", "th", "yr", "el", "or", "an", "ar", "il", "ya", "ra", "le", "on"}
SCIFI_LETTERS = {"x", "z", "k", "q", "v"}


# --- Pronounceability and scoring ---

def is_pronounceable(word, max_consonants=3):
    if not any(c in VOWELS for c in word.lower()):
        return False
    streak = 0
    for char in word.lower():
        if char in VOWELS:
            streak = 0
        else:
            streak += 1
            if streak > max_consonants:
                return False
    return True


@lru_cache(maxsize=20000)
def real_word_score(word):
    if not HAS_WORDFREQ:
        return 0
    zipf = zipf_frequency(word.lower(), "en")
    if zipf >= 6:
        return 60
    elif zipf >= 4:
        return 100
    elif zipf >= 2:
        return 80
    elif zipf > 0:
        return 30
    return 0


def find_compound_split(word, min_part=3):
    if not HAS_WORDFREQ or len(word) < min_part * 2:
        return 0, None
    best_score = 0
    best_split = None
    for i in range(min_part, len(word) - min_part + 1):
        left, right = word[:i], word[i:]
        ls = real_word_score(left)
        rs = real_word_score(right)
        if ls > 0 and rs > 0:
            total = (ls + rs) / 2
            if total > best_score:
                best_score = total
                best_split = (left, right)
    return best_score, best_split


def _bigram_score(word):
    _ensure_ngrams()
    word = word.lower()
    if len(word) < 2:
        return 0
    log_prob = 0
    count = 0
    for i in range(len(word) - 1):
        bg = word[i:i+2]
        freq = _BIGRAMS.get(bg, 0) + 1
        log_prob += math.log(freq / (_BIGRAM_TOTAL + len(_BIGRAMS)))
        count += 1
    avg = log_prob / count if count else 0
    return (avg + 15) * 10


def _trigram_score(word):
    _ensure_ngrams()
    word = word.lower()
    if len(word) < 3 or not _TRIGRAMS:
        return 0
    log_prob = 0
    count = 0
    for i in range(len(word) - 2):
        tg = word[i:i+3]
        freq = _TRIGRAMS.get(tg, 0) + 1
        log_prob += math.log(freq / (_TRIGRAM_TOTAL + len(_TRIGRAMS)))
        count += 1
    avg = log_prob / count if count else 0
    return (avg + 18) * 5


def _edge_score(word):
    _ensure_ngrams()
    word = word.lower()
    score = 0
    if len(word) >= 2:
        sf = _STARTERS.get(word[:2], 0)
        ef = _ENDERS.get(word[-2:], 0)
        if sf > 100: score += 30
        elif sf > 10: score += 10
        if ef > 100: score += 30
        elif ef > 10: score += 10
    return score


def _alternation_score(word):
    word = word.lower()
    pattern = "".join("v" if c in VOWELS else "c" for c in word)
    alternations = sum(1 for i in range(len(pattern) - 1) if pattern[i] != pattern[i+1])
    penalty = 0
    for i in range(len(word) - 2):
        if word[i] == word[i+1] == word[i+2]:
            penalty += 40
    return alternations * 5 - penalty


def _vowel_ratio_score(word):
    word = word.lower()
    vc = sum(1 for c in word if c in VOWELS)
    ratio = vc / len(word)
    if 0.30 <= ratio <= 0.50:
        return 20
    elif 0.20 <= ratio < 0.30 or 0.50 < ratio <= 0.60:
        return 0
    return -30


def _vibe_bonuses(word, vibe):
    word = word.lower()
    score = 0
    if vibe["fantasy_bonus"]:
        for bg in FANTASY_BIGRAMS:
            if bg in word:
                score += vibe["fantasy_bonus"] / len(FANTASY_BIGRAMS) * 3
    if vibe["scifi_bonus"]:
        for letter in SCIFI_LETTERS:
            if letter in word:
                score += vibe["scifi_bonus"] / 2
    return score


def score_word(word, vibe_name="generic"):
    vibe = VIBES.get(vibe_name, VIBES["generic"])
    word_lower = word.lower()
    real_score = real_word_score(word_lower)
    compound, parts = find_compound_split(word_lower)
    bg = _bigram_score(word_lower)
    tg = _trigram_score(word_lower)
    edge = _edge_score(word_lower)
    alt = _alternation_score(word_lower)
    vr = _vowel_ratio_score(word_lower)
    vibes_bonus = _vibe_bonuses(word_lower, vibe)
    total = (
        real_score * (vibe["real_word_weight"] / 100)
        + compound * (vibe["compound_weight"] / 100)
        + bg * vibe["bigram_weight"]
        + tg * 0.5
        + edge * vibe["edge_bonus"]
        + alt * vibe["alternation_bonus"]
        + vr + vibes_bonus
    )
    return total, parts


# --- Phonetic clustering ---

@lru_cache(maxsize=20000)
def phonetic_key(word, algorithm="metaphone"):
    if not HAS_JELLYFISH:
        return "".join(c for c in word.lower() if c not in VOWELS)
    if algorithm == "metaphone":
        return jellyfish.metaphone(word)
    elif algorithm == "soundex":
        return jellyfish.soundex(word)
    elif algorithm == "nysiis":
        return jellyfish.nysiis(word)
    elif algorithm == "composite":
        return f"{jellyfish.metaphone(word)}|{jellyfish.soundex(word)}"
    return jellyfish.metaphone(word)


def diversify_results(results, top_n, algorithm="metaphone", per_cluster=1):
    diverse = []
    cluster_counts = Counter()
    clusters = defaultdict(list)
    for r in results:
        key = phonetic_key(r["name"], algorithm)
        r["phonetic_key"] = key
        clusters[key].append(r)
    for r in results:
        key = r["phonetic_key"]
        if cluster_counts[key] < per_cluster:
            diverse.append(r)
            cluster_counts[key] += 1
            if len(diverse) >= top_n:
                break
    return diverse, dict(clusters)


# --- Main entry point ---

def generate_names(
    raw_input,
    sample_size=30_000,
    top_n=30,
    max_consonants=3,
    vibe="generic",
    min_length=4,
    max_length=None,
    require_real_word=False,
    phonetic_algorithm="metaphone",
    per_cluster=1,
    return_clusters=False,
    seed=None,
):
    """
    Generate phonetically diverse, ranked name candidates from a phrase.
    """
    if seed is not None:
        random.seed(seed)

    letters = [c.lower() for c in raw_input if c.isalpha()]
    if not letters:
        return ([], {}) if return_clusters else []

    if max_length is None:
        max_length = len(letters)

    candidates = set()
    factorial_full = math.factorial(len(letters))

    if factorial_full <= 50_000 and max_length == len(letters) and min_length == len(letters):
        for p in permutations(letters):
            candidates.add("".join(p))
    else:
        attempts = 0
        max_attempts = sample_size * 5
        while len(candidates) < sample_size and attempts < max_attempts:
            attempts += 1
            length = random.randint(min_length, max_length)
            sample = random.sample(letters, min(length, len(letters)))
            candidates.add("".join(sample))

    scored_results = []
    for word in candidates:
        if not is_pronounceable(word, max_consonants=max_consonants):
            continue
        score, parts = score_word(word, vibe_name=vibe)
        is_real = False
        if HAS_WORDFREQ:
            is_real = zipf_frequency(word, "en") > 2
        if require_real_word and not is_real and not parts:
            continue
        scored_results.append({
            "name": word.capitalize(),
            "score": round(score, 1),
            "compound": " + ".join(p.capitalize() for p in parts) if parts else None,
            "is_real": is_real,
        })

    scored_results.sort(key=lambda r: -r["score"])
    pool_size = min(len(scored_results), top_n * 10)
    pool = scored_results[:pool_size]
    diverse, clusters = diversify_results(
        pool, top_n=top_n,
        algorithm=phonetic_algorithm,
        per_cluster=per_cluster,
    )

    if return_clusters:
        return diverse, clusters
    return diverse


# --- Pretty printers ---

def print_results(results, source="", show_phonetic=True):
    if source:
        print(f"\n{'=' * 80}")
        print(f"Source: {source!r}")
        print('=' * 80)
    if not results:
        print("  (no candidates found)")
        return
    if show_phonetic:
        print(f"  {'Score':>7}  {'Name':<18} {'Phonetic':<10} {'Type':<10} {'Compound'}")
        print(f"  {'-' * 7}  {'-' * 18} {'-' * 10} {'-' * 10} {'-' * 30}")
        for r in results:
            type_tag = "REAL" if r["is_real"] else ("COMPOUND" if r["compound"] else "NOVEL")
            compound = r["compound"] or ""
            phonetic = r.get("phonetic_key", "")
            print(f"  {r['score']:>7.1f}  {r['name']:<18} {phonetic:<10} {type_tag:<10} {compound}")
    else:
        print(f"  {'Score':>7}  {'Name':<20} {'Type':<10} {'Compound'}")
        for r in results:
            type_tag = "REAL" if r["is_real"] else ("COMPOUND" if r["compound"] else "NOVEL")
            compound = r["compound"] or ""
            print(f"  {r['score']:>7.1f}  {r['name']:<20} {type_tag:<10} {compound}")


def print_clusters(clusters, max_clusters=10, max_per_cluster=5):
    print(f"\n{'=' * 80}")
    print("Phonetic clusters (groups of similar-sounding alternatives)")
    print('=' * 80)
    sorted_clusters = sorted(
        clusters.items(),
        key=lambda kv: -max(r["score"] for r in kv[1]),
    )
    for key, members in sorted_clusters[:max_clusters]:
        members_sorted = sorted(members, key=lambda r: -r["score"])
        print(f"\n  [{key}]  ({len(members)} variant{'s' if len(members) != 1 else ''})")
        for r in members_sorted[:max_per_cluster]:
            tag = "REAL" if r["is_real"] else ("COMPOUND" if r["compound"] else "")
            print(f"    {r['score']:>6.1f}  {r['name']:<18} {tag}")