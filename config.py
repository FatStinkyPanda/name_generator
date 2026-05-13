"""
Configuration object for the name generator. All settings in one place,
with defaults, validation, and JSON save/load.
"""
import json
import os
from dataclasses import dataclass, asdict, field
from typing import Optional


VALID_VIBES = ("generic", "fantasy", "scifi", "brandable")
VALID_PHONETICS = ("metaphone", "soundex", "nysiis", "composite")


@dataclass
class GeneratorConfig:
    # --- Generation ---
    sample_size: int = 30_000
    top_n: int = 30
    seed: Optional[int] = None  # set for reproducible runs

    # --- Pronounceability ---
    max_consonants: int = 3   # 1 = strict, 2 = balanced, 3 = loose

    # --- Style ---
    vibe: str = "generic"

    # --- Length filtering ---
    min_length: int = 4
    max_length: Optional[int] = None  # None = use full input length

    # --- Filters ---
    require_real_word: bool = False

    # --- Phonetic diversity ---
    phonetic_algorithm: str = "metaphone"
    per_cluster: int = 1   # max results from each phonetic group

    # --- Display ---
    show_clusters: bool = False
    cluster_view_max_groups: int = 8
    cluster_view_max_per_group: int = 4

    def validate(self):
        """Raise ValueError if any setting is invalid."""
        if self.vibe not in VALID_VIBES:
            raise ValueError(f"vibe must be one of {VALID_VIBES}, got {self.vibe!r}")
        if self.phonetic_algorithm not in VALID_PHONETICS:
            raise ValueError(
                f"phonetic_algorithm must be one of {VALID_PHONETICS}, "
                f"got {self.phonetic_algorithm!r}"
            )
        if self.max_consonants < 1 or self.max_consonants > 5:
            raise ValueError("max_consonants must be between 1 and 5")
        if self.top_n < 1:
            raise ValueError("top_n must be at least 1")
        if self.sample_size < 100:
            raise ValueError("sample_size must be at least 100")
        if self.min_length < 1:
            raise ValueError("min_length must be at least 1")
        if self.per_cluster < 1:
            raise ValueError("per_cluster must be at least 1")
        return True

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)

    def save(self, filepath):
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def summary(self):
        """Human-readable summary for display."""
        lines = ["Current configuration:"]
        for key, value in self.to_dict().items():
            lines.append(f"  {key:<25} = {value}")
        return "\n".join(lines)