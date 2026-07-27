"""PresetPanel / PresetManageDialog 行为测试（T5）。

依赖 tests/conftest.py 的 session 级 QApplication，因此可以实例化 QWidget 做真实行为验证。

要点：
- 选中下拉项 -> presetChosen 发射该预设名，且（按 MainWindow 契约）接 load_preset。
- 管理对话框的 新增/保存（编辑）/另存为/改名/复制/删除 均经 controller 表面。
- 「设置」核心：勾选哪些字段，保存就只含哪些（连接键永远排除）。
- 删除活动预设后，面板下拉回到空白项（set_current 处理空名）。
"""
from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import QInputDialog, QMessageBox

from ui.preset_panel import PresetPanel, PresetManageDialog


class FakePresets:
    """内存版 PresetManager（新 schema），供 FakeController 使用。"""

    def __init__(self):
        self._store: dict[str, dict] = {}

    def list(self) -> list:
        return sorted(self._store.keys())

    def load(self, name):
        return self._store.get(name)

    def save(self, name, params, description: str = "") -> str:
        existing = self._store.get(name)
        if existing:
            meta = dict(existing.get("meta") or {})
            if description:
                meta["description"] = description
            record = {"version": 1, "name": name, "meta": meta,
                      "params": dict(params)}
        else:
            record = {"version": 1, "name": name,
                      "meta": {"description": description}, "params": dict(params)}
        self._store[name] = record
        return name

    def rename(self, old, new):
        if old in self._store:
            rec = self._store.pop(old)
            rec["name"] = new
            self._store[new] = rec

    def delete(self, name):
        self._store.pop(name, None)

    def exists(self, name) -> bool:
        return name in self._store


class FakeController(QObject):
    """测试用假 controller：记录调用并维护内存态（新预设接口签名）。"""

    stateChanged = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.state: dict = {"preset_name": "", "bitrate": "", "vcodec": "",
                            "device": "d1", "ip": "", "connMode": ""}
        self.presets = FakePresets()
        self.save_calls: list[tuple] = []
        self.load_calls: list[str] = []
        self.rename_calls: list[tuple] = []
        self.delete_calls: list[str] = []

    def save_preset(self, name: str, include_keys=None, description: str = "") -> None:
        self.save_calls.append((name, list(include_keys) if include_keys else None, description))
        params = {k: self.state[k] for k in (include_keys or []) if k in self.state}
        self.presets.save(name, params, description)

    def update_preset(self, name: str, include_keys, description: str = "", from_current: bool = False) -> None:
        self.save_preset(name, include_keys, description)

    def load_preset(self, name: str) -> None:
        self.load_calls.append(name)
        data = self.presets.load(name)
        if data is not None:
            for k, v in data.get("params", {}).items():
                self.state[k] = v
            self.state["preset_name"] = name
            self.stateChanged.emit(self.state)

    def rename_preset(self, old: str, new: str) -> None:
        self.rename_calls.append((old, new))
        self.presets.rename(old, new)
        if self.state.get("preset_name") == old:
            self.state["preset_name"] = new

    def delete_preset(self, name: str) -> None:
        self.delete_calls.append(name)
        self.presets.delete(name)
        if self.state.get("preset_name") == name:
            self.state["preset_name"] = ""
            self.stateChanged.emit(self.state)


# ---------------- 下拉选择 ----------------
def test_select_emits_presetChosen_and_loads():
    fake = FakeController()
    panel = PresetPanel(fake)
    panel.presetChosen.connect(fake.load_preset)
    panel.set_presets(["a", "b"])
    panel.select_preset("b")
    assert fake.load_calls == ["b"]


def test_set_presets_keeps_blank_and_rebuilds():
    fake = FakeController()
    panel = PresetPanel(fake)
    panel.set_presets(["x", "y"])
    # 首项为空白占位，data 为空
    assert panel._combo.itemData(0) == ""
    assert panel._combo.itemText(1) == "x"
    assert panel._combo.itemData(1) == "x"


