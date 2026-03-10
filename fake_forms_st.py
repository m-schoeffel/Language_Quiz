# -*- coding: utf-8 -*-
"""
Generiert linguistisch plausible Fake-Konjugationsformen für das
Streamlit-Quiz.  Unterstützt drei Schwierigkeitsstufen und liefert
pro Frage einen ``rule_hint`` zur Protokollierung.

Strategien (nach Priorität):
  1. Endungs-Tausch Typ-1 ↔ Typ-2  (-ет↔-ит, -ют↔-ят, …)
  2. Konsonanten-Alternation rückgängig / falsch anwenden
  3. Vokal ё↔е↔о
  4. Reflexiv-Endung -ся↔-сь
  5. Weich-/Hart-Fehler (ь, и↔ы)
  6. Fallback: andere Personenformen desselben Verbs
  7. Notfall: gleiche Person eines anderen Verbs
"""

from __future__ import annotations

import random as _stdlib_random
from typing import Optional

# ──────────────────────────────────────────────────────────────────
# Regelbasierte Austausch-Tabellen
# ──────────────────────────────────────────────────────────────────

_ENDING_SWAPS: list[tuple[str, str, str]] = [
    # (endung_alt, endung_neu, hint)
    ("ет",  "ит",  "Typ-1→2: -ет→-ит"),
    ("ит",  "ет",  "Typ-2→1: -ит→-ет"),
    ("ёт",  "ит",  "ё-Form→Typ-2: -ёт→-ит"),
    ("ют",  "ят",  "Typ-1→2: -ют→-ят"),
    ("ят",  "ют",  "Typ-2→1: -ят→-ют"),
    ("ут",  "ат",  "-ут→-ат"),
    ("ат",  "ут",  "-ат→-ут"),
    ("ешь", "ишь", "Typ-1→2: -ешь→-ишь"),
    ("ишь", "ешь", "Typ-2→1: -ишь→-ешь"),
    ("ёшь", "ишь", "-ёшь→-ишь"),
    ("ем",  "им",  "-ем→-им"),
    ("им",  "ем",  "-им→-ем"),
    ("ём",  "им",  "-ём→-им"),
    ("ете", "ите", "-ете→-ите"),
    ("ите", "ете", "-ите→-ете"),
    ("ёте", "ите", "-ёте→-ите"),
    ("ю",   "у",   "-ю→-у (nach Zischlaut?)"),
    ("у",   "ю",   "-у→-ю"),
]

_CONSONANT_ALTS: list[tuple[str, str, str]] = [
    ("ж",  "д",  "ж↔д Alternation"),
    ("ж",  "г",  "ж↔г Alternation"),
    ("ш",  "с",  "ш↔с Alternation"),
    ("ш",  "х",  "ш↔х Alternation"),
    ("щ",  "ст", "щ↔ст Alternation"),
    ("щ",  "ск", "щ↔ск Alternation"),
    ("ч",  "к",  "ч↔к Alternation"),
    ("ч",  "т",  "ч↔т Alternation"),
    ("вл", "в",  "вл↔в Erweichung"),
    ("пл", "п",  "пл↔п Erweichung"),
    ("бл", "б",  "бл↔б Erweichung"),
    ("мл", "м",  "мл↔м Erweichung"),
]

_VOWEL_SWAPS: list[tuple[str, str, str]] = [
    ("ё", "е", "ё→е Vokalwechsel"),
    ("е", "ё", "е→ё Vokalwechsel"),
    ("ё", "о", "ё→о Vokalwechsel"),
]

_SOFT_HARD: list[tuple[str, str, str]] = [
    ("ь",  "",   "ь entfernt"),
    ("и",  "ы",  "и→ы Verwechslung"),
    ("ы",  "и",  "ы→и Verwechslung"),
]


# ──────────────────────────────────────────────────────────────────
# Hilfsfunktionen
# ──────────────────────────────────────────────────────────────────

def _strip_refl(form: str) -> tuple[str, str]:
    """Trennt Reflexiv-Suffix ab → (base, suffix)."""
    if form.endswith("ся"):
        return form[:-2], "ся"
    if form.endswith("сь"):
        return form[:-2], "сь"
    return form, ""


def _apply_ending_swap(form: str) -> list[tuple[str, str]]:
    base, refl = _strip_refl(form)
    out: list[tuple[str, str]] = []
    for old, new, hint in _ENDING_SWAPS:
        if base.endswith(old):
            fake = base[:-len(old)] + new + refl
            if fake != form:
                out.append((fake, hint))
    return out


def _apply_consonant_alt(form: str) -> list[tuple[str, str]]:
    base, refl = _strip_refl(form)
    out: list[tuple[str, str]] = []
    for alt, orig, hint in _CONSONANT_ALTS:
        # Alternation rückgängig
        if alt in base:
            fake = base.replace(alt, orig, 1) + refl
            if fake != form and len(fake) > 2:
                out.append((fake, f"{hint} (rückgängig)"))
        # Alternation fälschlich einfügen
        if orig in base and alt not in base:
            fake = base.replace(orig, alt, 1) + refl
            if fake != form and len(fake) > 2:
                out.append((fake, f"{hint} (falsch eingefügt)"))
    return out


