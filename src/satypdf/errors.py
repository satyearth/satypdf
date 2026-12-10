"""Public exception types."""


class SatyPDFError(Exception):
    """Base exception for SatyPDF failures."""


class NotebookNotFoundError(SatyPDFError):
    """No readable saved notebook path could be resolved."""


class NotebookAmbiguousError(SatyPDFError):
    """More than one notebook matches automatic discovery."""


class NotebookReadError(SatyPDFError):
    """A saved notebook could not be parsed or validated."""


class NotebookUnsavedError(NotebookReadError):
    """Legacy freshness error retained for callers that import it."""


class UnsupportedFormatError(SatyPDFError):
    """An export format or destination extension is unsupported."""


class ExportDestinationError(SatyPDFError):
    """An export destination is unsafe, already exists or cannot be written."""


class UnsupportedOutputError(SatyPDFError):
    """A saved output cannot be rendered without losing its content."""


class UnsupportedMathError(SatyPDFError):
    """A saved mathematical expression cannot be typeset."""


class ExportNotImplementedError(SatyPDFError):
    """Reserved for unsupported export features not implemented yet."""

