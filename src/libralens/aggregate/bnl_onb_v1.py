# aggregate function from the national libraries of luxembourg and austria as of 27/11/2026 (work in progress)
# update 10/12/2026: usage of new 264-1 differentation keys

WEIGHTS = {
    "title": {
        "weight": 0.30,
        "methods": [
            {"weight": 0.23, "keys": ["edit-distance.gold.245.a/b"]},
            {"weight": 0.20, "keys": ["common-substring.gold.245.a/b"]},
            {"weight": 0.13, "keys": ["semantic-recall.gold.245.a/b"]},

            {"weight": 0.15, "keys": ["edit-distance.gold.245.a", "edit-distance.gold.245.b"]},
            {"weight": 0.13, "keys": ["common-substring.gold.245.a", "common-substring.gold.245.b"]},
            {"weight": 0.09, "keys": ["semantic-recall.gold.245.a", "semantic-recall.gold.245.b"]},
            {"weight": 0.07, "keys": ["text-match.none.245.a", "text-match.none.245.b"]},
        ],
    },
    "people": {
        "weight": 0.15,
        "methods": [
            {"weight": 0.21, "keys": ["edit-distance.gold.100/700.a/b"]},
            {"weight": 0.21, "keys": ["subfield-cardinality.gold.100/700.a"]},
            {"weight": 0.21, "keys": ["entity-coverage.none.100/700.a"]},
            {"weight": 0.15, "keys": ["common-substring.gold.100/700.a/b"]},
            {"weight": 0.15, "keys": ["text-match.none.100/700.a/b"]},
            {"weight": 0.07, "keys": ["f1-score.gold.100/700.4"]},
        ],
    },
    "corporate": {
        "weight": 0.15,
        "methods": [
            {"weight": 0.25, "keys": ["edit-distance.gold.110/710.a/b"]},
            {"weight": 0.25, "keys": ["entity-coverage.none.110/710.a"]},
            {"weight": 0.125, "keys": ["subfield-cardinality.gold.110/710.a"]},
            {"weight": 0.125, "keys": ["subfield-cardinality.gold.110/710.b"]},
            {"weight": 0.17, "keys": ["common-substring.gold.110/710.a/b"]},
            {"weight": 0.08, "keys": ["f1-score.gold.110/710.4"]},
        ],
    },
    "year": {
        "weight": 0.10,
        "methods": [
            {"weight": 0.25, "keys": ["common-substring.gold.264-1.c"]},
            {"weight": 0.25, "keys": ["edit-distance.gold.264-1.c"]},
            {"weight": 0.25, "keys": ["exact-match.gold.264-1.c"]},
            {"weight": 0.25, "keys": ["subfield-presence.gold.264-1.c"]},
        ],
    },
    "publisher": {
        "weight": 0.10,
        "methods": [
            {"weight": 0.20, "keys": ["common-substring.gold.264-1.b"]},
            {"weight": 0.20, "keys": ["edit-distance.gold.264-1.b"]},
            {"weight": 0.20, "keys": ["semantic-recall.gold.264-1.b"]},
            {"weight": 0.20, "keys": ["subfield-cardinality.gold.264-1.b"]},

            {"weight": 0.05, "keys": ["common-substring.gold.264-1.a"]},
            {"weight": 0.05, "keys": ["edit-distance.gold.264-1.a"]},
            {"weight": 0.05, "keys": ["semantic-recall.gold.264-1.a"]},
            {"weight": 0.05, "keys": ["subfield-cardinality.gold.264-1.a"]},
        ],
    },
    "245.c": {
        "weight": 0.10,
        "methods": [
            {"weight": 0.45, "keys": ["common-substring.gold.245.c"]},
            {"weight": 0.45, "keys": ["edit-distance.gold.245.c"]},
            {"weight": 0.1, "keys": ["subfield-presence.gold.245.c"]},
        ],
    },
    "authorities": {
        "weight": 0.04,
        "methods": [
            {"weight": 0.4, "keys": ["precision-score.gold.100/700.0"]},
            {"weight": 0.4, "keys": ["precision-score.gold.110/710.0"]},
            {"weight": 0.1, "keys": ["recall-score.gold.100/700.0"]},
            {"weight": 0.1, "keys": ["recall-score.gold.110/710.0"]},
        ],
    },
    "isbn": {
        "weight": 0.03,
        "methods": [
            {"weight": 0.8, "keys": ["exact-match.gold.020.a"]},
            {"weight": 0.1, "keys": ["text-match.none.020.a"]},
            {"weight": 0.1, "keys": ["subfield-cardinality.gold.020.a"]},
        ],
    },
    "rest": {
        "weight": 0.03,
        "methods": [
            {"weight": 0.20, "keys": ["f1-score.gold.041.a"]},
            {"weight": 0.20, "keys": ["exact-match.gold.008.35-37"]},

            {"weight": 0.08, "keys": ["semantic-recall.gold.490.a"]},
            {"weight": 0.08, "keys": ["text-match.none.490.a"]},
            {"weight": 0.08, "keys": ["edit-distance.gold.490.a"]},
            {"weight": 0.08, "keys": ["common-substring.gold.490.a"]},
            {"weight": 0.08, "keys": ["subfield-presence.gold.490.a"]},

            {"weight": 0.12, "keys": ["exact-match.gold.300.a"]},

            {"weight": 0.01, "keys": ["exact-match.gold.020.ind1"]},
            {"weight": 0.01, "keys": ["exact-match.gold.020.ind2"]},
            {"weight": 0.01, "keys": ["exact-match.gold.041.ind1"]},
            {"weight": 0.01, "keys": ["exact-match.gold.041.ind2"]},
            {"weight": 0.01, "keys": ["exact-match.gold.100/700.ind2"]},
            {"weight": 0.01, "keys": ["exact-match.gold.110/710.ind2"]},
            {"weight": 0.01, "keys": ["exact-match.gold.245.ind1"]},
            {"weight": 0.01, "keys": ["exact-match.gold.264-1.ind2"]}
        ],
    }
}

def aggregate(scores: dict) -> dict[str, float | None]:

    groups = {}

    for group, config in WEIGHTS.items():
        weighted_sum = 0.0
        total_weight = 0.0

        for method in config["methods"]:
            values = [scores.get(key) for key in method["keys"]]
            values = [value for value in values if value is not None]

            if not values:
                continue

            score = sum(values) / len(values)
            weight = method["weight"]

            weighted_sum += score * weight
            total_weight += weight

        groups[group] = weighted_sum / total_weight if total_weight else None

    weighted_sum = 0.0
    total_weight = 0.0

    for group, score in groups.items():
        if score is None:
            continue

        weight = WEIGHTS[group]["weight"]

        weighted_sum += score * weight
        total_weight += weight

    total = weighted_sum / total_weight if total_weight else None

    # "knockout" conditions
    if scores.get("subfield-presence.gold.245.a") == 0.0:
        total = 0.0
    if any(score == 0.0 for key, score in scores.items() if key.startswith("field-validity.")):
        total = 0.0

    return {"total": total, **groups}