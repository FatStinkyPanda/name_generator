"""
Friendly interactive name generator tool.

Usage:
  python name_tool.py                    # interactive menu
  python name_tool.py "Magic Portal"     # one-shot with current config
  python name_tool.py --help             # show options
"""
import sys
import argparse
import os

from name_generator import generate_names, print_results, print_clusters, VIBES
from config import GeneratorConfig, VALID_VIBES, VALID_PHONETICS


CONFIG_FILE = "name_config.json"


def load_or_create_config():
    """Load config from disk, or create a default one if missing."""
    if os.path.exists(CONFIG_FILE):
        try:
            cfg = GeneratorConfig.load(CONFIG_FILE)
            cfg.validate()
            return cfg
        except (ValueError, KeyError, TypeError) as e:
            print(f"Warning: bad config file ({e}). Using defaults.")
    cfg = GeneratorConfig()
    cfg.save(CONFIG_FILE)
    return cfg


def run_generation(phrase, cfg):
    """Run name generation with the current config and print results."""
    cfg.validate()
    print(f"\nGenerating names from {phrase!r}...")

    if cfg.show_clusters:
        results, clusters = generate_names(
            phrase,
            sample_size=cfg.sample_size,
            top_n=cfg.top_n,
            max_consonants=cfg.max_consonants,
            vibe=cfg.vibe,
            min_length=cfg.min_length,
            max_length=cfg.max_length,
            require_real_word=cfg.require_real_word,
            phonetic_algorithm=cfg.phonetic_algorithm,
            per_cluster=cfg.per_cluster,
            return_clusters=True,
            seed=cfg.seed,
        )
        print_results(results, source=f"{phrase}  [vibe: {cfg.vibe}]")
        print_clusters(
            clusters,
            max_clusters=cfg.cluster_view_max_groups,
            max_per_cluster=cfg.cluster_view_max_per_group,
        )
    else:
        results = generate_names(
            phrase,
            sample_size=cfg.sample_size,
            top_n=cfg.top_n,
            max_consonants=cfg.max_consonants,
            vibe=cfg.vibe,
            min_length=cfg.min_length,
            max_length=cfg.max_length,
            require_real_word=cfg.require_real_word,
            phonetic_algorithm=cfg.phonetic_algorithm,
            per_cluster=cfg.per_cluster,
            seed=cfg.seed,
        )
        print_results(results, source=f"{phrase}  [vibe: {cfg.vibe}]")


# --- Interactive menu ---

def menu_settings(cfg):
    """Interactive settings menu."""
    settings = [
        ("vibe", "Style preset", VALID_VIBES),
        ("top_n", "Number of results", "int 1-100"),
        ("max_consonants", "Max consonants in a row (1=strict, 3=loose)", "int 1-5"),
        ("phonetic_algorithm", "Phonetic grouping algorithm", VALID_PHONETICS),
        ("per_cluster", "Max results per sound group", "int 1+"),
        ("min_length", "Minimum letters per name", "int 1+"),
        ("max_length", "Maximum letters (blank = no cap)", "int or blank"),
        ("require_real_word", "Only show real words / compounds", "y/n"),
        ("show_clusters", "Show phonetic cluster view", "y/n"),
        ("sample_size", "Candidate pool size", "int 100+"),
        ("seed", "Random seed (blank = random)", "int or blank"),
    ]

    while True:
        print(f"\n{cfg.summary()}\n")
        print("Settings:")
        for i, (key, label, _) in enumerate(settings, 1):
            print(f"  {i:>2}. {label}  (currently: {getattr(cfg, key)})")
        print("   s. Save settings to file")
        print("   r. Reset to defaults")
        print("   b. Back to main menu")

        choice = input("\nChoose setting to change: ").strip().lower()
        if choice in ("b", ""):
            return
        if choice == "s":
            cfg.save(CONFIG_FILE)
            print(f"Saved to {CONFIG_FILE}")
            continue
        if choice == "r":
            confirm = input("Reset all settings to defaults? (y/n): ").strip().lower()
            if confirm == "y":
                new_cfg = GeneratorConfig()
                for key in new_cfg.to_dict():
                    setattr(cfg, key, getattr(new_cfg, key))
                print("Reset to defaults.")
            continue

        try:
            idx = int(choice) - 1
            if not 0 <= idx < len(settings):
                print("Invalid choice.")
                continue
        except ValueError:
            print("Invalid choice.")
            continue

        key, label, hint = settings[idx]
        current = getattr(cfg, key)

        # Show valid options if it's a fixed list
        if isinstance(hint, tuple):
            print(f"\n{label} options: {', '.join(hint)}")
        else:
            print(f"\n{label} ({hint})")
        print(f"Current value: {current}")
        raw = input("New value (blank to cancel): ").strip()
        if not raw:
            continue

        # Convert and assign
        try:
            if isinstance(hint, tuple):
                if raw not in hint:
                    print(f"Must be one of: {', '.join(hint)}")
                    continue
                setattr(cfg, key, raw)
            elif "y/n" in hint:
                setattr(cfg, key, raw.lower().startswith("y"))
            elif "blank" in hint:
                setattr(cfg, key, None if raw == "" else int(raw))
            else:
                setattr(cfg, key, int(raw))
            cfg.validate()
            print(f"Updated {key} = {getattr(cfg, key)}")
        except (ValueError, TypeError) as e:
            print(f"Invalid value: {e}")
            setattr(cfg, key, current)  # roll back


