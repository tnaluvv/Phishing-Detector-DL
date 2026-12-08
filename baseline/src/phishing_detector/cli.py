"""Command-line entry point."""
import argparse
import json
import sys
from pathlib import Path
from .training import train
from .evaluation import evaluate, predict
from .external_evaluation import evaluate_external


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Offline URL phishing detection')
    commands = parser.add_subparsers(dest='command', required=True)
    fitting = commands.add_parser('train')
    fitting.add_argument('--csv', type=Path, required=True)
    fitting.add_argument('--output', type=Path, required=True)
    fitting.add_argument('--seed', type=int, default=42)
    fitting.add_argument('--synthetic', action='store_true')
    evaluation = commands.add_parser('evaluate')
    evaluation.add_argument('--csv', type=Path, required=True)
    evaluation.add_argument('--run', type=Path, required=True)
    external = commands.add_parser('evaluate-external', help='Evaluate a frozen model on unseen-domain URLs')
    external.add_argument('--csv', type=Path, required=True,
                          help='UTF-8 table with url,label,source,observed_at (YYYY-MM-DD). Invalid rows abort the run.')
    external.add_argument('--run', type=Path, required=True)
    external.add_argument('--name', required=True, help='Unique report name under RUN/external')
    prediction = commands.add_parser('predict')
    prediction.add_argument('--url', required=True)
    prediction.add_argument('--model', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'train':
            result = {'manifest': str(train(args.csv, args.output, args.seed, args.synthetic))}
        elif args.command == 'evaluate':
            result = {'report': str(evaluate(args.csv, args.run))}
        elif args.command == 'evaluate-external':
            result = {'report': str(evaluate_external(args.csv, args.run, args.name))}
        else:
            result = predict(args.url, args.model)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
