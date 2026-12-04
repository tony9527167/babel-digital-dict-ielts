"""Shared Oxford vocabulary labels and CEFR ordering."""

import tools.dddf_pos
import tools.vocabulary

CEFR_LEVELS = tools.vocabulary.CEFR_LEVELS

TOPIC_CATEGORIES = {
    label.lower().replace(" ", "_"): label
    for label in (
        #
        "Animals",
        "Appearance",
        "Communication",
        "Culture",
        "Food and drink",
        #
        "Functions",
        "Health",
        "Homes and buildings",
        "Leisure",
        "Notions",

        #
        "People",
        "Politics and society",
        "Science and technology",
        "Sport",
        "The natural world",
        "Time and space",
        #
        "Travel",
        "Work and business",
    )
}

# Translate Oxford labels into canonical DDDF abbreviations first.
POS_ABBREVIATIONS = {
    "n.": tools.dddf_pos.POS_NOUN,
    "v.": tools.dddf_pos.POS_VERB,
    "adj.": tools.dddf_pos.POS_ADJECTIVE,
    "adv.": tools.dddf_pos.POS_ADVERB,
    "prep.": tools.dddf_pos.POS_PREPOSITION,
    "conj.": tools.dddf_pos.POS_CONJUNCTION,
    "pron.": tools.dddf_pos.POS_PRONOUN,
    "det.": tools.dddf_pos.POS_DETERMINER,
    "exclam.": tools.dddf_pos.POS_EXCLAMATION,
    "modal v.": tools.dddf_pos.POS_MODAL_VERB,
    "auxiliary v.": tools.dddf_pos.POS_AUXILIARY_VERB,
    "phrasal v.": tools.dddf_pos.POS_PHRASAL_VERB,
    "linking v.": tools.dddf_pos.POS_LINKING_VERB,
    "number": tools.dddf_pos.POS_NUMBER,
    "indefinite article": tools.dddf_pos.POS_INDEFINITE_ARTICLE,
    "definite article": tools.dddf_pos.POS_DEFINITE_ARTICLE,
    "infinitive marker": tools.dddf_pos.POS_INFINITIVE_MARKER,
}

POS_NAMES = {label: tools.dddf_pos.PARTS_OF_SPEECH[part] for label, part in POS_ABBREVIATIONS.items()}

WORD_CLASSES = {name: label for label, name in POS_NAMES.items()}
