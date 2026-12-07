from importlib.resources import files
import json

def load_codes(filename: str) -> set[str]:
    path = files("libralens.data").joinpath(filename)
    with path.open("r", encoding="utf-8") as file:
        return set(json.load(file))

RELEVANT_FIELDS = {
    "008": ("00-05", "35-37", "07-10"),
    "020": ("a",),
    "041": ("a",),
    "100": ("a", "b", "d", "0", "e", "4"),
    "110": ("a", "b", "d", "0", "e", "4"),
    "245": ("a", "b", "c", "d"),
    "264": ("a", "b", "c"),
    "300": ("a", "b"),
    "490": ("a",),
    "700": ("a", "b", "d", "0", "e", "4"),
    "710": ("a", "b", "d", "0", "e", "4"),
}

FIELD_GROUPS = [
    {"100", "700"},
    {"110", "710"},
]
MAPPING_GROUPS = FIELD_GROUPS + [{"264"}]
GROUPED_FIELDS = set().union(*FIELD_GROUPS)
MAPPED_FIELDS = set().union(*MAPPING_GROUPS)

MAPPING_264_IND_WEIGHT = 0.5
MAPPING_NAMES_IND_WEIGHT = 0.0

LLM_URL_ENV = "LIBRALENS_LLM_URL"
LLM_MODEL_ENV = "LIBRALENS_LLM_MODEL"
LLM_KEY_ENV = "LIBRALENS_LLM_KEY"
LLM_RPM_ENV = "LIBRALENS_LLM_RPM"
LLM_RETRIES_ENV = "LIBRALENS_LLM_RETRIES"

HUMAN_RATING_PORT = 8765

PDF_N_PAGES = 7
PDF_LARGE_IMG_DIM = 1000
PDF_IMAGE_SCALE = 3

HUMAN_RATINGS = {
    "excellent": 1.0,
    "good": 2 / 3,
    "ok": 1 / 3,
    "bad": 0.0
}

HUMAN_DOCUMENT_RATINGS = {
    **HUMAN_RATINGS,
    "zero": 0.0
}

MARC_LANGUAGE_CODES = load_codes("language_codes.json")
MARC_RELATOR_CODES = load_codes("relator_codes.json")

PLOT_RESOLUTION = 10

INDICATORS_264 = ("0", "1", "2", "3", "4")
FIELDS_264 = {"264"} | {f"264-{indicator}" for indicator in INDICATORS_264}
EVALUATION_MAPPING_GROUPS = FIELD_GROUPS + [{tag} for tag in sorted(FIELDS_264)]
EVALUATION_MAPPED_FIELDS = set().union(*EVALUATION_MAPPING_GROUPS)

SEMANTIC_RECALL_SYSTEM_PROMPT = """
Identify important words or concepts from Text A that are missing from Text B.
Ignore articles, prepositions, conjunctions, punctuation, capitalization, and other unimportant words.
Consider synonyms and equivalent expressions as matches.
If nothing important is missing, respond exactly with:
OK
Otherwise, respond only with a comma-separated list of missing words or concepts.
""".strip()

SEMANTIC_RECALL_USER_PROMPT = """
Text A:
[REFERENCE]

Text B:
[EVAL]
""".strip()

ENTITY_COVERAGE_SYSTEM_PROMPT = """
Identify all distinct person and corporate names mentioned in the provided text.
Match them against the provided names of the same type.

Consider variations in name ordering, punctuation, abbreviations, initials, and spelling.
Treat different representations of the same person or corporation as a single name.
Preserve names exactly as they appear in their respective inputs.
Do not invent names or assume equivalence without sufficient evidence.

Include all matched and unmatched names from both sides, without duplicates.

Return only a valid JSON object with the following structure:
{
    "person": {
        "matched": [{"text": "John Smith", "name": "Smith, John"}],
        "unmatched_text": [],
        "unmatched_names": []
    },
    "corporate": {
        "matched": [],
        "unmatched_text": [],
        "unmatched_names": []
    }
}

Use empty arrays where appropriate.
""".strip()

ENTITY_COVERAGE_USER_PROMPT = """
Text:
[TEXT]

Person names:
[PERSON_NAMES]

Corporate names:
[CORPORATE_NAMES]
""".strip()