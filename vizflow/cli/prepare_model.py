"""Prepare the pinned model cache without submitting business observations."""

import argparse

from ..config import get_settings
from ..forecasting.runtime import choose_backend, resolve_checkpoint


def main():
    parser = argparse.ArgumentParser(description="Prepare VizFlow AI model weights")
    parser.add_argument(
        "--download",
        action="store_true",
        help="Allow download of the pinned checkpoint (several GB)",
    )
    args = parser.parse_args()
    if args.download:
        get_settings().vizflow_model_allow_download = True
    print("Selected backend:", choose_backend())
    print("Checkpoint ready:", resolve_checkpoint())


if __name__ == "__main__":
    main()
