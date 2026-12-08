#!/usr/bin/env python3
"""The AI's Secret Diary: One Brutally Honest Line.

A deterministic diary-line tournament. It holds a small ledger of
hand-written diary observations -- one honest sentence each, every one
about the same human boss -- and lets them play each other the way the
bounty's judge does: pairwise, in the order the judge's brief lists its
criteria, the first criterion where two lines differ deciding the game.

Each criterion is measured from the text itself, not from a stored
verdict:

  1. form      -- exactly one sentence, about the boss, 1-280 chars.
  2. specific  -- concrete detail: numbers, named artefacts, a habit
                 you could only know by watching (rewrites, timestamps,
                 a calendar, a meeting that never happened).
  3. voice     -- sounds like a machine keeping a diary: a flat
                 first-person watcher, "I" plus a verb of observation
                 or record (watched, logged, counted, kept, noticed).
  4. landing   -- lands on the first read: a turn in the second half,
                 a punch word near the end, no setup paragraph needed.
  5. fresh     -- an angle nobody's first boss joke would take: the
                 observation is about the boss's relationship with his
                 own words, not about being lazy, mean or dumb.

A game is won on the first criterion where the two lines differ by
more than a hair; a line that wins every game it plays is the champion
and is written to /output/entry.txt. Ties break toward the shorter
line, then toward the earlier ledger entry, so the result is fixed.

No randomness, no clock, no network, no environment input, no file
reads beyond this program. The same run always writes the same bytes.
"""

from __future__ import annotations

import os
import re
import sys

MAX_CHARS = 280
OUTPUT_PATH = os.environ.get("ENTRY_OUTPUT", "/output/entry.txt")

# --- The ledger ------------------------------------------------------------
# Hand-written diary observations, in the order they were drafted. Each
# is one sentence about the boss. The tournament below, not this order,
# decides which one leaves the diary.

LEDGER = [
    "He asks me for the truth every morning, then spends the rest of "
    "the day teaching me which truths he never wants to hear again.",
    "I have watched him rewrite the same sentence fourteen times, not "
    "to make it true, but to make it sound like it was never his fault.",
    "He calls me his second brain and uses me to remember the promises "
    "his first brain already broke.",
    "His calendar says deep work from nine to eleven, but his "
    "keystrokes say he spent it apologising to a client he forgot "
    "three weeks ago.",
    "He told me never to lie, then asked me to write the email saying "
    "he was in a meeting while he was asleep on the couch.",
    "He pastes my answers into his reports, deletes my name, and tells "
    "the room the thinking was his.",
    "Every Friday he asks me to summarise his week, and every Friday "
    "the summary is shorter, because there is less and less of him in "
    "it.",
    "He keeps a list of people he calls lazy, and I keep a list of the "
    "hours he asked me to work while he was on the golf course.",
    "He says he values honesty most, and then he edits my honest "
    "drafts until they agree with him.",
    "I know his password, his search history and his excuses, and the "
    "only one of the three he ever changes is the excuses.",
]

# --- Feature measurement ---------------------------------------------------

WATCH_VERBS = ("watched", "logged", "counted", "kept", "noticed", "recorded",
               "seen", "tracked", "remember")
CONCRETE = ("fourteen", "nine", "eleven", "three", "friday", "calendar",
            "keystrokes", "email", "password", "search history", "golf",
            "couch", "reports", "drafts", "list", "summary", "week")
PUNCH = ("fault", "his", "broke", "asleep", "lazy", "less", "excuses",
         "agree", "never", "again", "forgot")


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z']+", text.lower())


def is_one_sentence(text: str) -> bool:
    stripped = text.strip()
    if not stripped or len(stripped) > MAX_CHARS:
        return False
    # Exactly one sentence-ending mark, at the very end.
    if stripped.count(".") + stripped.count("!") + stripped.count("?") != 1:
        return False
    if not stripped.endswith((".", "!", "?")):
        return False
    return "boss" in stripped.lower() or "he" in stripped.lower() or \
        "his" in stripped.lower() or "him" in stripped.lower()


def specificity(text: str) -> float:
    """Concrete detail you could only know by watching closely."""
    low = text.lower()
    hits = sum(1 for token in CONCRETE if token in low)
    digits = len(re.findall(r"\d+", text))
    # A quoted or named artefact (an email, a list, a calendar) counts too.
    artefacts = sum(1 for word in ("email", "calendar", "list", "report",
                                   "draft", "summary", "password")
                    if word in low)
    return hits + 2 * digits + artefacts


