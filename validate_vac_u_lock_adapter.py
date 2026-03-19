from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import os
import sys
import tempfile
from pathlib import Path


THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))


METRIC_NAMES = (
    "xmin",
    "xmax",
    "ymin",
    "ymax",
    "zmin",
    "zmax",
    "xlen",
    "ylen",
    "zlen",
    "volume",
)


def load_reference_stem_assembly(reference_file: Path):
    spec = importlib.util.spec_from_file_location("cq_params3_reference", reference_file)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load reference module from {reference_file}")

    module = importlib.util.module_from_spec(spec)
    with tempfile.TemporaryDirectory(prefix="quick_change_ref_") as temp_dir:
        previous_cwd = Path.cwd()
        try:
            os.chdir(temp_dir)
            with contextlib.redirect_stdout(io.StringIO()):
                spec.loader.exec_module(module)
        finally:
            os.chdir(previous_cwd)

    if not hasattr(module, "stem_assembly"):
        raise RuntimeError(f"{reference_file} did not define stem_assembly")

    return module.stem_assembly


def shape_metrics(shape) -> dict[str, float]:
    bbox = shape.BoundingBox()
    return {
        "xmin": bbox.xmin,
        "xmax": bbox.xmax,
        "ymin": bbox.ymin,
        "ymax": bbox.ymax,
        "zmin": bbox.zmin,
        "zmax": bbox.zmax,
        "xlen": bbox.xlen,
        "ylen": bbox.ylen,
        "zlen": bbox.zlen,
        "volume": shape.Volume(),
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate the preserved legacy Vac-U-Lock adapter geometry against "
            "the original cq_params3.py reference."
        )
    )
    parser.add_argument(
        "--reference-file",
        type=Path,
        default=THIS_DIR.parent / "cq_params3.py",
        help="Path to the reference cq_params3.py file.",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=1e-6,
        help="Absolute tolerance for bbox and volume comparisons.",
    )
    return parser


def run(argv: list[str] | None = None) -> int:
    from quick_change import BuildConfig, old_build_vac_u_lock_adapter

    parser = build_arg_parser()
    args = parser.parse_args(argv)

    reference_file = args.reference_file.resolve()
    if not reference_file.exists():
        parser.error(f"Reference file does not exist: {reference_file}")

    candidate_shape = old_build_vac_u_lock_adapter(BuildConfig()).val()
    reference_shape = load_reference_stem_assembly(reference_file).val()

    candidate_metrics = shape_metrics(candidate_shape)
    reference_metrics = shape_metrics(reference_shape)
    deltas = {
        name: candidate_metrics[name] - reference_metrics[name]
        for name in METRIC_NAMES
    }
    max_delta = max(abs(delta) for delta in deltas.values())

    print(f"reference_file: {reference_file}")
    print(f"tolerance: {args.tolerance}")
    for name in METRIC_NAMES:
        print(
            f"{name}: reference={reference_metrics[name]:.6f} "
            f"candidate={candidate_metrics[name]:.6f} delta={deltas[name]:.6f}"
        )

    if max_delta > args.tolerance:
        print(f"status: mismatch (max delta {max_delta:.6f})")
        return 1

    print("status: match")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
