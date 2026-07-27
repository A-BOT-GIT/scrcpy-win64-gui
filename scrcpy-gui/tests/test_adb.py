"""adb 模块单元测试：IP 解析与 serial 拼参。

通过 mock 底层 subprocess.run 验证真实拼参与解析逻辑，
不依赖真实 adb / 设备。运行：python -m unittest tests.test_adb -v
"""
import os
import subprocess
import sys
import unittest
from unittest.mock import MagicMock, patch

# 将 scrcpy-gui 加入导入路径，使 `import core.adb` 可用
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import core.adb as adb


def _make_completed(stdout="", stderr="", returncode=0):
    """构造一个与 subprocess.run 返回结构兼容的 CompletedProcess。"""
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


class TestGetDeviceIp(unittest.TestCase):
    def test_get_device_ip_from_route(self):
        """优先路径：解析 `ip route get 0.0.0.0` 的 src IP。"""
        route_out = "0.0.0.0 via 192.168.1.1 dev wlan0 src 192.168.1.20 uid 1000\n"
        with patch.object(adb.subprocess, "run", return_value=_make_completed(stdout=route_out)):
            ip, err = adb.get_device_ip("abc")
        self.assertEqual(ip, "192.168.1.20")
        self.assertEqual(err, "")

    def test_get_device_ip_fallback_wlan0(self):
        """回退路径：route 失败时用 `ip -o -4 addr show wlan0` 的 inet IP。"""
        route_out = ""  # route 调用失败（空输出 / 非零返回）
        wlan_out = "3: wlan0    inet 192.168.1.21/24 brd 192.168.1.255 scope global wlan0\n"

        def side_effect(args, **kwargs):
            if "route" in args:
                return _make_completed(stdout=route_out, returncode=1)
            return _make_completed(stdout=wlan_out, returncode=0)

        with patch.object(adb.subprocess, "run", side_effect=side_effect):
            ip, err = adb.get_device_ip("abc")
        self.assertEqual(ip, "192.168.1.21")
        self.assertEqual(err, "")

    def test_get_device_ip_fail(self):
        """两条路径都拿不到 IP：返回空 IP 且 err 非空。"""
        with patch.object(adb.subprocess, "run", return_value=_make_completed(stdout="", returncode=1)):
            ip, err = adb.get_device_ip("abc")
        self.assertEqual(ip, "")
        self.assertTrue(err)

    def test_get_device_ip_empty_serial(self):
        """serial 为空时直接返回非空 err，且不调用底层 adb。"""
        ip, err = adb.get_device_ip("")
        self.assertEqual(ip, "")
        self.assertTrue(err)
        self.assertIn("serial", err)

    def test_get_device_ip_multiline_route(self):
        """route 输出有多行时，取含 src 那行的 IP（忽略无 src 的首行）。"""
        route_out = (
            "unreachable 0.0.0.0 dev wlan0\n"
            "0.0.0.0 via 192.168.1.1 dev wlan0 src 192.168.1.20 uid 1000\n"
        )
        with patch.object(adb.subprocess, "run", return_value=_make_completed(stdout=route_out)):
            ip, err = adb.get_device_ip("abc")
        self.assertEqual(ip, "192.168.1.20")
        self.assertEqual(err, "")


