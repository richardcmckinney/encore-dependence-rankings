"""Regenerate the analysis and verify each output against its SHA-256 digest."""

import argparse
import hashlib
import json
import subprocess
import sys
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
ENCORE_OUTPUTS = (
    "encore_data_audit_summary.json",
    "encore_isic_section_counts.csv",
    "encore_rating_counts.csv",
    "encore_rank_robustness.json",
    "encore_service_support.json",
    "encore_screening_domains.json",
    "encore_activity_keys.csv",
    "encore_screening_pairs.csv",
    "encore_rubric_cell_outcomes.csv",
    "encore_external_benchmarks.json",
    "encore_additional_screens.json",
    "encore_support_by_section_pair.csv",
    "encore_completion_evidence.json",
    "encore_comparison_evidence.csv",
    "encore_grade_edits.csv",
    "encore_assessment_priority.csv",
    "encore_reversal_evidence.json",
    "encore_reversal_pairs.csv",
    "simultaneous_completion.csv",
    "completion_witness.csv",
    "optimal_stability.json",
    "optimal_stability.csv",
    "optima_summary.json",
    "optima_comparison.csv",
    "optima_alternatives.csv",
    "minimum_coverage.json",
    "assessment_yields.csv",
    "screening_lists.json",
    "decision_panels.json",
)
ISSUER_OUTPUT = "hii_shipbuilding_segments.json"
EXAMPLE_OUTPUTS = (
    "mathematical_illustrations.json",
    "formal_examples.json",
    "covariance_rank_checks.json",
    "additional_model_examples.json",
    "information_and_risk.json",
)


def run(script, *arguments, stdout=None):
    subprocess.run(
        [sys.executable, "-B", "-E", str(ROOT / "code" / script), *map(str, arguments)],
        check=True,
        cwd=ROOT,
        stdout=stdout,
    )


def verify(input_path=None, save=None):
    if save is not None and save.exists():
        raise RuntimeError(f"Choose a new results directory. The destination exists: {save}")
    if input_path is not None and not input_path.is_file():
        raise RuntimeError("Provide the September 2025 ENCORE dependency ratings CSV using --input. See README.md.")
    selected = EXAMPLE_OUTPUTS if input_path is None else ENCORE_OUTPUTS + (ISSUER_OUTPUT,) + EXAMPLE_OUTPUTS
    with TemporaryDirectory() as directory:
        output_dir = Path(directory)
        if input_path is not None:
            with (output_dir / ISSUER_OUTPUT).open("wb") as output:
                run("verify_issuer_receipt.py", stdout=output)
            run("audit_encore.py", "--input", input_path, "--output-dir", output_dir)
            run("audit_rank_robustness.py", "--input", input_path,
                "--output", output_dir / "encore_rank_robustness.json")
            run("audit_service_support.py", "--input", input_path,
                "--output", output_dir / "encore_service_support.json")
            run("audit_screening_domains.py", "--input", input_path, "--output-dir", output_dir)
            run("audit_additional_screens.py", "--input", input_path, "--output-dir", output_dir)
            run("benchmark_external.py", "--input", input_path, "--output", output_dir / "encore_external_benchmarks.json")
            run("check_screening_sensitivities.py", "--input", input_path, "--outputs", output_dir)
            run("check_rubric_cells.py", "--input", input_path,
                "--table", output_dir / "encore_rubric_cell_outcomes.csv")
            run("audit_completion_evidence.py", "--input", input_path, "--output-dir", output_dir)
            run("check_reversal.py", input_path, output_dir)
            run("verify_completion.py", "--input", input_path, "--certificate",
                ROOT / "data" / "completion_certificate.json", "--output", output_dir)
            run("check_completion_domains.py", "--input", input_path, "--certificate",
                ROOT / "data" / "completion_certificate.json",
                "--evidence", output_dir / "encore_comparison_evidence.csv")
            run("check_optimal_stability.py", "--input", input_path, "--certificate",
                ROOT / "data" / "completion_certificate.json", "--output-dir", output_dir)
            run("crosscheck_optima.py", "--input", input_path, "--certificate",
                ROOT / "data" / "completion_certificate.json", "--results", output_dir)
            run("check_optima.py", "--input", input_path, "--witnesses",
                ROOT / "data" / "optimal_examples.json", "--output-dir", output_dir)
            with (output_dir / "minimum_coverage.json").open("wb") as receipt:
                run("../minimum/verify.py", "--input", input_path, stdout=receipt)
            run("assess.py", "--input", input_path, "--stability", output_dir / "optimal_stability.csv",
                "--output", output_dir / "assessment_yields.csv")
            with (output_dir / "screening_lists.json").open("wb") as output:
                run("screening_lists.py", "--stability", output_dir / "optimal_stability.csv", stdout=output)
            run("decision_panels.py", "--input", input_path, "--output", output_dir / "decision_panels.json")
        run("verify_illustrations.py", "--output", output_dir / "mathematical_illustrations.json")
        for script, output_name in (
            ("verify_formal.py", "formal_examples.json"),
            ("verify_additional_examples.py", "additional_model_examples.json"),
            ("verify_information_and_risk.py", "information_and_risk.json"),
            ("verify_covariance_rank.py", "covariance_rank_checks.json"),
        ):
            with (output_dir / output_name).open("wb") as output:
                run(script, stdout=output)
        generated = {path.name for path in output_dir.iterdir() if path.is_file()}
        if generated != set(selected):
            raise RuntimeError("Generated output file set differs from the selected verification mode.")
        reference = json.loads((ROOT / "output_checksums.json").read_text(encoding="utf-8"))
        if input_path is not None and set(reference) != set(selected):
            raise RuntimeError("Reference checksums differ from the full output file list.")
        for name in selected:
            digest = hashlib.sha256((output_dir / name).read_bytes()).hexdigest()
            if digest != reference[name]:
                raise RuntimeError(f"Generated output differs from the reference: {name}")
            print(f"{digest}  {name}")
        if save is not None:
            shutil.copytree(output_dir, save)
            print(f"Saved verified outputs to {save}.")
        if input_path is None:
            print("Verified five data-free example outputs. ENCORE source-dependent analyses were not run.")
        else:
            print(f"Verified all {len(selected)} outputs: {len(ENCORE_OUTPUTS)} ENCORE files, one issuer calculation and five synthetic checks.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--input", type=Path, default=ROOT / "data" / "encore_dependency_raw.csv",
                      help="Path to the unchanged September 2025 dependency ratings CSV")
    mode.add_argument("--examples-only", action="store_true", help="Run the data-free mathematical examples")
    parser.add_argument("--save", type=Path, help="Keep verified outputs in a new directory")
    args = parser.parse_args()
    try:
        verify(None if args.examples_only else args.input.resolve(), args.save)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Verification failed: {exc}\n")


if __name__ == "__main__":
    main()
