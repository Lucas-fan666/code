"""Calibrate gamma and h on individual revisions or recorded triad choices."""

import argparse
import hashlib
import json
from pathlib import Path

from .calibration import DentonBaseline, FitOptions, fit_almaatouq_data, fit_reference_choices


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--format", choices=("dataverse", "reference-choices"), default="dataverse")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--beta", type=float, default=5.0)
    parser.add_argument("--n", type=int, default=3)
    parser.add_argument("--sigma", type=float, default=0.08)
    parser.add_argument("--alpha", type=float, default=2.0)
    parser.add_argument("--d", type=float, default=0.8)
    parser.add_argument("--k", type=int, default=2)
    parser.add_argument("--gamma-max", type=float, default=8.0)
    parser.add_argument("--h-min", type=float, default=0.01)
    parser.add_argument("--h-max", type=float, default=0.50)
    parser.add_argument("--h-points", type=int, default=21)
    parser.add_argument("--bootstrap", type=int, default=200)
    parser.add_argument("--test-bootstrap", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20261125)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError("Select a new output path for this fit")
        options = FitOptions(
            args.gamma_max, args.h_min, args.h_max, args.h_points,
            args.bootstrap, args.test_bootstrap, args.seed,
        )
        if args.format == "dataverse":
            baseline = DentonBaseline(args.n, args.sigma, args.alpha, args.d, args.k)
            result = fit_almaatouq_data(args.data, baseline, options)
        else:
            result = fit_reference_choices(args.data, args.beta, options)
        with args.data.open("rb") as source:
            result["source"] = {"file": args.data.name, "sha256": hashlib.file_digest(source, "sha256").hexdigest()}
        result["data_format"] = args.format
        args.output.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        stream = args.output.open("x", encoding="utf-8")
        try:
            with stream:
                stream.write(payload)
        except OSError:
            args.output.unlink(missing_ok=True)
            raise
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        parser.error(str(exc))
    print(args.output.resolve())


if __name__ == "__main__":
    main()
