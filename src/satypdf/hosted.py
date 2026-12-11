"""Opt-in saved-file selection inside supported hosted notebook kernels."""

import os
from collections.abc import Mapping
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from satypdf.errors import NotebookNotFoundError

COLAB = "Google Colab"
KAGGLE = "Kaggle"
COLAB_OUTPUT = Path("/content")
KAGGLE_OUTPUT = Path("/kaggle/working")
KAGGLE_INPUT = Path("/kaggle/input")


def hosted_platform(shell: object, environment: Mapping[str, str]) -> str | None:
    if type(shell).__module__.startswith("google.colab.") or "COLAB_RELEASE_TAG" in environment:
        return COLAB
    if "KAGGLE_KERNEL_RUN_TYPE" in environment:
        return KAGGLE
    return None


def hosted_output(platform: str | None) -> Path | None:
    if platform == COLAB:
        return COLAB_OUTPUT
    if platform == KAGGLE:
        return KAGGLE_OUTPUT
    return None


def select_saved_file(
    platform: str, environment: Mapping[str, str], stack: ExitStack,
) -> Path:
    if platform == COLAB:
        return _select_colab_file(stack)
    if environment.get("KAGGLE_KERNEL_RUN_TYPE", "").lower() == "interactive":
        return _select_kaggle_file()
    raise NotebookNotFoundError(
        "Kaggle file selection needs an interactive session. In a batch run, set "
        "SATYPDF_NOTEBOOK_PATH to the saved .ipynb file."
    )


def _select_colab_file(stack: ExitStack) -> Path:
    try:
        from google.colab import files

        upload = files.upload_file
    except (ImportError, AttributeError) as exc:
        raise NotebookNotFoundError(
            "Colab's file picker is unavailable. Download the saved .ipynb with its "
            "outputs, upload it in the Files pane, and set SATYPDF_NOTEBOOK_PATH."
        ) from exc
    directory = Path(stack.enter_context(TemporaryDirectory(prefix="satypdf-colab-")))
    # Use the public single-file picker with a caller-controlled temporary path.
    # Colab does not return the selected file's name through this helper.
    path = directory / "notebook.ipynb"
    print("Choose the saved .ipynb you downloaded from Colab, with its outputs.")
    try:
        upload(str(path))
    except (OSError, ValueError, RuntimeError) as exc:
        raise NotebookNotFoundError(
            "Colab did not provide a saved notebook. Run export again and choose one .ipynb."
        ) from exc
    return path


def _select_kaggle_file() -> Path:
    candidates: list[Path] = []
    for root in (KAGGLE_OUTPUT, KAGGLE_INPUT):
        for folder, directories, files in os.walk(root):
            directories[:] = sorted(name for name in directories if not name.startswith("."))
            candidates.extend(
                path for name in sorted(files)
                if not name.startswith(".") and name.lower().endswith(".ipynb")
                and not (path := Path(folder) / name).is_symlink()
            )
            if len(candidates) > 50:
                raise NotebookNotFoundError(
                    "Kaggle found more than 50 saved notebooks. Remove unused inputs "
                    "or set SATYPDF_NOTEBOOK_PATH to the notebook you want."
                )
    if not candidates:
        raise NotebookNotFoundError(
            "No saved .ipynb is available in Kaggle. Download the notebook with its "
            "outputs, attach the copy as private input, then run export again."
        )
    choices = "\n".join(f"{number}. {path}" for number, path in enumerate(candidates, 1))
    try:
        answer = int(input(f"Choose the saved notebook to export:\n{choices}\nFile number: "))
    except (EOFError, ValueError, RuntimeError) as exc:
        raise NotebookNotFoundError("Run export again and enter a file number.") from exc
    if not 1 <= answer <= len(candidates):
        raise NotebookNotFoundError("Run export again and enter a listed file number.")
    return candidates[answer - 1]
