# Name Generator

A **phonetic-aware name generator** for games, characters, brands, and creative projects. Given any source phrase, it permutes and samples the letters, scores candidates using real linguistic data, and returns a diverse ranked list of pronounceable names — no two too similar-sounding.

---

## Features

- **Phonetic scoring** — bigram/trigram log-probabilities derived from the Brown corpus (NLTK) ensure generated names feel natural to read and say.
- **Four style vibes** — `generic`, `fantasy`, `scifi`, and `brandable`, each with tuned weights for real-word frequency, compound splits, fantasy/sci-fi letter patterns, and alternation.
- **Real-word & compound detection** — uses `wordfreq` Zipf frequency to flag genuine English words and detect compound splits (e.g., `Fireborn` = Fire + Born).
- **Phonetic deduplication** — clusters results by Metaphone / Soundex / NYSIIS / composite key via `jellyfish`, so the top-N list contains phonetically diverse choices instead of near-duplicates.
- **Interactive CLI** — a friendly menu lets you tweak every setting live and save your preferences to `name_config.json`.
- **One-shot CLI** — pass a phrase and flags directly for scripted/batch use.
- **Library API** — import `generate_names()` directly in your own Python code.
- **Graceful degradation** — all three optional dependencies (`wordfreq`, `nltk`, `jellyfish`) fall back to built-in heuristics if not installed.

---

## Installation

**Python 3.8+** required.

```bash
# Clone the repo
git clone https://github.com/FatStinkyPanda/name_generator.git
cd name_generator

# Install optional (but recommended) dependencies
pip install -r requirements.txt
```

The tool works without any dependencies, but installing them significantly improves name quality.

| Dependency | Effect if missing |
|---|---|
| `wordfreq` | Real-word detection and compound scoring disabled |
| `nltk` (Brown corpus) | Falls back to a small hand-curated bigram table |
| `jellyfish` | Phonetic clustering uses a simple consonant-strip fallback |

---

## Quick Start

### Interactive mode

```bash
python name_tool.py
```

You will see a menu where you can enter any phrase, adjust settings, and save your preferences.

```
============================================================
  Game / Character Name Generator
============================================================
Type a phrase to generate names from, or use a menu command.

Commands:  [s]ettings  [c]onfig file path  [q]uit
Phrase or command >
```

### One-shot mode

```bash
# Basic
python name_tool.py "Magic Portal"

# Sci-fi style, top 15 results
python name_tool.py "Cyber Quest" --vibe scifi --top 15

# Fantasy with phonetic cluster view
python name_tool.py "Dragon Sword" --vibe fantasy --clusters --per-cluster 2

# Reproducible run with a seed
python name_tool.py "Star Forge" --vibe scifi --seed 42

# Save flags as new defaults
python name_tool.py "test" --vibe fantasy --top 20 --phonetic composite --save-config
```

---

## CLI Reference

```
python name_tool.py [phrase] [options]
```

| Flag | Default | Description |
|---|---|---|
| `phrase` | _(interactive)_ | Source phrase to draw letters from |
| `--vibe` | `generic` | Style preset: `generic`, `fantasy`, `scifi`, `brandable` |
| `--top N` | `30` | Number of results to return |
| `--phonetic ALG` | `metaphone` | Deduplication algorithm: `metaphone`, `soundex`, `nysiis`, `composite` |
| `--per-cluster N` | `1` | Max results per phonetic group |
| `--min-len N` | `4` | Minimum letters per name |
| `--max-len N` | _(input length)_ | Maximum letters per name |
| `--max-consonants N` | `3` | Max consecutive consonants allowed (1 = strict, 3 = loose) |
| `--real-only` | `false` | Only return real words and compound words |
| `--clusters` | `false` | Show phonetic cluster breakdown |
| `--seed N` | _(random)_ | Integer seed for reproducible output |
| `--save-config` | `false` | Persist the current flags to `name_config.json` |

---

## Library API

Import the core module to use the generator programmatically:

