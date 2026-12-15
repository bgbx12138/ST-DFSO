"""Prepare registered weather files from provider data in a separate workspace."""

import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inputs", type=Path, required=True, help="Destination for cases/ and optional downloads"
    )
    parser.add_argument(
        "--raw",
        type=Path,
        help="Read-only raw inputs using source/copernicus and source/gfs layout",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Acquire the requested products from their providers",
    )
    selections = parser.add_mutually_exclusive_group(required=True)
    selections.add_argument("--case", action="append")
    selections.add_argument("--all", action="store_true")
    args = parser.parse_args()
    if args.download and args.raw is not None:
        parser.error(
            "Use --raw for read-only source files, or --download for a writable acquisition directory."
        )
    inputs = args.inputs.absolute().resolve()
    if (inputs / "registry.json").is_file():
        parser.error("Use a separate destination from the registered input archive.")
    os.environ["STDFSO_INPUT_ROOT"] = str(inputs)
    os.environ["STDFSO_RAW_ROOT"] = str(args.raw.absolute().resolve() if args.raw else inputs / "source")
    from fetch_formal import CASES, cmems, get_wind, raw_path, resource_lock
    from prepare_case import prepare

    cases = sorted(CASES) if args.all else args.case
    for cid in cases:
        if cid not in CASES:
            parser.error(f"Unknown registered case: {cid}")
        spec = CASES[cid]
        if args.download:
            for kind in ("bathy", "wave", "cur", "wind"):
                with resource_lock(raw_path(spec, kind)):
                    if kind == "wind":
                        get_wind(spec)
                    else:
                        cmems(spec, kind)
        prepare(spec)


if __name__ == "__main__":
    main()
