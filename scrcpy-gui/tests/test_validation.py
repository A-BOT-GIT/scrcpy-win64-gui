"""T6 测试：内联校验控件（IP / crop / 数值范围）。"""

from ui.widgets import (
    ValidatedLineEdit,
    ValidatedSpinBox,
    make_crop_field,
    make_int_range_field,
    make_ip_field,
)


def test_ip_valid():
    _, f = make_ip_field("IP", "ip")
    for good in ["192.168.1.10", "10.0.0.1", "255.255.255.255", "0.0.0.0"]:
        f.setText(good)
        assert f.is_valid(), f"应合法: {good}"
        assert not f._error_label.isVisible()


def test_ip_invalid():
    _, f = make_ip_field("IP", "ip")
    for bad in ["999.1.1.1", "1.2.3", "abc", "1.2.3.256"]:
        f.setText(bad)
        assert not f.is_valid(), f"应非法: {bad}"
        assert f._error_label.isVisible()
        assert f._error_label.text()


def test_ip_empty_allowed():
    _, f = make_ip_field("IP", "ip")
    f.setText("")
    assert f.is_valid()
    assert not f._error_label.isVisible()


def test_crop_valid():
    _, f = make_crop_field("crop", "crop")
    for good in ["100:200:10:20", "1920:1080:0:0"]:
        f.setText(good)
        assert f.is_valid(), f"应合法: {good}"
        assert not f._error_label.isVisible()


def test_crop_invalid():
    _, f = make_crop_field("crop", "crop")
    for bad in ["1:2:3", "0:10:0:0", "abc"]:
        f.setText(bad)
        assert not f.is_valid(), f"应非法: {bad}"
        assert f._error_label.isVisible()
        assert f._error_label.text()


def test_crop_empty_allowed():
    _, f = make_crop_field("crop", "crop")
    f.setText("")
    assert f.is_valid()


def test_int_range_valid():
    _, sb = make_int_range_field("port", "port", minimum=1, maximum=65535, default=5555)
    for v in (1, 5555, 65535):
        sb.setValue(v)
        assert sb.is_valid(), f"应合法: {v}"
        assert not sb._error_label.isVisible()


def test_int_range_invalid_via_custom():
    _, sb = make_int_range_field("n", "n", minimum=0, maximum=100)
    sb.set_validator(lambda v: (v % 2 == 0, "需偶数"))
    sb.setValue(3)
    assert not sb.is_valid()
    assert sb._error_label.isVisible()
    assert sb._error_label.text()
    sb.setValue(4)
    assert sb.is_valid()
    assert not sb._error_label.isVisible()


def test_validated_widgets_have_is_valid():
    assert hasattr(ValidatedLineEdit, "is_valid")
    assert hasattr(ValidatedSpinBox, "is_valid")