```python
from name_generator import generate_names, print_results, print_clusters, VIBES
from config import GeneratorConfig

# --- Simple usage ---
results = generate_names("Magic Portal", vibe="fantasy", top_n=10)
print_results(results, source="Magic Portal")

# --- With clusters ---
results, clusters = generate_names(
    "Dragon Sword",
    vibe="fantasy",
    top_n=20,
    phonetic_algorithm="composite",
    per_cluster=2,
    return_clusters=True,
    seed=99,
)
print_results(results)
print_clusters(clusters)

# --- Using GeneratorConfig ---
cfg = GeneratorConfig(vibe="scifi", top_n=15, min_length=5)
results = generate_names("Cyber Quest", **{
    k: v for k, v in cfg.to_dict().items()
    if k in {"sample_size", "top_n", "max_consonants", "vibe",
             "min_length", "max_length", "require_real_word",
             "phonetic_algorithm", "per_cluster", "seed"}
})
print_results(results)
```

### `generate_names()` signature

```python
generate_names(
    raw_input,          # str  — source phrase
    sample_size=30_000, # int  — candidate pool size
    top_n=30,           # int  — results to return
    max_consonants=3,   # int  — max consecutive consonants (1–5)
    vibe="generic",     # str  — style preset
    min_length=4,       # int  — minimum name length
    max_length=None,    # int  — maximum name length (None = input length)
    require_real_word=False,      # bool — filter to real/compound words only
    phonetic_algorithm="metaphone", # str — dedup algorithm
    per_cluster=1,      # int  — max per phonetic group
    return_clusters=False, # bool — also return cluster dict
    seed=None,          # int  — random seed
)
```

Returns a list of dicts: `{"name", "score", "compound", "is_real", "phonetic_key"}`.

---

## Configuration File

Settings are stored in `name_config.json` next to the scripts. The interactive menu and `--save-config` flag both write to this file.

```json
{
  "sample_size": 30000,
  "top_n": 30,
  "seed": null,
  "max_consonants": 3,
  "vibe": "generic",
  "min_length": 4,
  "max_length": null,
  "require_real_word": false,
  "phonetic_algorithm": "metaphone",
  "per_cluster": 1,
  "show_clusters": false,
  "cluster_view_max_groups": 8,
  "cluster_view_max_per_group": 4
}
```

---

## Style Vibes

| Vibe | Character | Tuning |
|---|---|---|
| `generic` | Balanced, versatile | Equal weight across all signals |
| `fantasy` | Elvish, mythic, lyrical | Boosts `ae`, `th`, `yr`, `el`, `or`-style bigrams; penalizes sci-fi letters |
| `scifi` | Crisp, futuristic | Rewards `x`, `z`, `k`, `q`, `v`; lower bigram weight for alien feel |
| `brandable` | Punchy, memorable | Maximises alternation and edge patterns; ignores real-word scores |

---

## How It Works

1. **Letter extraction** — strips non-alpha characters from the source phrase.
2. **Candidate generation** — if the factorial is small enough, every permutation is tried; otherwise a large random sample is drawn.
3. **Pronounceability filter** — rejects words with no vowels or too many consecutive consonants.
4. **Scoring** — each candidate receives a composite score:
   - **Bigram log-probability** (Brown corpus or built-in table)
   - **Trigram log-probability** (Brown corpus, if available)
   - **Edge score** — rewards common word-start and word-end bigrams
   - **Alternation score** — rewards consonant/vowel alternation, penalises triple-repeats
   - **Vowel-ratio score** — optimal 30–50 % vowel density
   - **Real-word score** (Zipf frequency via `wordfreq`)
   - **Compound-split score** (best two-part split, both real words)
   - **Vibe bonuses** — fantasy bigrams or sci-fi letters
5. **Phonetic clustering** — candidates are grouped by phonetic key; only `per_cluster` entries per group advance to the final list, ensuring diversity.
6. **Ranking & output** — top-N diverse results returned, sorted by descending score.

---

## Project Structure

```
name_generator/
  name_generator.py   # Core library — scoring, generation, clustering
  name_tool.py        # CLI entry point — interactive & one-shot modes
  config.py           # GeneratorConfig dataclass — settings & JSON persistence
  name_config.json    # User preferences (auto-created on first run)
  requirements.txt    # Optional dependencies
  help.txt            # Quick usage examples
```

---

## Requirements

```
wordfreq>=3.0.0
nltk>=3.8.0
jellyfish>=1.0.0
```

Install with:

```bash
pip install -r requirements.txt
```

On first use with NLTK installed, the Brown corpus (~1 MB) will be downloaded automatically.

---

## License

MIT — free to use, modify, and distribute.
