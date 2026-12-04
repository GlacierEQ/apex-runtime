from __future__ import annotations

import time
from collections.abc import Sequence

from apex_runtime.systems.supervisor import (
    POSIXProcessSupervisor,
    ProcessState,
    SupervisedService,
)


def _wait_for_state(
    supervisor: POSIXProcessSupervisor,
    name: str,
    expected_states: Sequence[ProcessState],
    timeout_seconds: float = 3.0,
) -> ProcessState:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        current = supervisor.poll_service(name)
        if current in expected_states:
            return current
        time.sleep(0.02)
    return supervisor.poll_service(name)


def test_supervisor_normal_process_lifecycle() -> None:
    supervisor = POSIXProcessSupervisor()
    service = SupervisedService(
        name="quick-exit-success",
        command=["/bin/true"],
        auto_restart=False,
    )
    supervisor.register_service(service)
    assert supervisor.start_service("quick-exit-success") is True

    final_state = _wait_for_state(
        supervisor, "quick-exit-success", [ProcessState.TERMINATED]
    )
    assert final_state == ProcessState.TERMINATED
    assert service.last_exit_code == 0
    assert len(service.events) >= 2


def test_supervisor_auto_restart_backoff() -> None:
    supervisor = POSIXProcessSupervisor()
    service = SupervisedService(
        name="crashing-worker",
        command=["/bin/sh", "-c", "exit 42"],
        auto_restart=True,
        max_restarts=2,
        backoff_base_seconds=0.1,
    )
    supervisor.register_service(service)
    assert supervisor.start_service("crashing-worker") is True

    backoff_state = _wait_for_state(
        supervisor, "crashing-worker", [ProcessState.BACKOFF]
    )
    assert backoff_state == ProcessState.BACKOFF
    assert service.restarts_count == 1
    assert service.last_exit_code == 42

    supervisor.shutdown_all()


def test_supervisor_max_restarts_exhaustion() -> None:
    supervisor = POSIXProcessSupervisor()
    service = SupervisedService(
        name="fatal-crash",
        command=["/bin/sh", "-c", "exit 99"],
        auto_restart=True,
        max_restarts=1,
        backoff_base_seconds=0.05,
    )
    supervisor.register_service(service)
    supervisor.start_service("fatal-crash")

    final_state = _wait_for_state(
        supervisor, "fatal-crash", [ProcessState.FAILED], timeout_seconds=3.0
    )
    assert final_state == ProcessState.FAILED
    assert service.restarts_count >= 1


def test_supervisor_stop_and_shutdown() -> None:
    supervisor = POSIXProcessSupervisor()
    service = SupervisedService(
        name="sleep-worker",
        command=["/bin/sleep", "10"],
        auto_restart=False,
    )
    supervisor.register_service(service)
    assert supervisor.start_service("sleep-worker") is True

    state = supervisor.poll_service("sleep-worker")
    assert state == ProcessState.RUNNING
    assert service.pid is not None

    stopped = supervisor.stop_service("sleep-worker")
    assert stopped is True
    assert supervisor.poll_service("sleep-worker") == ProcessState.TERMINATED
    assert service.pid is None


def test_supervisor_invalid_binary_fails_closed() -> None:
    supervisor = POSIXProcessSupervisor()
    service = SupervisedService(
        name="nonexistent-binary",
        command=["/usr/bin/nonexistent_command_123456789"],
        auto_restart=False,
    )
    supervisor.register_service(service)
    spawned = supervisor.start_service("nonexistent-binary")
    assert spawned is False
    assert supervisor.poll_service("nonexistent-binary") == ProcessState.FAILED
