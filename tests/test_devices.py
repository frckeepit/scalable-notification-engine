"""Tests for device registry."""

from notification_engine.models import Platform


def test_register_device(device_registry):
    device = device_registry.register("u1", "tok1", Platform.IOS, "1.0.0")
    assert device.user_id == "u1"
    assert device.platform == Platform.IOS


def test_fan_out_all_platforms(device_registry):
    device_registry.register("u1", "ios1", Platform.IOS)
    device_registry.register("u1", "and1", Platform.ANDROID)
    devices = device_registry.fan_out("u1")
    assert len(devices) == 2


def test_fan_out_specific_platform(device_registry):
    device_registry.register("u1", "ios1", Platform.IOS)
    device_registry.register("u1", "and1", Platform.ANDROID)
    devices = device_registry.fan_out("u1", Platform.IOS)
    assert len(devices) == 1
    assert devices[0].platform == Platform.IOS


def test_deactivate_removes_from_fan_out(device_registry):
    device_registry.register("u1", "tok1", Platform.IOS)
    device_registry.deactivate("tok1")
    devices = device_registry.fan_out("u1")
    assert len(devices) == 0


def test_fan_out_no_devices(device_registry):
    devices = device_registry.fan_out("nonexistent_user")
    assert len(devices) == 0
