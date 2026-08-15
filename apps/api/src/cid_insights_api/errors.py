class SubmissionConflict(ValueError):
    """An idempotency key was reused with different content."""


class ResourceDependencyMissing(ValueError):
    """A submission references data that has not been uploaded."""
