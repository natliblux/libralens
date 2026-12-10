from scipy.optimize import linear_sum_assignment
from Levenshtein import ratio
from .funcs import normalize_text, join_subfields
from .constants import FIELD_GROUPS, MAPPING_264_IND_WEIGHT, MAPPING_NAMES_IND_WEIGHT

def create_mapping(eval_record, reference_record) -> dict[int, int]:

    mapping = {}
    for tags in FIELD_GROUPS:
        mapping.update(map_field_group(eval_record, reference_record, tags, {"a", "b"}, MAPPING_NAMES_IND_WEIGHT))
    mapping.update(map_field_group(eval_record, reference_record, {"264"}, {"a", "b", "c"}, MAPPING_264_IND_WEIGHT))

    return mapping

def create_subfield_mapping(eval_field: dict | None, reference_field: dict | None) -> dict[int, int]:

    if eval_field is None or reference_field is None:
        return {}

    eval_subfields = eval_field.get("subfields", [])
    reference_subfields = reference_field.get("subfields", [])

    codes = {subfield["code"] for subfield in eval_subfields}
    codes &= {subfield["code"] for subfield in reference_subfields}

    mapping = {}

    for code in sorted(codes):
        eval_items = [subfield for subfield in eval_subfields if subfield["code"] == code]
        reference_items = [subfield for subfield in reference_subfields if subfield["code"] == code]

        mapping.update(map_items(eval_items, reference_items, subfield_similarity))

    return mapping

def map_items(eval_items: list[dict], reference_items: list[dict], similarity) -> dict[int, int]:

    if not eval_items or not reference_items:
        return {}

    if len(eval_items) == 1 and len(reference_items) == 1:
        return {eval_items[0]["id"]: reference_items[0]["id"]}

    similarities = [
        [similarity(eval_item, reference_item) for reference_item in reference_items]
        for eval_item in eval_items
    ]

    rows, cols = linear_sum_assignment(similarities, maximize=True)

    return {eval_items[row]["id"]: reference_items[col]["id"] for row, col in zip(rows, cols)}

def map_field_group(eval_record, reference_record, tags: set[str], subfields: set[str], indicator_weight: float) -> dict[int, int]:

    eval_fields = [field for field in eval_record.fields if field["tag"] in tags]
    reference_fields = [field for field in reference_record.fields if field["tag"] in tags]

    return map_items(
        eval_fields,
        reference_fields,
        lambda eval_field, reference_field: field_similarity(eval_field, reference_field, subfields, indicator_weight)
    )

def field_similarity(field_1: dict, field_2: dict, subfields: set[str], indicator_weight: float) -> float:

    value_1 = join_subfields(field_1, subfields)
    value_2 = join_subfields(field_2, subfields)

    content_similarity = ratio(normalize_text(value_1), normalize_text(value_2))

    if indicator_weight == 0:
        return content_similarity

    indicator_similarity = ((field_1["ind1"] == field_2["ind1"]) + (field_1["ind2"] == field_2["ind2"])) / 2

    return (1 - indicator_weight) * content_similarity + indicator_weight * indicator_similarity

def subfield_similarity(subfield_1: dict, subfield_2: dict) -> float:

    return ratio(normalize_text(subfield_1["value"]), normalize_text(subfield_2["value"]))