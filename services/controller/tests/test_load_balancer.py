import pytest
from elasticocr_controller.config import LoadBalancerConfig
from elasticocr_controller.load_balancer import HAProxyRuntime


class MemoryProxy(HAProxyRuntime):
    def __init__(self):
        super().__init__(
            LoadBalancerConfig(
                runtime_socket="/run/haproxy/admin.sock",
                backend="ocr_workers",
                slot_prefix="worker",
            )
        )
        self.commands = []
        self.sessions = 0
        self.queued = 0

    def _command(self, command):
        self.commands.append(command)
        if command == "show stat":
            return f"# pxname,svname,scur,qcur\nocr_workers,worker2,{self.sessions},{self.queued}\n"
        return ""


def test_enable_then_disable_and_wait_for_active_sessions():
    proxy = MemoryProxy()
    proxy.enable("worker2", "172.24.4.101")
    assert proxy.commands[:2] == [
        "set server ocr_workers/worker2 addr 172.24.4.101 port 8000",
        "enable server ocr_workers/worker2",
    ]
    proxy.sessions = 1
    proxy.drain("worker2")
    assert proxy.commands[-1] == "disable server ocr_workers/worker2"
    assert proxy.active_sessions("worker2") == 1
    proxy.queued = 1
    assert proxy.active_sessions("worker2") == 2
    proxy.queued = 0
    proxy.sessions = 0
    assert proxy.active_sessions("worker2") == 0


@pytest.mark.parametrize(
    "slot,address", [("worker4", "172.24.4.101"), ("worker1", "10.0.0.1; disable server")]
)
def test_reject_unconfigured_slot_or_command_injection(slot, address):
    proxy = MemoryProxy()
    with pytest.raises(ValueError):
        proxy.enable(slot, address)
    assert not proxy.commands
