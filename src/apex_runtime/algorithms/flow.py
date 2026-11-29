from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass
class FlowEdge:
    source: int
    target: int
    capacity: float
    flow: float = 0.0
    residual_index: int = -1


@dataclass(frozen=True)
class MaxFlowResult:
    max_flow_value: float
    source_partition: list[int]
    sink_partition: list[int]


class DinicMaxFlow:
    def __init__(self, node_count: int) -> None:
        self.node_count = node_count
        self.adjacency: list[list[FlowEdge]] = [[] for _ in range(node_count)]
        self.levels: list[int] = [-1] * node_count
        self.work_pointers: list[int] = [0] * node_count

    def add_edge(self, source: int, target: int, capacity: float) -> None:
        forward_edge = FlowEdge(source, target, capacity, 0.0)
        backward_edge = FlowEdge(target, source, 0.0, 0.0)

        forward_edge.residual_index = len(self.adjacency[target])
        backward_edge.residual_index = len(self.adjacency[source])

        self.adjacency[source].append(forward_edge)
        self.adjacency[target].append(backward_edge)

    def _bfs(self, source: int, sink: int) -> bool:
        self.levels = [-1] * self.node_count
        self.levels[source] = 0
        queue = deque([source])

        while queue:
            curr = queue.popleft()
            for edge in self.adjacency[curr]:
                if edge.capacity - edge.flow > 1e-9 and self.levels[edge.target] == -1:
                    self.levels[edge.target] = self.levels[curr] + 1
                    queue.append(edge.target)

        return self.levels[sink] != -1

    def _dfs(self, curr: int, sink: int, pushed_flow: float) -> float:
        if curr == sink or pushed_flow < 1e-9:
            return pushed_flow

        while self.work_pointers[curr] < len(self.adjacency[curr]):
            edge = self.adjacency[curr][self.work_pointers[curr]]
            if (
                self.levels[edge.target] == self.levels[curr] + 1
                and edge.capacity - edge.flow > 1e-9
            ):
                tr = self._dfs(
                    edge.target, sink, min(pushed_flow, edge.capacity - edge.flow)
                )
                if tr > 1e-9:
                    edge.flow += tr
                    residual = self.adjacency[edge.target][edge.residual_index]
                    residual.flow -= tr
                    return tr
            self.work_pointers[curr] += 1

        return 0.0

    def compute_max_flow(self, source: int, sink: int) -> MaxFlowResult:
        total_flow = 0.0
        while self._bfs(source, sink):
            self.work_pointers = [0] * self.node_count
            while True:
                pushed = self._dfs(source, sink, float("inf"))
                if pushed <= 1e-9:
                    break
                total_flow += pushed

        visited = [False] * self.node_count
        queue = deque([source])
        visited[source] = True
        while queue:
            u = queue.popleft()
            for edge in self.adjacency[u]:
                if edge.capacity - edge.flow > 1e-9 and not visited[edge.target]:
                    visited[edge.target] = True
                    queue.append(edge.target)

        source_part = [i for i, v in enumerate(visited) if v]
        sink_part = [i for i, v in enumerate(visited) if not v]

        return MaxFlowResult(
            max_flow_value=total_flow,
            source_partition=source_part,
            sink_partition=sink_part,
        )
