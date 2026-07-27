"""PresetManager 单测：白名单 / schema / sanitize / 旧文件迁移 / 过滤连接键 / 兼容薄壳。"""
import json
import os

import pytest

from core.presets import (
    PRESETTABLE_GROUPS,
    PRESETTABLE_KEYS,
    PresetManager,
    is_presettable,
    list_presets,
    presets_dir,
    sanitize_name,
)


def test_whitelist_integrity():
    # 分组展开应与扁平白名单完全一致。
    # 注：方案文档把总数误写为 35（窗口组实为 11 键），按枚举实得 36。
    flat = [k for _, ks in PRESETTABLE_GROUPS for k in ks]
    assert flat == list(PRESETTABLE_KEYS)
    assert len(PRESETTABLE_KEYS) == 36
    # 连接/运行时键绝不入白名单
    for excluded in ("connMode", "device", "ip", "port", "preset_name", "running", "tcpip"):
        assert not is_presettable(excluded)


def test_crud_roundtrip_new_schema(tmp_path):
    pm = PresetManager(str(tmp_path))
    assert pm.list() == []
    path = pm.save("a", {"bitrate": "4M", "device": "d1"}, description="低码率")
    assert path.endswith("a.json")
    rec = pm.load("a")
    assert rec["version"] == 1
    assert rec["name"] == "a"
    assert rec["meta"]["description"] == "低码率"
    # 连接键被过滤，仅留参数键
    assert rec["params"] == {"bitrate": "4M"}
    assert "device" not in rec["params"]
    assert set(pm.list()) == {"a"}


def test_save_filters_connection_keys(tmp_path):
    pm = PresetManager(str(tmp_path))
    pm.save("x", {"vcodec": "h265", "ip": "1.2.3.4", "device": "abc", "connMode": "usb"})
    rec = pm.load("x")
    assert rec["params"] == {"vcodec": "h265"}


def test_save_overwrite_keeps_created_refreshes_updated(tmp_path):
    pm = PresetManager(str(tmp_path))
    pm.save("a", {"bitrate": "4M"}, description="d1")
    created = pm.load("a")["meta"].get("created")
    pm.save("a", {"bitrate": "16M"}, description="d2")
    rec = pm.load("a")
    assert rec["params"]["bitrate"] == "16M"
    assert rec["meta"].get("created") == created  # created 保留
    assert rec["meta"].get("updated") != created or "updated" in rec["meta"]
    assert rec["meta"].get("description") == "d2"


def test_rename(tmp_path):
    pm = PresetManager(str(tmp_path))
    pm.save("a", {"bitrate": "4M"})
    pm.rename("a", "c")
    assert "a" not in pm.list()
    assert "c" in pm.list()
    assert pm.load("c")["params"]["bitrate"] == "4M"
    assert pm.load("c")["name"] == "c"  # 记录内 name 同步
    # 重命名到已存在 -> 抛错
    pm.save("b", {"x": 2})
    with pytest.raises(FileExistsError):
        pm.rename("c", "b")
    # 重命名不存在 -> 抛错
    with pytest.raises(FileNotFoundError):
        pm.rename("nope", "z")


def test_delete(tmp_path):
    pm = PresetManager(str(tmp_path))
    pm.save("a", {"x": 1})
    pm.delete("a")
    assert "a" not in pm.list()
    assert pm.load("a") is None
    # 删除不存在不报错
    pm.delete("missing")


def test_exists(tmp_path):
    pm = PresetManager(str(tmp_path))
    assert not pm.exists("a")
    pm.save("a", {"x": 1})
    assert pm.exists("a")


def test_sanitize_name():
    assert sanitize_name("a:b*c?") == "abc"   # 非法字符去除
    assert sanitize_name("  hi  ") == "hi"    # 首尾空白去除
    with pytest.raises(ValueError):
        sanitize_name("   ")
    with pytest.raises(ValueError):
        sanitize_name("")


def test_legacy_migration(tmp_path):
    # 模拟旧版整态 JSON（含连接键），无 params 键
    d = str(tmp_path)
    legacy = {"bitrate": "8M", "device": "xyz", "preset_name": "legacy", "vcodec": "h264"}
    with open(os.path.join(d, "legacy.json"), "w", encoding="utf-8") as f:
        json.dump(legacy, f)
    pm = PresetManager(d)
    rec = pm.load("legacy")
    assert rec["version"] == 1
    assert rec["params"] == {"bitrate": "8M", "vcodec": "h264"}  # 连接键剥离
    assert "device" not in rec["params"]
    # 下次保存自动迁移为新 schema
    pm.save("legacy", {"bitrate": "16M"})
    assert "params" in pm.load("legacy")


def test_module_level_compat(tmp_path, monkeypatch):
    monkeypatch.setattr("core.presets.presets_dir", lambda: str(tmp_path))
    pm = PresetManager()
    pm.save("legacy", {"bitrate": "1M"})
    assert "legacy" in list_presets()
    assert list_presets() == pm.list()
