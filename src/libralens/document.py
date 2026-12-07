from copy import deepcopy
from pathlib import Path
from .record import Record
from .funcs import normalize_text, resolve_264_tag
from .matching import create_mapping

class Document:

    def __init__(
        self,
        eval: Record,
        gold: Record | None = None,
        platinum: Record | None = None,
        text: str | None = None,
        pdf: Path | None = None
    ):

        self.eval = eval
        self.gold = gold
        self.platinum = platinum
        self.text = text
        self.pdf = pdf
        self.text_normalized = (normalize_text(text) if text is not None else None)
        self.eval_to_gold_mapping = (create_mapping(self.eval, self.gold) if self.gold is not None else {})
        self.eval_to_platinum_mapping = (create_mapping(self.eval, self.platinum) if self.platinum is not None else {})
        self.gold_to_platinum_mapping = (create_mapping(self.gold, self.platinum) if self.gold is not None and self.platinum is not None else {})

        self.eval_evaluation = deepcopy(self.eval)
        self.gold_evaluation = deepcopy(self.gold)
        self.platinum_evaluation = deepcopy(self.platinum)

        self._resolve_264_fields()

    def _resolve_264_fields(self) -> None:

        records = {
            "eval": self.eval_evaluation,
            "gold": self.gold_evaluation,
            "platinum": self.platinum_evaluation
        }

        fields = {
            (name, field["id"]): field
            for name, record in records.items()
            if record is not None
            for field in record.fields
            if field["tag"] == "264"
        }

        groups = {key: {key} for key in fields}

        mappings = [
            ("eval", "platinum", self.eval_to_platinum_mapping),
            ("eval", "gold", self.eval_to_gold_mapping),
            ("gold", "platinum", self.gold_to_platinum_mapping)
        ]

        for source, target, mapping in mappings:
            for source_id, target_id in mapping.items():

                source_key = (source, source_id)
                target_key = (target, target_id)

                if source_key not in groups or target_key not in groups:
                    continue

                source_group = groups[source_key]
                target_group = groups[target_key]

                if source_group == target_group:
                    continue

                if {name for name, _ in source_group} & {name for name, _ in target_group}:
                    continue

                merged = source_group | target_group

                for key in merged:
                    groups[key] = merged

        for key, field in fields.items():

            group = {
                name: fields[(name, field_id)]
                for name, field_id in groups[key]
            }

            field["tag"] = resolve_264_tag(
                eval_field=group.get("eval"),
                gold_field=group.get("gold"),
                platinum_field=group.get("platinum")
            )