"""Tests for send_file: video metadata and thumbnail."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock

import pytest
from telethon.tl.types import DocumentAttributeVideo

from telegram_mcp import client as client_mod
from telegram_mcp.client import TelegramMCPClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "telegram_mcp.client.load_config",
        lambda: {"api_id": 1, "api_hash": "x", "rate_limits": {}, "upload_dirs": [str(tmp_path)]},
    )
    monkeypatch.setattr("telegram_mcp.client.MessageCache", MagicMock())
    monkeypatch.setattr("telegram_mcp.client.ensure_dir", lambda p: None)
    monkeypatch.setattr("telegram_mcp.client.TelegramClient", MagicMock())
    monkeypatch.setattr("telegram_mcp.client._msg_to_dict", lambda m: {"ok": True})
    inst = TelegramMCPClient()
    inst._client = MagicMock()
    inst._client.send_file = AsyncMock()
    return inst


def _touch(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(b"x")
    return str(path)


async def test_video_gets_attributes_and_thumb(client, monkeypatch, tmp_path):
    seen = {}

    def fake_thumb(file_path, duration, out_path):
        open(out_path, "wb").write(b"jpg")
        seen["thumb_path"] = out_path
        seen["duration"] = duration
        return True

    monkeypatch.setattr(client_mod, "_probe_video", lambda p: (93.4, 1920, 1080))
    monkeypatch.setattr(client_mod, "_extract_thumbnail", fake_thumb)
    path = _touch(tmp_path, "clip.mp4")
    await client.send_file(123, path, caption="hi")

    kwargs = client._client.send_file.call_args.kwargs
    assert kwargs["supports_streaming"] is True
    assert kwargs["thumb"] == seen["thumb_path"]
    assert kwargs["caption"] == "hi"
    attr = kwargs["attributes"][0]
    assert isinstance(attr, DocumentAttributeVideo)
    assert (attr.duration, attr.w, attr.h, attr.supports_streaming) == (93, 1920, 1080, True)
    assert not os.path.exists(seen["thumb_path"])


async def test_video_without_thumb_still_streams(client, monkeypatch, tmp_path):
    monkeypatch.setattr(client_mod, "_probe_video", lambda p: (5.0, 640, 360))
    monkeypatch.setattr(client_mod, "_extract_thumbnail", lambda *a: False)
    path = _touch(tmp_path, "clip.mov")
    await client.send_file(123, path)
    kwargs = client._client.send_file.call_args.kwargs
    assert "thumb" not in kwargs
    assert kwargs["supports_streaming"] is True


async def test_video_falls_back_when_probe_fails(client, monkeypatch, tmp_path):
    monkeypatch.setattr(client_mod, "_probe_video", lambda p: None)
    path = _touch(tmp_path, "clip.mp4")
    await client.send_file(123, path)
    kwargs = client._client.send_file.call_args.kwargs
    assert set(kwargs) == {"caption", "reply_to"}


async def test_non_video_unchanged(client, monkeypatch, tmp_path):
    probe = MagicMock()
    monkeypatch.setattr(client_mod, "_probe_video", probe)
    path = _touch(tmp_path, "doc.pdf")
    await client.send_file(123, path, caption="c", reply_to=7)
    probe.assert_not_called()
    args, kwargs = client._client.send_file.call_args
    assert args == (123, path)
    assert kwargs == {"caption": "c", "reply_to": 7}
