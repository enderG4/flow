class RunStopped(Exception):
    """Raised inside a block when the stop flag is set."""


class BlockError(Exception):
    """A block failed at runtime."""


class ConfigError(Exception):
    """A flow or block configuration is invalid."""