def test_set_current_no_emit_on_programmatic_select():
    fake = FakeController()
    panel = PresetPanel(fake)
    spy = []
    panel.presetChosen.connect(spy.append)
    panel.set_presets(["a", "b"])
    panel.set_current("a")  # 程序化定位不应发射 presetChosen
    assert spy == []


def test_set_current_clears_to_blank_on_empty():
    fake = FakeController()
    panel = PresetPanel(fake)
    panel.set_presets(["a", "b"])
    panel.select_preset("b")
    assert panel._combo.currentIndex() == 2
    panel.set_current("")  # 删除活动预设后
    assert panel._combo.currentIndex() == 0  # 回到空白项
    panel.set_current("a")
    assert panel._combo.currentIndex() == 1


def test_set_preset_selectable_toggles_combo():
    fake = FakeController()
    panel = PresetPanel(fake)
    panel.set_presets(["a", "b"])
    # 默认可选
    assert panel._combo.isEnabled()
    # 无线优化开启 -> 不可选（下拉禁用 + 提示）
    panel.set_preset_selectable(False)
    assert not panel._combo.isEnabled()
    assert panel._combo.toolTip() == "无线优化开启时预设不可用"
    # 关闭无线优化 -> 恢复可选
    panel.set_preset_selectable(True)
    assert panel._combo.isEnabled()
    assert panel._combo.toolTip() == ""


# ---------------- 管理对话框：设置 + 增删改 ----------------
def test_manage_save_new_uses_checked_keys():
    fake = FakeController()
    fake.state["bitrate"] = "8M"
    fake.state["vcodec"] = "h265"
    panel = PresetPanel(fake)
    dlg = PresetManageDialog(fake, panel)
    # 默认新建态（index 0），填写名称并只勾选 bitrate / vcodec
    dlg._name.setText("my")
    for k, cb in dlg._key_checks.items():
        cb.setChecked(k in ("bitrate", "vcodec"))
    dlg._on_save()
    assert fake.save_calls, "应调用 save_preset"
    name, include, _desc = fake.save_calls[0]
    assert name == "my"
    assert set(include) == {"bitrate", "vcodec"}
    # 磁盘记录仅含勾选字段
    assert fake.presets.load("my")["params"] == {"bitrate": "8M", "vcodec": "h265"}


def test_manage_save_as(monkeypatch):
    fake = FakeController()
    fake.state["bitrate"] = "8M"
    panel = PresetPanel(fake)
    dlg = PresetManageDialog(fake, panel)
    monkeypatch.setattr(
        QInputDialog, "getText",
        staticmethod(lambda *a, **k: ("copy_name", True)),
    )
    for k, cb in dlg._key_checks.items():
        cb.setChecked(k == "bitrate")
    dlg._on_save_as()
    assert fake.save_calls and fake.save_calls[-1][0] == "copy_name"
    assert fake.presets.load("copy_name")["params"] == {"bitrate": "8M"}


def test_manage_delete_clears_active(monkeypatch):
    fake = FakeController()
    fake.presets.save("a", {"bitrate": "8M"})
    fake.state["preset_name"] = "a"
    panel = PresetPanel(fake)
    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )
    dlg = PresetManageDialog(fake, panel)
    dlg._combo.setCurrentIndex(1)  # 选 "a"
    assert dlg._current_name == "a"
    dlg._on_delete()
    assert fake.delete_calls == ["a"]
    assert fake.state["preset_name"] == ""  # 活动预设清空


