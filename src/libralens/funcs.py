import xml.etree.ElementTree as ET
import re
import unicodedata
import fitz
from pathlib import Path
from pathlib import Path
import fitz
from .constants import PDF_N_PAGES, PDF_LARGE_IMG_DIM, PDF_IMAGE_SCALE, INDICATORS_264, FIELDS_264

def compute_scores(results: list) -> tuple:

    document_scores = {}

    for result in results:
        scores = [run["score"] for run in result["runs"].values() if run.get("score") is not None]
        document_score = sum(scores) / len(scores) if scores else None
        result["score"] = document_score
        document_scores[result["id"]] = document_score

    run_scores = {}

    run_ids = dict.fromkeys(run_id for result in results for run_id in result["runs"])

    for run_id in run_ids:
        scores = [result["runs"][run_id]["score"] for result in results if run_id in result["runs"] and result["runs"][run_id].get("score") is not None]

        if scores:
            run_scores[run_id] = sum(scores) / len(scores)

    return document_scores, run_scores

def extract_pdf_images(pdf_path: Path, output_dir: Path) -> None:

    with fitz.open(pdf_path) as pdf:
        n_pages = len(pdf)
        if n_pages == 0:
            raise ValueError(f"pdf contains zero pages: {pdf_path}")

        indices = sorted(set(range(min(PDF_N_PAGES, n_pages))) | set(range(max(0, n_pages - PDF_N_PAGES), n_pages)))

        for j, i in enumerate(indices):
            page = pdf[i]
            scale = min(PDF_IMAGE_SCALE, PDF_LARGE_IMG_DIM / max(page.rect.width, page.rect.height))
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
            pix.save(output_dir / f"{j:02d}.png")

def extract_pdf_text(pdf_path: str | Path) -> str:

    with fitz.open(pdf_path) as doc:
        text = "\n\n".join(page.get_text("text") for page in doc)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n", "\n\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"\n +", "\n", text)
    return text.strip()

def record_to_xml(record) -> str:

    root = ET.Element("record", xmlns="http://www.loc.gov/MARC21/slim")

    for field in record.fields:

        if "value" in field:
            element = ET.SubElement(root, "controlfield", tag=field["tag"])
            element.text = field["value"]
        else:
            element = ET.SubElement(root, "datafield", tag=field["tag"], ind1=field["ind1"], ind2=field["ind2"])
            for subfield in field["subfields"]:
                subfield_element = ET.SubElement(element, "subfield", code=subfield["code"])
                subfield_element.text = subfield["value"]

    ET.indent(root, space="    ")
    return ET.tostring(root, encoding="unicode", xml_declaration=False)

def join_subfields(field: dict, codes: set[str]) -> str:

    values = [
        subfield["value"]
        for subfield in field["subfields"]
        if subfield["code"] in codes
    ]

    return " ".join(values)

def remove_namespaces(root: ET.Element) -> ET.Element:

    for elem in root.iter():
        if "}" in elem.tag:
            elem.tag = elem.tag.split("}", 1)[1]

    return root

def normalize_text(text: str) -> str:

    text = unicodedata.normalize("NFKC", text)
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def remove_angle_brackets(s: str) -> str:
    if s is None:
        return None
    return s.replace("<<", "").replace(">>", "")

def resolve_264_indicator(eval_field=None, gold_field=None, platinum_field=None):

    for field in (platinum_field, gold_field, eval_field):
        if field is not None and field["ind2"] in INDICATORS_264:
            return field["ind2"]
    return None

def resolve_264_tag(eval_field=None, gold_field=None, platinum_field=None):

    indicator = resolve_264_indicator(eval_field, gold_field, platinum_field)
    return f"264-{indicator}" if indicator is not None else "264"

def expand_evaluation_fields(fields, *records) -> dict:

    if "264" not in fields:
        return fields

    expanded = dict(fields)
    subfields = expanded.pop("264")

    tags = {
        field["tag"]
        for record in records
        if record is not None
        for field in record.fields
        if field["tag"] in FIELDS_264
    }

    for tag in sorted(tags or {"264"}):
        expanded[tag] = set(subfields)

    return expanded