"""Shared Oxford vocabulary labels and CEFR ordering."""

CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")

TOPIC_CATEGORIES = {
    label.lower().replace(" ", "_"): label
    for label in ("Animals", "Appearance", "Communication", "Culture", "Food and drink", "Functions", "Health",
                  "Homes and buildings", "Leisure", "Notions", "People", "Politics and society",
                  "Science and technology", "Sport", "The natural world", "Time and space", "Travel",
                  "Work and business")
}

# Oxford prints parts of speech as abbreviations; entries spell them out.
POS_NAMES = {
    "n.": "noun",
    "v.": "verb",
    "adj.": "adjective",
    "adv.": "adverb",
    "prep.": "preposition",
    "conj.": "conjunction",
    "pron.": "pronoun",
    "det.": "determiner",
    "number": "number",
    "exclam.": "exclamation",
    "modal v.": "modal verb",
    "auxiliary v.": "auxiliary verb",
    "indefinite article": "indefinite article",
    "definite article": "definite article",
    "phrasal v.": "phrasal verb",
    "linking v.": "linking verb",
    "infinitive marker": "infinitive marker",
}