def _apply_vowel_swap(form: str) -> list[tuple[str, str]]:
    base, refl = _strip_refl(form)
    out: list[tuple[str, str]] = []
    for old, new, hint in _VOWEL_SWAPS:
        if old in base:
            fake = base.replace(old, new, 1) + refl
            if fake != form:
                out.append((fake, hint))
    return out


def _apply_refl_swap(form: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if form.endswith("ся"):
        out.append((form[:-2] + "сь", "-ся→-сь Reflexiv-Fehler"))
    elif form.endswith("сь"):
        out.append((form[:-2] + "ся", "-сь→-ся Reflexiv-Fehler"))
    return out


def _apply_soft_hard(form: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for old, new, hint in _SOFT_HARD:
        if old and old in form:
            fake = form.replace(old, new, 1)
            if fake != form and len(fake) >= 2:
                out.append((fake, hint))
    return out


# ──────────────────────────────────────────────────────────────────
# Öffentliche API
# ──────────────────────────────────────────────────────────────────

def generate_fake_forms(
    verb: dict,
    correct_form: str,
    person: str,
    *,
    difficulty: str = "mittel",
    all_verbs: Optional[list[dict]] = None,
    rng: Optional[_stdlib_random.Random] = None,
    n: int = 2,
) -> tuple[list[str], str]:
    """Erzeugt *n* linguistisch plausible falsche Formen.

    Returns:
        (fakes, rule_hint)  –  Liste der Fakes + beschreibender Hinweis.
    """
    if rng is None:
        rng = _stdlib_random.Random()

    meta = verb.get("meta", {})
    vtype = meta.get("type", 1)
    is_exception = meta.get("exception", False)

    # ── Alle Kandidaten sammeln (Form, Hint) ──
    close: list[tuple[str, str]] = []   # "gefährlich nah"
    far:   list[tuple[str, str]] = []   # "etwas offensichtlicher"

    # 1) Endungs-Tausch  → close
    close.extend(_apply_ending_swap(correct_form))

    # 2) Konsonanten-Alternation  → close
    close.extend(_apply_consonant_alt(correct_form))

    # 3) Vokal ё↔е  → close
    close.extend(_apply_vowel_swap(correct_form))

    # 4) Reflexiv  → close
    close.extend(_apply_refl_swap(correct_form))

    # 5) Weich-/Hart  → far (etwas leichter erkennbar)
    far.extend(_apply_soft_hard(correct_form))

    # 6) Andere Personenformen desselben Verbs → far
    for p, f in verb["forms"].items():
        if f != correct_form and p != person:
            far.append((f, f"Andere Form: {p}→{f}"))

    # ── Deduplizieren ──
    seen: set[str] = {correct_form}

    def _dedup(lst: list[tuple[str, str]]) -> list[tuple[str, str]]:
        clean: list[tuple[str, str]] = []
        for form, hint in lst:
            form = form.strip()
            if form and form not in seen and len(form) >= 2:
                seen.add(form)
                clean.append((form, hint))
        return clean

    close = _dedup(close)
    far   = _dedup(far)

    rng.shuffle(close)
    rng.shuffle(far)

    # ── Auswahl nach Schwierigkeit ──
    result: list[tuple[str, str]] = []

    if difficulty == "schwer":
        # Beide aus "close" (linguistisch nah)
        result = close[:n]
    elif difficulty == "leicht":
        # 1 close + 1 far
        if close:
            result.append(close[0])
        if far:
            result.append(far[0])
        if len(result) < n and close[1:]:
            result.extend(close[1: n - len(result) + 1])
    else:  # mittel
        # Bevorzugt close, dann far
        result = close[:n]
        if len(result) < n:
            result.extend(far[: n - len(result)])

    # Auffüllen falls zu wenig
    combined_remaining = [x for x in (close + far) if x not in result]
    while len(result) < n and combined_remaining:
        result.append(combined_remaining.pop(0))

    # Notfall: Formen anderer Verben
    if len(result) < n and all_verbs:
        others = [v for v in all_verbs if v["lemma"] != verb["lemma"]]
        rng.shuffle(others)
        for ov in others:
            f = ov["forms"].get(person, "")
            if f and f not in seen:
                seen.add(f)
                result.append((f, f"Anderes Verb: {ov['lemma']}"))
            if len(result) >= n:
                break

    result = result[:n]

    # ── Rule-Hint zusammenstellen ──
    type_label = f"Typ-{vtype}"
    exc_label = " (Ausnahme)" if is_exception else ""
    hints_used = [h for _, h in result]
    rule_hint = f"{type_label}{exc_label}, {person} → {correct_form}; " + \
                "Fakes: " + " | ".join(hints_used)

    fakes = [f for f, _ in result]
    return fakes, rule_hint
