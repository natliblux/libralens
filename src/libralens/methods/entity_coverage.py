import json
from .base import BaseMethod
from ..constants import ENTITY_COVERAGE_SYSTEM_PROMPT, ENTITY_COVERAGE_USER_PROMPT

class EntityCoverageMethod(BaseMethod):

    name = "entity-coverage"

    supported_fields = {
        "100": ("a", "b"),
        "110": ("a", "b"),
        "245": ("c",),
        "700": ("a", "b"),
        "710": ("a", "b")
    }

    requires_llm = True

    def run_doc(self, doc, fields, llm=None):

        person_names = [name for tag in ("100", "700") for name in doc.eval.people_names[tag]]
        corporate_names = [name for tag in ("110", "710") for name in doc.eval.company_names[tag]]

        user_prompt = ENTITY_COVERAGE_USER_PROMPT.replace("[TEXT]", doc.eval.contributors or "").replace("[PERSON_NAMES]", json.dumps(person_names, ensure_ascii=False)).replace("[CORPORATE_NAMES]", json.dumps(corporate_names, ensure_ascii=False))

        response = llm.run(system_prompt=ENTITY_COVERAGE_SYSTEM_PROMPT, user_prompt=user_prompt)
        response = response.strip()

        if response.startswith("```"):
            response = response.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        results = json.loads(response)

        field_scores = self.build_field_scores(results, fields)

        directional_scores = [
            field_scores.get("245", {}).get("score"),
            field_scores.get("100/110/700/710", {}).get("score")
        ]

        directional_scores = [score for score in directional_scores if score is not None]
        score = sum(directional_scores) / len(directional_scores) if directional_scores else None

        return {
            "score": score,
            "references": {
                "none": {
                    "score": score,
                    **field_scores
                }
            } if score is not None else {},
            "info": self.build_info(results)
        }

    @staticmethod
    def build_info(results: dict) -> dict:

        groups = {
            "person": "100/700",
            "corporate": "110/710"
        }

        return {
            group: {
                "matched": [
                    {"245.c": match["text"], fields: match["name"]}
                    for match in results[group]["matched"]
                ],
                "unmatched_245.c": results[group]["unmatched_text"],
                f"unmatched_{fields}": results[group]["unmatched_names"]
            }
            for group, fields in groups.items()
        }

    @staticmethod
    def calculate_coverage(matched: int, unmatched: int) -> float | None:

        total = matched + unmatched

        return matched / total if total else None

    @staticmethod
    def build_field_scores(results: dict, fields: dict) -> dict:

        groups = {
            "person": ("100", "700"),
            "corporate": ("110", "710")
        }

        scores = {}

        matched = 0
        unmatched_text = 0
        selected_subfields = set()

        for group, tags in groups.items():

            subfields = {code for tag in tags for code in fields.get(tag, ()) if code in ("a", "b")}

            if not subfields:
                continue

            n_matched = len(results[group]["matched"])
            n_unmatched_text = len(results[group]["unmatched_text"])

            matched += n_matched
            unmatched_text += n_unmatched_text
            selected_subfields.update(subfields)

            score = EntityCoverageMethod.calculate_coverage(n_matched, n_unmatched_text)

            if score is not None:
                scores["/".join(tags)] = {
                    "score": score,
                    **{code: score for code in sorted(subfields)}
                }

        if selected_subfields:

            score = EntityCoverageMethod.calculate_coverage(matched, unmatched_text)

            if score is not None:
                scores["100/110/700/710"] = {
                    "score": score,
                    **{code: score for code in sorted(selected_subfields)}
                }

        if "c" in fields.get("245", ()):

            matched = sum(len(group["matched"]) for group in results.values())
            unmatched_names = sum(len(group["unmatched_names"]) for group in results.values())

            score = EntityCoverageMethod.calculate_coverage(matched, unmatched_names)

            if score is not None:
                scores["245"] = {
                    "score": score,
                    "c": score
                }

        return scores