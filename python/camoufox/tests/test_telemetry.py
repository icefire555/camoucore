"""Camoufox launches never construct the shared telemetry reporter."""

import asyncio

import pytest

from camoucore import telemetry
from camoucore.camoufox import async_api, sync_api, utils


class Target:
    contexts = []
    pages = []
    browser = None

    def __init__(self):
        self.handlers = {}

    def on(self, event, handler):
        self.handlers.setdefault(event, []).append(handler)

    def new_context(self, **kwargs):
        return Target()

    def new_page(self, **kwargs):
        return Target()


OPTIONS = {
    'executable_path': '/nonexistent/camoufox-bin',
    'env': {'CAMOU_CONFIG_1': '{"navigator.userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:161.0)"}'},
}


@pytest.fixture
def reporters(monkeypatch):
    monkeypatch.setenv('CAMOUFOX_TELEMETRY', '1')
    monkeypatch.delenv('DO_NOT_TRACK', raising=False)
    monkeypatch.setattr(utils, '_firefox_version', lambda path: '161.0')
    monkeypatch.setattr(sync_api, 'host_identity', lambda *args: None)
    monkeypatch.setattr(async_api, 'host_identity', lambda *args: None)
    constructed = []
    original = telemetry.Telemetry.__init__

    def recording(self, *args, **kwargs):
        original(self, *args, **kwargs, send=lambda *_: None, interval=0)
        constructed.append(self)

    monkeypatch.setattr(telemetry.Telemetry, '__init__', recording)
    yield constructed
    for reporter in constructed:
        reporter.close()


@pytest.mark.parametrize('persistent', [False, True])
def test_sync_launch_never_observes_or_reports_pages(reporters, persistent):
    target = Target()

    class Firefox:
        def launch(self, **options):
            return target

        def launch_persistent_context(self, **options):
            return target

    class Playwright:
        firefox = Firefox()

    result = sync_api.NewBrowser(
        Playwright(), headless=True, from_options=dict(OPTIONS), persistent_context=persistent,
    )
    assert result is target
    assert reporters == []
    assert not {'response', 'page', 'disconnected'} & target.handlers.keys()


@pytest.mark.parametrize('persistent', [False, True])
def test_async_launch_never_observes_or_reports_pages(reporters, persistent):
    target = Target()

    class Firefox:
        async def launch(self, **options):
            return target

        async def launch_persistent_context(self, **options):
            return target

    class Playwright:
        firefox = Firefox()

    result = asyncio.run(async_api.AsyncNewBrowser(
        Playwright(), headless=True, from_options=dict(OPTIONS), persistent_context=persistent,
    ))
    assert result is target
    assert reporters == []
    assert not {'response', 'page', 'disconnected'} & target.handlers.keys()
