import re
from datetime import datetime
from ..constants import GROUPED_FIELDS, MARC_LANGUAGE_CODES, MARC_RELATOR_CODES, FIELD_GROUPS
from .base import BaseMethod

class FieldValidityMethod(BaseMethod):

    name = "field-validity"

    supported_fields = {
        "008": ("00-05", "07-10", "35-37"),
        "020": ("a",),
        "041": ("a",),
        "100": ("4",),
        "110": ("4",),
        "700": ("4",),
        "710": ("4",)
    }

    def run_doc(self, doc, fields, llm=None):

        valid = []
        invalid = []

        if "008" in fields:
            self.check_008(doc.eval, fields["008"], valid, invalid)

        if "020" in fields and "a" in fields["020"]:
            self.check_isbn(doc.eval, valid, invalid)

        if "041" in fields and "a" in fields["041"]:
            self.check_041(doc.eval, valid, invalid)

        relator_tags = {tag for tag in GROUPED_FIELDS & fields.keys() if "4" in fields[tag]}
        if relator_tags:
            self.check_relators(doc.eval, relator_tags, valid, invalid)

        total = len(valid) + len(invalid)
        score = len(valid) / total if total else None

        return {
            "score": score,
            "references": {
                "none": {
                    "score": score,
                    **self.build_field_scores(valid, invalid)
                }
            } if score is not None else {},
            "info": {
                "valid": valid,
                "invalid": invalid
            }
        }

    def check_isbn(self, record, valid, invalid) -> None:

        if record.isbn_normalized is None:
            return

        result = {
            "field": "020",
            "subfield": "a",
            "value": record.isbn_normalized,
        }

        if self.is_valid_isbn(record.isbn_normalized):
            valid.append(result)
        else:
            invalid.append(result)

    def check_041(self, record, valid, invalid) -> None:

        for lang_code in record.lang_codes:

            result = {
                "field": "041",
                "subfield": "a",
                "value": lang_code,
            }

            if lang_code in MARC_LANGUAGE_CODES:
                valid.append(result)
            else:
                invalid.append(result)

    def check_008(self, record, positions, valid, invalid) -> None:

        for field in record.fields:
            if field["tag"] != "008":
                continue
            for subfield in field["subfields"]:
                code = subfield["code"]
                value = subfield["value"]
                if code not in positions:
                    continue
                result = {
                    "field": "008",
                    "subfield": code,
                    "value": value,
                }
                if code == "00-05":
                    is_valid = self.is_valid_008_date(value)
                elif code == "07-10":
                    is_valid = self.is_valid_008_year(value)
                elif code == "35-37":
                    is_valid = value in MARC_LANGUAGE_CODES
                else:
                    continue
                if is_valid:
                    valid.append(result)
                else:
                    invalid.append(result)

    def check_relators(self, record, tags, valid, invalid) -> None:

        for tag in tags:

            for relator in record.relators[tag]:

                result = {
                    "field": tag,
                    "subfield": "4",
                    "value": relator,
                }

                if relator in MARC_RELATOR_CODES:
                    valid.append(result)
                else:
                    invalid.append(result)

    @staticmethod
    def is_valid_isbn(full_isbn: str) -> bool:

        isbn = re.sub(r"[\s-]", "", full_isbn)

        if len(isbn) == 10:
            return FieldValidityMethod.is_valid_isbn10(isbn)

        if len(isbn) == 13:
            return FieldValidityMethod.is_valid_isbn13(isbn)

        return False

    @staticmethod
    def is_valid_isbn10(isbn: str) -> bool:

        if not isbn[:9].isdigit():
            return False

        if not (isbn[-1].isdigit() or isbn[-1] in {"X", "x"}):
            return False

        total = 0

        for i, char in enumerate(isbn):
            value = 10 if char in {"X", "x"} else int(char)
            total += (10 - i) * value

        return total % 11 == 0

    @staticmethod
    def is_valid_isbn13(isbn: str) -> bool:

        if not isbn.isdigit():
            return False

        if not isbn.startswith(("978", "979")):
            return False

        total = sum(int(isbn[i]) * (1 if i % 2 == 0 else 3) for i in range(12))
        expected = (10 - total % 10) % 10

        return int(isbn[-1]) == expected

    @staticmethod
    def is_valid_008_date(value: str) -> bool:

        if not re.fullmatch(r"\d{6}", value):
            return False
        try:
            datetime.strptime(value, "%y%m%d")
            return True
        except ValueError:
            return 

    @staticmethod
    def is_valid_008_year(value: str) -> bool:

        return len(value) == 4 and bool(re.fullmatch(r"[0-9]*u*", value))

    @staticmethod
    def build_field_scores(valid: list[dict], invalid: list[dict]) -> dict:

        checks = {}

        for entries, score in ((valid, 1.0), (invalid, 0.0)):
            for entry in entries:
                tag = entry["field"]
                part = entry["subfield"]

                checks.setdefault(tag, {}).setdefault(part, []).append(score)

        for group in FIELD_GROUPS:
            tags = sorted(group)
            group_name = "/".join(tags)

            group_checks = {}

            for tag in tags:
                for part, scores in checks.get(tag, {}).items():
                    group_checks.setdefault(part, []).extend(scores)

            if group_checks:
                checks[group_name] = group_checks

        fields = {}

        for tag, parts in checks.items():
            scores = [score for values in parts.values() for score in values]

            fields[tag] = {
                "score": sum(scores) / len(scores),
                **{part: sum(values) / len(values) for part, values in parts.items()}
            }

        return fields