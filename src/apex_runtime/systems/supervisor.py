from __future__ import annotations

import os
import signal
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum


class ProcessState(Enum):
    STOPPED = "STOPPED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    BACKOFF = "BACKOFF"
    TERMINATED = "TERMINATED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class ProcessEvent:
    timestamp: float
    event_type: str
    pid: int | None
    exit_code: int | None
    detail: str


@dataclass
class SupervisedService:
    name: str
    command: Sequence[str]
    cwd: str | None = None
    env: dict[str, str] | None = None
    auto_restart: bool = True
    max_restarts: int = 5
    backoff_base_seconds: float = 0.2
    backoff_max_seconds: float = 10.0
    state: ProcessState = ProcessState.STOPPED
    pid: int | None = None
    restarts_count: int = 0
    last_exit_code: int | None = None
    last_started_at: float | None = None
    next_restart_at: float = 0.0
    process_handle: subprocess.Popen[bytes] | None = None
    events: list[ProcessEvent] = field(default_factory=list)


class POSIXProcessSupervisor:
    def __init__(self) -> None:
        self._services: dict[str, SupervisedService] = {}

    def register_service(self, service: SupervisedService) -> None:
        self._services[service.name] = service

    def get_service(self, name: str) -> SupervisedService | None:
        return self._services.get(name)

    def list_services(self) -> list[str]:
        return list(self._services.keys())

    def start_service(self, name: str) -> bool:
        service = self._services.get(name)
        if service is None:
            return False
        if service.state in (ProcessState.RUNNING, ProcessState.STARTING):
            return True
        return self._spawn(service)

    def _spawn(self, service: SupervisedService) -> bool:
        service.state = ProcessState.STARTING
        try:
            merged_env = os.environ.copy()
            if service.env is not None:
                merged_env.update(service.env)

            process = subprocess.Popen(
                list(service.command),
                cwd=service.cwd,
                env=merged_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.PIPE,
            )
            service.process_handle = process
            service.pid = process.pid
            service.last_started_at = time.time()
            service.state = ProcessState.RUNNING
            service.events.append(
                ProcessEvent(
                    timestamp=service.last_started_at,
                    event_type="SPAWN_SUCCESS",
                    pid=service.pid,
                    exit_code=None,
                    detail=f"Spawned {service.name} with PID {service.pid}",
                )
            )
            return True
        except (OSError, ValueError) as spawn_err:
            service.state = ProcessState.FAILED
            service.events.append(
                ProcessEvent(
                    timestamp=time.time(),
                    event_type="SPAWN_FAILURE",
                    pid=None,
                    exit_code=None,
                    detail=str(spawn_err),
                )
            )
            return False

    def stop_service(
        self, name: str, sig: int = signal.SIGTERM, timeout_seconds: float = 2.0
    ) -> bool:
        service = self._services.get(name)
        if service is None or service.process_handle is None:
            return False

        proc = service.process_handle
        if proc.poll() is None:
            try:
                proc.send_signal(sig)
                proc.wait(timeout=timeout_seconds)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=1.0)
            except OSError:
                pass

        service.last_exit_code = proc.returncode
        service.state = ProcessState.TERMINATED
        service.pid = None
        service.process_handle = None
        service.events.append(
            ProcessEvent(
                timestamp=time.time(),
                event_type="STOPPED",
                pid=proc.pid,
                exit_code=service.last_exit_code,
                detail=f"Service {name} stopped by signal {sig}",
            )
        )
        return True

    def poll_service(self, name: str) -> ProcessState:
        service = self._services.get(name)
        if service is None:
            return ProcessState.FAILED

        if service.state == ProcessState.BACKOFF:
            if time.time() >= service.next_restart_at:
                self._spawn(service)
            return service.state

        if service.state != ProcessState.RUNNING or service.process_handle is None:
            return service.state

        ret = service.process_handle.poll()
        if ret is not None:
            self._handle_process_exit(service, ret)

        return service.state

    def _handle_process_exit(
        self, service: SupervisedService, return_code: int
    ) -> None:
        service.last_exit_code = return_code
        service.events.append(
            ProcessEvent(
                timestamp=time.time(),
                event_type="PROCESS_EXIT",
                pid=service.pid,
                exit_code=return_code,
                detail=f"Exited with code {return_code}",
            )
        )
        service.pid = None
        service.process_handle = None

        if return_code == 0 or not service.auto_restart:
            service.state = (
                ProcessState.TERMINATED if return_code == 0 else ProcessState.FAILED
            )
            return

        if service.restarts_count >= service.max_restarts:
            service.state = ProcessState.FAILED
            service.events.append(
                ProcessEvent(
                    timestamp=time.time(),
                    event_type="MAX_RESTARTS_EXCEEDED",
                    pid=None,
                    exit_code=return_code,
                    detail=f"Hit max restarts {service.max_restarts}",
                )
            )
            return

        service.restarts_count += 1
        service.state = ProcessState.BACKOFF
        delay = min(
            service.backoff_base_seconds * (2 ** (service.restarts_count - 1)),
            service.backoff_max_seconds,
        )
        service.next_restart_at = time.time() + delay

    def poll_all(self) -> dict[str, ProcessState]:
        return {name: self.poll_service(name) for name in self._services}

    def shutdown_all(self, sig: int = signal.SIGTERM) -> None:
        for name in list(self._services.keys()):
            self.stop_service(name, sig=sig)