def test_manage_copy_uses_stored_params(monkeypatch):
    fake = FakeController()
    fake.presets.save("a", {"bitrate": "8M"})
    panel = PresetPanel(fake)
    monkeypatch.setattr(
        QInputDialog, "getText",
        staticmethod(lambda *a, **k: ("copy_a", True)),
    )
    dlg = PresetManageDialog(fake, panel)
    dlg._combo.setCurrentIndex(1)  # 选 "a"
    dlg._on_copy()
    # 复制走 controller.presets，不触发 load_preset
    assert fake.presets.load("copy_a")["params"] == {"bitrate": "8M"}
    assert fake.load_calls == []


def test_manage_rename(monkeypatch):
    fake = FakeController()
    fake.presets.save("a", {"bitrate": "8M"})
    panel = PresetPanel(fake)
    monkeypatch.setattr(
        QInputDialog, "getText",
        staticmethod(lambda *a, **k: ("renamed", True)),
    )
    dlg = PresetManageDialog(fake, panel)
    dlg._combo.setCurrentIndex(1)  # 选 "a"
    dlg._on_rename()
    assert fake.rename_calls == [("a", "renamed")]
    assert "renamed" in fake.presets.list()
    assert "a" not in fake.presets.list()


def test_manage_save_new_existing_name_prompts_overwrite(monkeypatch):
    """新建同名预设应弹覆盖确认：No 不保存，Yes 才保存（修复静默覆盖）。"""
    fake = FakeController()
    fake.presets.save("a", {"bitrate": "8M"})  # 已存在
    panel = PresetPanel(fake)
    dlg = PresetManageDialog(fake, panel)
    dlg._combo.setCurrentIndex(0)              # 新建态
    dlg._name.setText("a")                      # 同名
    for k, cb in dlg._key_checks.items():
        cb.setChecked(k == "bitrate")

    # No -> 不保存
    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.No),
    )
    dlg._on_save()
    assert fake.save_calls == [], "覆盖确认选 No 不应保存"

    # Yes -> 保存
    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )
    dlg._on_save()
    assert fake.save_calls, "覆盖确认选 Yes 应调用 save_preset"
    assert fake.save_calls[-1][0] == "a"


def test_manage_new_default_unchecks_env_keys():
    """新建预设默认：配置参数勾选、环境/设备相关字段不勾、分组主控三态正确。"""
    from core.presets import PRESETTABLE_ENV_KEYS, default_include_keys

    fake = FakeController()
    panel = PresetPanel(fake)
    dlg = PresetManageDialog(fake, panel)  # 默认进入「＋ 新建预设」

    # 配置参数默认勾选
    for k in default_include_keys():
        assert dlg._key_checks[k].isChecked(), f"配置键 {k} 应默认勾选"
    # 环境/设备相关字段默认不勾
    for k in PRESETTABLE_ENV_KEYS:
        assert not dlg._key_checks[k].isChecked(), f"环境键 {k} 应默认不勾"

    # 分组主控三态：画质（全配置）Checked，窗口（含环境键）PartiallyChecked，
    # 副屏（displayId 唯一且为环境键）Unchecked
    assert dlg._group_masters["画质"].checkState() == Qt.CheckState.Checked
    assert dlg._group_masters["窗口"].checkState() == Qt.CheckState.PartiallyChecked
    assert dlg._group_masters["副屏"].checkState() == Qt.CheckState.Unchecked


def test_manage_edit_existing_restores_saved_keys():
    """编辑既有预设：按已存 params 还原勾选，不受默认分层影响。"""
    fake = FakeController()
    # 该预设显式存了 displayId（环境键）+ bitrate（配置键）
    fake.presets.save("a", {"bitrate": "8M", "displayId": "1"})
    panel = PresetPanel(fake)
    dlg = PresetManageDialog(fake, panel)
    dlg._combo.setCurrentIndex(1)  # 选 "a"
    assert dlg._current_name == "a"
    assert dlg._key_checks["bitrate"].isChecked()
    assert dlg._key_checks["displayId"].isChecked()   # 已存的环境键应还原为勾
    assert not dlg._key_checks["vcodec"].isChecked()  # 未存的配置键不勾
