"""最小示例测试：验证配置、装配、调用与事件。"""

from __future__ import annotations

from assembly import assemble

import mmcb_core


def test_minimal_service_and_event() -> None:
    assemble()
    sink = mmcb_core.MemoryAuditSink()
    mmcb_core.configure("contracts", audit_sink=sink)
    from contracts import greeting

    received: list[str] = []
    greeting.greeted.subscribe(received.append)
    assert greeting.greet("Aris") == "你好，Aris！"
    greeting.greeted.emit("Aris")
    assert received == ["Aris"]
    assert "greeting.greet" in {info.path for info in mmcb_core.services()}
    assert [entry.path for entry in sink.recent()] == ["greeting.greeted", "greeting.greet"]
