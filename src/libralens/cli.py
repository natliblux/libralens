import argparse
import sys
from .libralens import LibraLens
from .run import load_runs
from . import __version__

def add_run_arguments(parser):

    parser.add_argument("--eval", required=True, help="file (.xml or .txt) or directory containing marc records to be evaluated")

    run_group = parser.add_mutually_exclusive_group(required=False)
    run_group.add_argument("--methods", nargs="+", help="evaluation methods to run")
    run_group.add_argument("--runs", help="json file defining evaluation runs")

    parser.add_argument("--fields", nargs="+", default=None, help="marc fields to be considered")
    parser.add_argument("--gold", help="file (.xml or .txt) or directory containing corresponding gold standard marc records")
    parser.add_argument("--platinum", help="file (.xml or .txt) or directory containing corresponding platinum standard marc records")
    parser.add_argument("--text", help="file (.txt) or directory containing corresponding document plain text")
    parser.add_argument("--pdf", help="pdf file or directory containing corresponding source pdf documents")
    parser.add_argument("--output", help="directory to write evaluation results and document data")
    parser.add_argument("--port", type=int, default=None, help="port for the human-rating interface")

def run(args):

    if args.runs and args.fields is not None:
        raise ValueError("fields cannot be provided together with runs")

    libralens = LibraLens(
        eval=args.eval,
        methods=args.methods if not args.runs else None,
        runs=load_runs(args.runs) if args.runs else None,
        fields=args.fields,
        gold=args.gold,
        platinum=args.platinum,
        text=args.text,
        pdf=args.pdf,
        output=args.output,
        port=args.port,
        verbose=True
    )

    libralens.run()

def main():

    parser = argparse.ArgumentParser(description="LibraLens CLI")
    parser.add_argument("--version", action="version", version=f"LibraLens {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="run evaluation methods on MARC records", prog="libralens")
    run_parser.add_argument("--version", action="version", version=f"LibraLens {__version__}")
    add_run_arguments(run_parser)

    rating_parser = subparsers.add_parser("rate", help="open an existing rating session")
    rating_parser.add_argument("output", help="directory containing a rating session")
    rating_parser.add_argument("--port", type=int, default=None, help="port for the human-rating interface")

    aggregation_parser = subparsers.add_parser("aggregate", help="aggregate existing evaluation scores")
    aggregation_parser.add_argument("output", help="directory containing evaluation results")
    aggregation_parser.add_argument("module", nargs="?", help="aggregation module name")
    aggregation_parser.add_argument("--keys", action="store_true", help="print available score keys")

    # Show run arguments in top-level help
    parser.format_help = run_parser.format_help

    if len(sys.argv) > 1 and sys.argv[1] not in ("run", "rate", "aggregate", "-h", "--help", "--version"):
        args = parser.parse_args(["run"] + sys.argv[1:])
    else:
        args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return

    try:
        if args.command == "rate":
            LibraLens.rate(args.output, port=args.port)
        elif args.command == "aggregate":
            if args.module is None and not args.keys:
                raise ValueError("provide an aggregation module or --keys")
            LibraLens.aggregate(args.output, args.module, keys=args.keys, verbose=True)
        else:
            run(args)

    except ValueError as e:
        parser.error(str(e))

if __name__ == "__main__":
    main()