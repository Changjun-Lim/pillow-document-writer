import logging

import pytest

from pillow_document import config

MODULE_LOGGERS = (
    "pillow_document.document_writer",
    "pillow_document.font_manager",
    "pillow_document.font_finder",
)


@pytest.fixture(autouse=True)
def reset_debug():
    yield
    config.debug(False)


def _stream_handlers():
    return [
        handler
        for handler in config.logger.handlers
        if isinstance(handler, logging.StreamHandler)
    ]


@pytest.mark.parametrize("name", MODULE_LOGGERS)
def test_debug_enables_debug_messages_of_every_module(name):
    config.debug(True)

    assert logging.getLogger(name).isEnabledFor(logging.DEBUG)


def test_debug_adds_default_handler_only_once():
    config.debug(True)
    config.debug(True)

    assert len(_stream_handlers()) == 1


def test_debug_off_restores_application_logging():
    config.debug(True)
    config.debug(False)

    assert config.logger.level == logging.NOTSET
    assert _stream_handlers() == []


def test_debug_without_default_handler_adds_no_handler():
    config.debug(True, default_handler=False)

    assert _stream_handlers() == []