class TestGetDeviceIpLoopback(unittest.TestCase):
    """针对真实 bug 的回归用例：回环地址 127.0.0.1 / 0.0.0.0 不得被误判为 WiFi IP。

    真机实测（三星 SM-G9860, serial=R5CN30JRJYL）：
      - ``ip route get 0.0.0.0`` -> ``local 0.0.0.0 dev lo src 127.0.0.1``（回环，错误源）
      - ``ip -o -4 addr show wlan0`` -> ``9: wlan0 inet 192.168.1.27/24 ...``（真实 WiFi IP）
    """

    def test_wlan0_preferred(self):
        """主路径：wlan0 接口地址优先返回，返回真实 WiFi IP。"""
        wlan_out = "9: wlan0    inet 192.168.1.27/24 brd 192.168.1.255 scope global wlan0\n"
        with patch.object(adb, "_run", return_value=(0, wlan_out, "")):
            ip, err = adb.get_device_ip("R5CN30JRJYL")
        self.assertEqual(ip, "192.168.1.27")
        self.assertEqual(err, "")

    def test_excludes_loopback_when_wlan0_ok(self):
        """route 给出回环、wlan0 给出真实 IP 时，不返回 127.0.0.1。"""
        wlan_out = "9: wlan0    inet 192.168.1.27/24 brd 192.168.1.255 scope global wlan0\n"

        def fake_run(args, **kwargs):
            if "addr" in args:
                return 0, wlan_out, ""
            if "route" in args:
                # Android ip route get 0.0.0.0 的回环本地路由怪象
                return 0, "local 0.0.0.0 dev lo src 127.0.0.1 uid 2000\n", ""
            return 1, "", "unexpected"

        with patch.object(adb, "_run", side_effect=fake_run):
            ip, err = adb.get_device_ip("R5CN30JRJYL")
        self.assertEqual(ip, "192.168.1.27")
        self.assertEqual(err, "")

    def test_route_wlan0_src_used_when_wlan0_fails(self):
        """辅路径：wlan0 接口命令失败时，采用 ip -o route 中 wlan0 链路的 src IP。"""
        route_out = "192.168.1.0/24 dev wlan0 proto kernel scope link src 192.168.1.27\n"

        def fake_run(args, **kwargs):
            if "addr" in args:
                return 1, "", "no wlan0"
            if "route" in args:
                return 0, route_out, ""
            return 1, "", "unexpected"

        with patch.object(adb, "_run", side_effect=fake_run):
            ip, err = adb.get_device_ip("abc")
        self.assertEqual(ip, "192.168.1.27")
        self.assertEqual(err, "")

    def test_rejects_loopback_only(self):
        """兜底路径：当仅有回环 src 时，不应返回 127.0.0.1，而应失败。"""
        route_out = "local 0.0.0.0 dev lo src 127.0.0.1 uid 2000\n"

        def fake_run(args, **kwargs):
            if "addr" in args:
                return 1, "", "no wlan0"
            if "route" in args:
                return 0, route_out, ""
            return 1, "", "unexpected"

        with patch.object(adb, "_run", side_effect=fake_run):
            ip, err = adb.get_device_ip("abc")
        self.assertEqual(ip, "")
        self.assertTrue(err)


class TestTcpipSerial(unittest.TestCase):
    def test_tcpip_uses_serial(self):
        """带 serial 时，底层调用参数必须含 -s <serial> tcpip <port>。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.tcpip(5555, "abc")
        args = mock_run.call_args[0][0]
        self.assertIn("-s", args)
        self.assertIn("abc", args)
        self.assertIn("tcpip", args)
        self.assertIn("5555", args)

    def test_tcpip_no_serial(self):
        """不带 serial 时，底层调用参数不得含 -s。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.tcpip(5555)
        args = mock_run.call_args[0][0]
        self.assertNotIn("-s", args)


class TestConnectSerial(unittest.TestCase):
    def test_connect_uses_serial(self):
        """带 serial 时，底层调用参数必须含 -s <serial> connect <ip>:<port>。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.connect("192.168.1.20", 5555, "abc")
        args = mock_run.call_args[0][0]
        self.assertIn("-s", args)
        self.assertIn("abc", args)
        self.assertIn("connect", args)
        self.assertIn("192.168.1.20:5555", args)

    def test_connect_no_serial(self):
        """不带 serial 时，底层调用参数不得含 -s，且连接串为 <ip>:<port>。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.connect("192.168.1.20")
        args = mock_run.call_args[0][0]
        self.assertNotIn("-s", args)
        self.assertIn("connect", args)
        self.assertIn("192.168.1.20:5555", args)

    def test_connect_non_default_port(self):
        """非默认端口应拼进连接串 <ip>:<port>。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.connect("192.168.1.20", 8888)
        args = mock_run.call_args[0][0]
        self.assertIn("192.168.1.20:8888", args)


class TestUsbSerial(unittest.TestCase):
    def test_usb_uses_serial(self):
        """带 serial 时，底层调用参数必须含 -s <serial> usb。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.usb("abc")
        args = mock_run.call_args[0][0]
        self.assertIn("-s", args)
        self.assertIn("abc", args)
        self.assertIn("usb", args)

    def test_usb_no_serial(self):
        """不带 serial 时，底层调用参数不得含 -s。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.usb()
        args = mock_run.call_args[0][0]
        self.assertNotIn("-s", args)
        self.assertIn("usb", args)


class TestNoConsoleWindow(unittest.TestCase):
    def test_run_passes_create_no_window_on_win32(self):
        """windowed 打包后父进程无控制台；adb 子进程必须 CREATE_NO_WINDOW，
        否则 Windows 会为每个 adb.exe 分配新黑框，轮询时表现为“一直闪”。"""
        mock_run = MagicMock(return_value=_make_completed())
        with patch.object(adb.subprocess, "run", mock_run):
            adb.list_devices()
        kwargs = mock_run.call_args[1]
        if sys.platform == "win32":
            self.assertIn("creationflags", kwargs)
            self.assertEqual(
                kwargs["creationflags"], subprocess.CREATE_NO_WINDOW
            )
        # 无论平台，cmd 必须以 adb 路径开头、且仍是捕获输出的形式
        self.assertTrue(kwargs.get("capture_output"))


if __name__ == "__main__":
    unittest.main()
