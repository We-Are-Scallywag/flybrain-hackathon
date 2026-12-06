"""Run the frozen DEV evaluator with one of two explicit baseline transforms."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from fly_nose_io.competition.olfactory_reliability import experiment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transform", choices=("as_distributed", "positive_evoked"))
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    output = options.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    data = experiment.HERE / "data"
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        (work / "data").mkdir()
        (work / "data/hallem_responses.csv").symlink_to(data / "hallem_responses.csv")
        metadata = json.loads((data / "source.json").read_text())
        multiplier = 0 if options.transform == "as_distributed" else -1
        metadata["spontaneous_spikes_per_s"] = {
            label: multiplier * baseline
            for label, baseline in metadata["spontaneous_spikes_per_s"].items()
        }
        (work / "data/source.json").write_text(json.dumps(metadata))
        # The reference evaluator adds this field before rectification and normalization.
        # Working in a separate process keeps its original data and recorded trials intact.
        experiment.HERE = work
        sys.argv = [sys.argv[0], "--panel", "dev", "--out", str(output), "--workers", "3"]
        experiment.main()


if __name__ == "__main__":
    main()
