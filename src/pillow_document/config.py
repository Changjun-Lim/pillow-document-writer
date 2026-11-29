import logging

# Parent of every module logger of the package (pillow_document.document_writer,
# pillow_document.font_manager, ...), so its level applies to all of them.
logger = logging.getLogger("pillow_document")
logger.addHandler(logging.NullHandler())

_default_handler: logging.Handler | None = None


def debug(debug_on: bool = True, default_handler: bool = True) -> None:
    """Turn on/off debug logging for pillow-document-writer.

    Parameters
    ----------
    debug_on : bool, optional
        If ``True`` (default) then turn on debugging, ``False`` to turn off.
    default_handler : bool, optional
        If ``True`` (default) then use :class:`logging.StreamHandler` as the
        handler for log messages. It is added only once, however often this
        is called, and removed when debugging is turned off.
    """
    global _default_handler

    if debug_on:
        logger.setLevel(logging.DEBUG)
        if default_handler and _default_handler is None:
            _default_handler = logging.StreamHandler()
            _default_handler.setFormatter(logging.Formatter("%(message)s"))
            logger.addHandler(_default_handler)
    else:
        # NOTSET defers to the application's logging configuration.
        logger.setLevel(logging.NOTSET)
        if _default_handler is not None:
            logger.removeHandler(_default_handler)
            _default_handler = None