def interactive_loop():
    cfg = load_or_create_config()
    print("=" * 60)
    print("  Game / Character Name Generator")
    print("=" * 60)
    print("Type a phrase to generate names from, or use a menu command.")

    while True:
        print("\nCommands:  [s]ettings  [c]onfig file path  [q]uit")
        raw = input("Phrase or command > ").strip()

        if not raw:
            continue
        if raw.lower() in ("q", "quit", "exit"):
            print("Goodbye!")
            break
        if raw.lower() in ("s", "settings"):
            menu_settings(cfg)
            continue
        if raw.lower() in ("c", "config"):
            print(f"Config file: {os.path.abspath(CONFIG_FILE)}")
            continue

        try:
            run_generation(raw, cfg)
        except Exception as e:
            print(f"Error: {e}")


# --- CLI mode ---

def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate ranked name candidates from a source phrase.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("phrase", nargs="?", help="Source phrase. Omit to enter interactive mode.")
    parser.add_argument("--vibe", choices=VALID_VIBES, help="Style preset.")
    parser.add_argument("--top", type=int, dest="top_n", help="Number of results.")
    parser.add_argument("--phonetic", choices=VALID_PHONETICS, dest="phonetic_algorithm",
                        help="Phonetic grouping algorithm.")
    parser.add_argument("--per-cluster", type=int, help="Max results per sound group.")
    parser.add_argument("--min-len", type=int, dest="min_length", help="Minimum letters per name.")
    parser.add_argument("--max-len", type=int, dest="max_length", help="Maximum letters per name.")
    parser.add_argument("--max-consonants", type=int, help="Max consonants in a row.")
    parser.add_argument("--real-only", action="store_true", dest="require_real_word",
                        help="Only show real words and compounds.")
    parser.add_argument("--clusters", action="store_true", dest="show_clusters",
                        help="Show phonetic cluster view.")
    parser.add_argument("--seed", type=int, help="Random seed for reproducible runs.")
    parser.add_argument("--save-config", action="store_true",
                        help="Save the CLI flags as new defaults in name_config.json.")
    return parser.parse_args()


def main():
    args = parse_args()
    if args.phrase is None:
        interactive_loop()
        return

    cfg = load_or_create_config()
    # Override config from CLI flags
    for key in (
        "vibe", "top_n", "phonetic_algorithm", "per_cluster",
        "min_length", "max_length", "max_consonants",
        "require_real_word", "show_clusters", "seed",
    ):
        val = getattr(args, key, None)
        if val is not None and val is not False:
            setattr(cfg, key, val)

    if args.save_config:
        cfg.save(CONFIG_FILE)
        print(f"Saved settings to {CONFIG_FILE}")

    run_generation(args.phrase, cfg)


if __name__ == "__main__":
    main()