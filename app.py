# -*- coding: utf-8 -*-
"""
Russisch-Quiz: Konjugation  —  Streamlit-App
=============================================
Testet die Präsensformen der häufigsten russischen Verben.
Nur Streamlit + Standardbibliothek erforderlich.

Starten:  streamlit run streamlit_quiz.py
"""

from __future__ import annotations

import csv
import io
import random
from typing import Any

import streamlit as st

from verbs_data_st import VERBS as DEFAULT_VERBS, PERSONS, CSV_COLUMNS
from fake_forms_st import generate_fake_forms

# ──────────────────────────────────────────────────────────────────
# Seiten-Konfiguration (muss ganz oben stehen)
# ──────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Russisch-Quiz (Konjugation)",
    page_icon="🇷🇺",
    layout="centered",
)

# ──────────────────────────────────────────────────────────────────
# Custom CSS für größere Schrift & Abstände
# ──────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Frage */
    .question-text {
        font-size: 1.5rem;
        line-height: 1.7;
        margin-bottom: 0.4rem;
    }
    .question-verb {
        font-size: 1.65rem;
        font-weight: 700;
        color: #2c3e50;
    }
    .question-person {
        font-size: 1.45rem;
        font-weight: 600;
        color: #2980b9;
    }
    /* Radio-Optionen */
    div[data-testid="stRadio"] label {
        font-size: 1.25rem !important;
        padding: 0.35rem 0 !important;
    }
    /* Feedback-Boxen */
    .feedback-correct {
        background: #d4edda; border-left: 5px solid #28a745;
        padding: 0.8rem 1rem; border-radius: 6px; font-size: 1.15rem;
        margin: 0.6rem 0;
    }
    .feedback-wrong {
        background: #f8d7da; border-left: 5px solid #dc3545;
        padding: 0.8rem 1rem; border-radius: 6px; font-size: 1.15rem;
        margin: 0.6rem 0;
    }
    /* Score-Badge */
    .score-badge {
        font-size: 2.2rem; font-weight: 800; text-align: center;
        padding: 1rem; margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────
# Session-State-Defaults
# ──────────────────────────────────────────────────────────────────

def _defaults() -> dict[str, Any]:
    return dict(
        verbs=list(DEFAULT_VERBS),
        num_questions=20,
        difficulty="mittel",
        include_exceptions=True,
        current_index=0,
        score=0,
        history=[],          # list[dict]
        questions=[],        # generierte Fragen
        quiz_active=False,
        answered_current=False,
        rng_seed=None,
    )


def ensure_defaults() -> None:
    for k, v in _defaults().items():
        if k not in st.session_state:
            st.session_state[k] = v


# ──────────────────────────────────────────────────────────────────
# CSV Import
# ──────────────────────────────────────────────────────────────────

def _parse_csv(file_bytes: bytes) -> list[dict]:
    """Liest eine hochgeladene CSV und gibt Verb-Dicts zurück."""
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    verbs: list[dict] = []
    for row in reader:
        try:
            verbs.append({
                "lemma": row["lemma"].strip(),
                "translation": row["translation"].strip(),
                "forms": {
                    "я":   row["ya"].strip(),
                    "ты":  row["ty"].strip(),
                    "он":  row["on"].strip(),
                    "мы":  row["my"].strip(),
                    "вы":  row["vy"].strip(),
                    "они": row["oni"].strip(),
                },
                "meta": {
                    "type": int(row.get("type", 1)),
                    "exception": row.get("exception", "").strip().lower()
                                 in ("true", "1", "yes", "ja"),
                },
            })
        except (KeyError, ValueError):
            continue
    return verbs


# ──────────────────────────────────────────────────────────────────
# Fragen generieren
# ──────────────────────────────────────────────────────────────────

def _build_questions() -> list[dict]:
    """Erstellt die gewünschte Anzahl Fragen aus dem Verb-Pool."""
    verbs = st.session_state.verbs
    if not st.session_state.include_exceptions:
        verbs = [v for v in verbs
                 if not v.get("meta", {}).get("exception", False)]

    if not verbs:
        return []

    seed = st.session_state.rng_seed
    rng = random.Random(seed)

    n = st.session_state.num_questions
    diff = st.session_state.difficulty
    questions: list[dict] = []

    for _ in range(n):
        verb = rng.choice(verbs)
        person = rng.choice(PERSONS)
        correct = verb["forms"][person]

        fakes, rule_hint = generate_fake_forms(
            verb, correct, person,
            difficulty=diff,
            all_verbs=verbs,
            rng=rng,
            n=2,
        )
        options = [correct] + fakes
        rng.shuffle(options)

        questions.append({
            "verb": verb["lemma"],
            "translation": verb["translation"],
            "person": person,
            "correct": correct,
            "options": options,
            "rule_hint": rule_hint,
            "meta": verb.get("meta", {}),
        })

    return questions


# ──────────────────────────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────────────────────────

def render_sidebar() -> None:
    with st.sidebar:
        st.header("⚙️  Einstellungen")

        st.session_state.num_questions = st.slider(
            "Anzahl Fragen",
            min_value=5, max_value=50, value=st.session_state.num_questions,
            step=5,
        )

        st.session_state.difficulty = st.selectbox(
            "Schwierigkeitsgrad",
            options=["leicht", "mittel", "schwer"],
            index=["leicht", "mittel", "schwer"].index(
                st.session_state.difficulty),
        )

        st.session_state.include_exceptions = st.checkbox(
            "Ausnahmen einbeziehen (дать, мочь, хотеть …)",
            value=st.session_state.include_exceptions,
        )

        st.divider()

        # CSV Upload
        uploaded = st.file_uploader(
            "📂  Verben aus CSV importieren",
            type=["csv"],
            help="Spalten: lemma, translation, ya, ty, on, my, vy, oni, "
                 "type, exception",
        )
        if uploaded is not None:
            parsed = _parse_csv(uploaded.getvalue())
            if parsed:
                st.session_state.verbs = parsed
                st.success(f"{len(parsed)} Verben importiert ✓")
            else:
                st.error("CSV konnte nicht gelesen werden.")

        st.divider()

        if st.button("🔄  Neues Quiz starten", use_container_width=True,
                      type="primary"):
            _start_new_quiz()
            st.rerun()


def _start_new_quiz() -> None:
    """Setzt den Quiz-Zustand zurück."""
    st.session_state.current_index = 0
    st.session_state.score = 0
    st.session_state.history = []
    st.session_state.answered_current = False
    st.session_state.questions = _build_questions()
    st.session_state.quiz_active = True


# ──────────────────────────────────────────────────────────────────
# Quiz-Frage rendern
# ──────────────────────────────────────────────────────────────────

def render_question() -> None:
    qs = st.session_state.questions
    idx = st.session_state.current_index
    total = len(qs)

    if idx >= total:
        render_results()
        return

    q = qs[idx]

    # Fortschritt
    st.progress((idx) / total)
    st.markdown(
        f"**Frage {idx + 1} von {total}** &nbsp;│&nbsp; "
        f"Score: **{st.session_state.score}**"
    )

    # Frage-Text
    st.markdown(
        f'<p class="question-text">Wie lautet die Form von:</p>'
        f'<p class="question-verb">«{q["verb"]}» '
        f'<span style="font-weight:400;color:#555">({q["translation"]})</span></p>'
        f'<p class="question-person">für  {q["person"]}  ?</p>',
        unsafe_allow_html=True,
    )

    st.markdown("---")

    # ── Noch nicht beantwortet ──
    if not st.session_state.answered_current:
        with st.form(key=f"q_form_{idx}", clear_on_submit=False):
            choice = st.radio(
                "Wähle die richtige Form:",
                options=q["options"],
                index=None,
                label_visibility="collapsed",
            )
            submitted = st.form_submit_button(
                "✅  Antwort prüfen", use_container_width=True)

        if submitted:
            if choice is None:
                st.warning("Bitte wähle eine Antwort aus!")
                return

            is_correct = choice == q["correct"]
            if is_correct:
                st.session_state.score += 1

            st.session_state.history.append({
                "verb": q["verb"],
                "translation": q["translation"],
                "person": q["person"],
                "options": q["options"],
                "correct": q["correct"],
                "chosen": choice,
                "is_correct": is_correct,
                "rule_hint": q["rule_hint"],
            })
            st.session_state.answered_current = True
            # Speichere Auswahl für Feedback-Anzeige
            st.session_state._last_choice = choice
            st.rerun()

    # ── Bereits beantwortet → Feedback zeigen ──
    else:
        last = st.session_state.history[-1]
        choice = last["chosen"]

        # Optionen readonly anzeigen
        for opt in q["options"]:
            if opt == q["correct"] and opt == choice:
                st.markdown(
                    f'<div class="feedback-correct">✅ &nbsp; <b>{opt}</b> '
                    f'— Richtig!</div>', unsafe_allow_html=True)
            elif opt == q["correct"]:
                st.markdown(
                    f'<div class="feedback-correct">✔️ &nbsp; <b>{opt}</b> '
                    f'— Das wäre richtig gewesen.</div>',
                    unsafe_allow_html=True)
            elif opt == choice:
                st.markdown(
                    f'<div class="feedback-wrong">❌ &nbsp; <s>{opt}</s> '
                    f'— Deine Antwort</div>', unsafe_allow_html=True)
            else:
                st.markdown(f"⬜ &nbsp; {opt}")

        st.markdown("")

        # Weiter-Button
        if idx + 1 < total:
            if st.button("➡️  Nächste Frage", use_container_width=True):
                st.session_state.current_index += 1
                st.session_state.answered_current = False
                st.rerun()
        else:
            if st.button("🏁  Ergebnis anzeigen", use_container_width=True,
                          type="primary"):
                st.session_state.current_index += 1
                st.session_state.answered_current = False
                st.rerun()


# ──────────────────────────────────────────────────────────────────
# Ergebnis-Seite
# ──────────────────────────────────────────────────────────────────

def render_results() -> None:
    history = st.session_state.history
    total = len(history)
    score = st.session_state.score
    pct = int(score / total * 100) if total else 0

    # Farbe
    if pct >= 70:
        color = "#27ae60"
    elif pct >= 40:
        color = "#e67e22"
    else:
        color = "#e74c3c"

    st.markdown(
        f'<div class="score-badge" style="color:{color}">'
        f'🎯 {score} / {total} richtig  ({pct} %)</div>',
        unsafe_allow_html=True,
    )

    if pct == 100:
        st.balloons()
        st.success("🎉  Perfekt – keine Fehler!")
    elif pct >= 70:
        st.success("👏  Gut gemacht!")
    elif pct >= 40:
        st.info("📖  Weiter üben – du schaffst das!")
    else:
        st.warning("💪  Nicht aufgeben – Übung macht den Meister!")

    st.markdown("---")

    # ── Fehlerliste ──
    errors = [h for h in history if not h["is_correct"]]
    if errors:
        st.subheader(f"❌  Fehler ({len(errors)})")

        table_data = []
        for e in errors:
            table_data.append({
                "Verb": e["verb"],
                "Deutsch": e["translation"],
                "Person": e["person"],
                "Deine Antwort": e["chosen"],
                "Richtig": e["correct"],
                "Hinweis": e["rule_hint"],
            })
        st.table(table_data)
    else:
        st.info("Keine Fehler – hervorragend! 🏆")

    st.markdown("---")

    # ── CSV-Download ──
    csv_buf = io.StringIO()
    writer = csv.DictWriter(csv_buf, fieldnames=[
        "Nr", "Verb", "Deutsch", "Person", "Deine Antwort",
        "Richtig", "Korrekt?", "Regel-Hinweis",
    ])
    writer.writeheader()
    for i, h in enumerate(history, 1):
        writer.writerow({
            "Nr": i,
            "Verb": h["verb"],
            "Deutsch": h["translation"],
            "Person": h["person"],
            "Deine Antwort": h["chosen"],
            "Richtig": h["correct"],
            "Korrekt?": "Ja" if h["is_correct"] else "Nein",
            "Regel-Hinweis": h["rule_hint"],
        })

    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            "📥  Ergebnisse als CSV",
            data=csv_buf.getvalue(),
            file_name="quiz_ergebnisse.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col2:
        if st.button("🔄  Noch einmal spielen", use_container_width=True,
                      type="primary"):
            _start_new_quiz()
            st.rerun()


# ──────────────────────────────────────────────────────────────────
# Startseite (kein Quiz aktiv)
# ──────────────────────────────────────────────────────────────────

def render_welcome() -> None:
    st.markdown("""
    ### Willkommen! 👋

    Dieses Quiz testet dein Wissen über die **russische Verbkonjugation
    im Präsens**.

    **So geht's:**
    1. Wähle in der **Sidebar** (← links) die Anzahl Fragen,
       den Schwierigkeitsgrad und ob Ausnahmeverben dabei sein sollen.
    2. Klicke auf **„Neues Quiz starten"**.
    3. Wähle bei jeder Frage die richtige Konjugationsform aus drei
       Optionen.
    4. Am Ende siehst du dein Ergebnis und kannst es als CSV speichern.

    > **Tipp:** Die falschen Antworten sind linguistisch plausibel –
    > typische Anfängerfehler wie Typ-Verwechslung, Stammwechsel oder
    > Endungsfehler.  Sei aufmerksam! 🧠
    """)

    verb_count = len(st.session_state.verbs)
    exc_count = sum(1 for v in st.session_state.verbs
                    if v.get("meta", {}).get("exception", False))
    st.caption(
        f"📚 {verb_count} Verben geladen, davon {exc_count} Ausnahmen"
    )


# ──────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────

def main() -> None:
    ensure_defaults()

    st.title("🇷🇺  Russisch-Quiz: Konjugation")

    render_sidebar()

    if st.session_state.quiz_active and st.session_state.questions:
        render_question()
    else:
        render_welcome()


if __name__ == "__main__":
    main()