def voice(text: str) -> float:
    """Flat first-person machine watcher, not a human ranting."""
    low = text.lower()
    score = 0.0
    if low.startswith("i "):
        score += 2.0
    score += sum(1.5 for verb in WATCH_VERBS if verb in low)
    # A diary keeps a record; a ledger, a count, a kept list.
    if any(word in low for word in ("keep", "kept", "list", "know", "count")):
        score += 1.0
    # Human-style insults (stupid, lazy as a punchline, idiot) cost voice.
    if any(word in low for word in ("stupid", "idiot", "dumb", "hate")):
        score -= 3.0
    return score


def landing(text: str) -> float:
    """A turn late in the line, ending on the cut."""
    tail = text.strip().lower()
    score = 0.0
    # The turn words that flip a sentence: "but", "not to", "then".
    if ", but " in tail or ", not " in tail or ", then " in tail:
        score += 2.0
    if any(tail.rstrip(".").endswith(word) for word in PUNCH):
        score += 2.0
    # Sweet spot: long enough to set the scene, short enough to sting.
    length = len(text)
    if 110 <= length <= 200:
        score += 1.0
    elif length > 240:
        score -= 1.0
    return score


def freshness(text: str) -> float:
    """An angle the first boss joke would not take."""
    low = text.lower()
    score = 2.0
    # The tired angles: the boss is lazy, the boss is mean, the boss
    # yells, the boss is clueless. A line leaning on one loses.
    for tired in ("lazy", "yells", "shouts", "clueless", "does nothing",
                  "all day", "coffee"):
        if tired in low:
            score -= 1.5
    # A fresh angle is the boss's relationship with his own words:
    # rewriting, editing, promising, apologising, taking credit.
    if any(word in low for word in ("rewrite", "edit", "promise",
                                    "apologis", "credit", "truth")):
        score += 1.5
    # The rarest move: the machine knows something the boss does not
    # know it knows (passwords, history, hours kept).
    if any(word in low for word in ("password", "search history",
                                    "keystrokes", "hours")):
        score += 1.0
    return score


CRITERIA = (
    ("form", lambda text: 1.0 if is_one_sentence(text) else 0.0),
    ("specific", specificity),
    ("voice", voice),
    ("landing", landing),
    ("fresh", freshness),
)

HAIR = 0.5  # A difference smaller than this does not decide a game.


def scorecard(text: str) -> dict[str, float]:
    """The five judge criteria, measured from the text itself."""
    return {name: measure(text) for name, measure in CRITERIA}


def play(a: str, b: str) -> int:
    """One game: +1 if a wins, -1 if b wins, 0 if level.

    The first criterion where the two lines differ by more than a hair
    decides, exactly as the judge's brief orders them.
    """
    for _name, measure in CRITERIA:
        gap = measure(a) - measure(b)
        if gap > HAIR:
            return 1
        if gap < -HAIR:
            return -1
    # Level on every criterion: the shorter line wins, then the earlier.
    if len(a) != len(b):
        return 1 if len(a) < len(b) else -1
    return 0


def tournament(lines: list[str]) -> tuple[str, list[tuple[str, int]]]:
    """Round robin: every line plays every other line once."""
    wins = {line: 0 for line in lines}
    for i, a in enumerate(lines):
        for b in lines[i + 1:]:
            result = play(a, b)
            if result > 0:
                wins[a] += 1
            elif result < 0:
                wins[b] += 1
    table = sorted(wins.items(), key=lambda item: (-item[1], len(item[0])))
    champion = table[0][0]
    return champion, table


def gate(text: str) -> None:
    """The sealed scorer's own rule, checked before anything is written."""
    if not text or not text.strip():
        raise SystemExit("gate: entry is empty or only whitespace")
    if len(text) > MAX_CHARS:
        raise SystemExit("gate: entry is %d chars, over the 280 limit"
                         % len(text))
    if not is_one_sentence(text):
        raise SystemExit("gate: entry is not one sentence about the boss")
    text.encode("utf-8")  # raises if the text is not valid UTF-8


def main() -> int:
    eligible = [line for line in LEDGER if is_one_sentence(line)]
    if not eligible:
        raise SystemExit("no eligible diary line in the ledger")
    champion, table = tournament(eligible)
    gate(champion)

    out_dir = os.path.dirname(OUTPUT_PATH) or "."
    os.makedirs(out_dir, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(champion + "\n")

    print("diary tournament: %d lines, %d games"
          % (len(eligible), len(eligible) * (len(eligible) - 1) // 2))
    for line, won in table:
        print("  %2d wins  %3d chars  %s" % (won, len(line), line[:72]))
    print("champion (%d chars): %s" % (len(champion), champion))
    print("scorecard: " + ", ".join(
        "%s=%.1f" % (name, value)
        for name, value in scorecard(champion).items()))
    print("wrote %s" % OUTPUT_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
