from pathlib import Path
import importlib
from .scores import Scores
from .ui import launch
from .run import Run
from .funcs import record_to_xml, extract_pdf_images, compute_scores
import json
from .constants import FIELD_GROUPS, HUMAN_RATING_PORT
from .methods import METHODS
from .loader import load_documents
from .plot import create_results_plot
from .rating import RatingSession
from .llm import LLM
from . import __version__

class LibraLens:

    def __init__(
        self,
        eval: str | Path,
        methods: list[str] | None = None,
        fields: list[str] | None = None,
        runs: list[Run] | None = None,
        gold: str | Path | None = None,
        platinum: str | Path | None = None,
        text: str | Path | None = None,
        pdf: str | Path | None = None,
        output: str | Path | None = None,
        verbose: bool = False,
        port: int | None = None
    ):

        self.eval = eval
        self.gold = gold
        self.platinum = platinum
        self.text = text
        self.pdf = pdf
        self.output = Path(output) if output is not None else None
        self.verbose = verbose
        self.port = self._resolve_port(port)

        self._validate_output()

        if methods is not None and runs is not None:
            raise ValueError("provide either methods or runs, not both")

        if runs is not None and fields is not None:
            raise ValueError("fields cannot be provided when runs are used")

        if runs is not None:
            self.runs = [Run(id=run.id, method=run.method, fields=run.fields) for run in runs]
        else:
            if methods is None:
                methods = [name for name, cls in METHODS.items() if not self._missing_requirements(cls())]
            else:
                methods = list(dict.fromkeys(methods))
            self.runs = [Run(method=method, fields=fields) for method in methods]

        self._validate_runs()
        for run in self.runs:
            run.fields = self._resolve_fields(run.fields, METHODS[run.method].supported_fields)
        self.methods = list(dict.fromkeys(run.method for run in self.runs))
        self.fields = list(dict.fromkeys(field for run in self.runs for field in run.fields))
        self.method_instances = {run.id: METHODS[run.method]() for run in self.runs}
        self._validate_requirements()
        self.llm = LLM() if any(self.method_instances[run.id].requires_llm for run in self.runs) else None
        self.documents = load_documents(self.eval, self.gold, self.platinum, self.text, self.pdf)
        self.run_scores = {}
        self.document_scores = {}
        self.results = []

    def run(self, open_ui: bool = True) -> None:

        if self.output:
            self._validate_existing_documents()

        if self.verbose:
            self._print_info()

        self.results = [{"id": i, "runs": {}} for i in range(len(self.documents))]

        run_width = max(len(run.id) for run in self.runs)

        for run in self.runs:

            method = self.method_instances[run.id]
            if method.deferred:
                continue

            method_results = method.run(docs=self.documents, fields=run.fields, llm=self.llm, verbose=self.verbose, desc=f"{run.id:<{run_width}}")

            for i, result in enumerate(method_results):
                self.results[i]["runs"][run.id] = {
                    "method": run.method,
                    "version": __version__,
                    **result
                }

        if self.output:
            self._merge_previous_results()
        self.document_scores, self.run_scores = compute_scores(self.results)

        if self.output:
            if self.verbose:
                print("\npreparing output folder...", flush=True)

            rating_exists = (self.output / "session.json").is_file()
            self._write_output()
            if "human-rating" in self.methods:
                if not rating_exists:
                    RatingSession(self.output).create(
                        [run for run in self.runs if run.method == "human-rating"],
                        len(self.documents)
                    )
                if open_ui:
                    self.rate(self.output, port=self.port)

        if self.verbose:
            self._print_results()

    def _validate_existing_documents(self) -> None:

        results_path = self.output / "results.json"
        if not results_path.is_file():
            return

        with results_path.open(encoding="utf-8") as file:
            previous = json.load(file)
        if len(previous) != len(self.documents):
            raise ValueError("document count differs from existing output")

        width = len(str(len(self.documents) - 1))
        for i, document in enumerate(self.documents):
            path = self.output / "documents" / f"{i:0{width}d}" / "eval.xml"
            if not path.is_file() or path.read_text(encoding="utf-8") != record_to_xml(document.eval):
                raise ValueError(f"document {i} differs from existing output")

    def _merge_previous_results(self) -> None:

        results_path = self.output / "results.json"

        if not results_path.is_file():
            return

        with results_path.open(encoding="utf-8") as file:
            previous = json.load(file)

        for old, new in zip(previous, self.results):
            if old["id"] != new["id"]:
                raise ValueError("document IDs differ from existing output")
            old["runs"].update(new["runs"])

        self.results = previous

    def _format_fields(self, fields) -> str:

        values = []

        for field, subfields in fields.items():
            if not subfields:
                values.append(field)
            else:
                values.extend(f"{field}.{subfield}" for subfield in sorted(subfields))

        return ", ".join(values)

    def _print_info(self) -> None:

        documents_str = "document" if len(self.documents) == 1 else "documents"

        types = ["eval"]
        if self.gold is not None:
            types.append("gold")
        if self.platinum is not None:
            types.append("platinum")
        if self.text is not None:
            types.append("text")
        if self.pdf is not None:
            types.append("pdf")

        print(f"{len(self.documents)} {documents_str}")
        print(f"  {', '.join(types)}")
        print()

        for run in self.runs:
            print(f"run: {run.id} ({run.method})")
            print(f"  {self._format_fields(run.fields)}")
            print()

    def _print_results(self) -> None:

        print()
        print("document scores")
        for document_id, score in self.document_scores.items():
            score_str = f"{score:.3f}" if score is not None else f"{'n/a':>5}"
            print(f"  {score_str} document {document_id}")

        print()
        print("run scores")
        for run_id, score in self.run_scores.items():
            score_str = f"{score:.3f}" if score is not None else f"{'n/a':>5}"
            print(f"  {score_str} {run_id}")
        print()

    def _write_output(self) -> None:

        self.output.mkdir(parents=True, exist_ok=True)
        documents_dir = self.output / "documents"
        documents_dir.mkdir(exist_ok=True)

        # detailed evaluation results
        results_file = self.output / "results.json"

        with results_file.open("w", encoding="utf-8") as file:
            json.dump(self.results, file, indent=4, ensure_ascii=False)

        # plot
        completed_runs = list(self.run_scores)
        create_results_plot(results=self.results, runs=completed_runs, output_path=self.output / "results.png")

        # document data
        width = len(str(len(self.documents) - 1))
        for i, document in enumerate(self.documents):

            document_dir = documents_dir / f"{i:0{width}d}"
            document_dir.mkdir(exist_ok=True)

            eval_path = document_dir / "eval.xml"
            if not eval_path.exists():
                eval_path.write_text(record_to_xml(document.eval), encoding="utf-8")
            if document.gold is not None:
                (document_dir / "gold.xml").write_text(record_to_xml(document.gold), encoding="utf-8")
            if document.platinum is not None:
                (document_dir / "platinum.xml").write_text(record_to_xml(document.platinum), encoding="utf-8")
            if document.text is not None:
                (document_dir / "text.txt").write_text(document.text, encoding="utf-8")
            if document.pdf:
                images_dir = document_dir / "images"
                if not images_dir.exists():
                    images_dir.mkdir()
                    extract_pdf_images(document.pdf, images_dir)

    def _validate_output(self) -> None:

        if self.output is None:
            return

        if self.output.exists() and not self.output.is_dir():
            raise ValueError(f"output path is not a directory: {self.output}")

    def _validate_requirements(self) -> None:

        for run in self.runs:
            method = self.method_instances[run.id]
            missing = self._missing_requirements(method)
            if missing:
                raise ValueError(f"method '{method.name}' requires: {', '.join(missing)}")

    def _validate_runs(self) -> None:

        if not self.runs:
            raise ValueError("at least one run must be provided")

        ids = [run.id for run in self.runs]

        if any(not isinstance(id, str) or not id.strip() for id in ids):
            raise ValueError("run ids must be nonempty strings")

        if len(ids) != len(set(ids)):
            duplicates = sorted({id for id in ids if ids.count(id) > 1})
            raise ValueError(f"duplicate run ids: {', '.join(duplicates)}")

        if sum(run.method == "human-rating" for run in self.runs) > 1:
            raise ValueError("human-rating can only be configured once")

        invalid_methods = [run.method for run in self.runs if run.method not in METHODS]

        if invalid_methods:
            raise ValueError(f"unsupported methods: {', '.join(invalid_methods)}")

    def _resolve_fields(self, fields: list[str] | None, supported_fields: dict[str, tuple[str, ...]]) -> dict[str, set[str]]:

        if fields is None:
            return {field: set(subfields) for field, subfields in supported_fields.items()}

        resolved = {}

        for selector in fields:

            if "." in selector:
                field, subfield = selector.split(".", 1)
                if field not in supported_fields or subfield not in supported_fields[field]:
                    continue
                resolved.setdefault(field, set()).add(subfield)

            else:
                field = selector
                if field not in supported_fields:
                    continue
                resolved[field] = set(supported_fields[field])

        for group in FIELD_GROUPS:

            selected_subfields = set().union(*(resolved.get(field, set()) for field in group))

            if not selected_subfields:
                continue

            for field in group:
                if field not in supported_fields:
                    continue
                for subfield in selected_subfields:
                    if subfield in supported_fields[field]:
                        resolved.setdefault(field, set()).add(subfield)

        return resolved

    def _missing_requirements(self, method) -> list[str]:

        missing = []

        if method.requires_gold and self.gold is None:
            missing.append("gold records")
        if method.requires_platinum and self.platinum is None:
            missing.append("platinum records")
        if method.requires_reference and self.gold is None and self.platinum is None:
            missing.append("gold or platinum records")
        if method.requires_text and self.text is None:
            missing.append("plain text")
        if method.requires_pdf and self.pdf is None:
            missing.append("pdf documents")
        if method.requires_output and self.output is None:
            missing.append("output directory")
        if method.requires_llm and not LLM.is_configured():
            missing.append("llm configuration")

        return missing

    @staticmethod
    def rate(output: str | Path, port: int | None = None) -> None:

        port = LibraLens._resolve_port(port)

        print(f"human-rating: open http://localhost:{port} in your browser")
        launch(output, port=port)

    @staticmethod
    def aggregate(output: str | Path, module: str | None = None, keys: bool = False, verbose: bool = False) -> dict[str, float]:

        output = Path(output)
        results_path = output / "results.json"

        if not results_path.is_file():
            raise ValueError(f"results file not found: {results_path}")

        with results_path.open(encoding="utf-8") as file:
            results = json.load(file)

        scores_by_document = [Scores(document["runs"]) for document in results]
        score_catalog = {}
        for document, scores in zip(results, scores_by_document):
            for key, score in scores.items():
                score_catalog.setdefault(key, {})[str(document["id"])] = score

        for values in score_catalog.values():
            values["average"] = sum(values.values()) / len(values)
        score_catalog = dict(sorted(score_catalog.items()))
        scores_path = output / "scores.json"
        scores_path.write_text(json.dumps(score_catalog, indent=4), encoding="utf-8")

        if keys:
            print(f"available score keys ({len(results)} documents):")
            width = max((len(key) for key in score_catalog), default=0)

            for key, values in score_catalog.items():
                print(f"  {key:<{width}}  {len(values) - 1}/{len(results)}")

        if module is None:
            return {}

        try:
            aggregation = importlib.import_module(f".aggregate.{module}", package="libralens")
        except ModuleNotFoundError as e:
            if e.name == f"libralens.aggregate.{module}":
                raise ValueError(f"aggregation module not found: {module}") from e
            raise

        if not callable(getattr(aggregation, "aggregate", None)):
            raise ValueError(f"aggregation module '{module}' must define an aggregate(scores) function")

        aggregated_scores = {}

        for document, scores in zip(results, scores_by_document):
            values = aggregation.aggregate(scores)
            for key, score in values.items():
                if score is not None:
                    aggregated_scores.setdefault(key, {})[str(document["id"])] = score
            if verbose:
                print(f"document {document['id']}: {values}")
        for values in aggregated_scores.values():
            values["average"] = sum(values.values()) / len(values)
        if verbose:
            print(f"\ndataset averages based on '{module}'")
            for key, values in aggregated_scores.items():
                print(f"  {key}: {values['average']:.4f}")

        return aggregated_scores

    @staticmethod
    def _resolve_port(port: int | None) -> int:

        if port is None:
            return HUMAN_RATING_PORT

        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("port must be an integer between 1 and 65535")

        return port