"""Unit tests for process tree aggregation, guards, and safe termination."""

from __future__ import annotations

import unittest

import psutil

from backend.process_tree import (
    ProcMeta,
    build_process_tree,
    is_protected_process,
    terminate_process,
    terminate_tree,
)


class _FakeProc:
    def __init__(
        self,
        pid: int,
        name: str,
        children: list[_FakeProc] | None = None,
        calls: list[tuple[str, int]] | None = None,
        deny_on_kill: bool = False,
        deny_on_init: bool = False,
    ) -> None:
        if deny_on_init:
            raise psutil.AccessDenied(pid)
        self.pid = pid
        self._name = name
        self._children = children or []
        self._calls = calls if calls is not None else []
        self._deny_on_kill = deny_on_kill

    def name(self) -> str:
        return self._name

    def children(self, recursive: bool = False) -> list[_FakeProc]:
        if not recursive:
            return list(self._children)
        out: list[_FakeProc] = []
        for c in self._children:
            out.append(c)
            out.extend(c.children(recursive=True))
        return out

    def terminate(self) -> None:
        self._calls.append(("terminate", self.pid))
        if self._deny_on_kill:
            raise psutil.AccessDenied(self.pid)

    def kill(self) -> None:
        self._calls.append(("kill", self.pid))
        if self._deny_on_kill:
            raise psutil.AccessDenied(self.pid)

    def wait(self, timeout: float | None = None) -> int:
        return 0


class ProcessTreeTests(unittest.TestCase):
    def test_groups_same_app_parent_and_avoids_double_counting(self) -> None:
        meta = {
            100: ProcMeta(100, 10, "explorer.exe", r"C:\Windows\explorer.exe", create_time=10.0),
            200: ProcMeta(200, 100, "ollama.exe", r"C:\Apps\Ollama\ollama.exe", create_time=20.0),
            201: ProcMeta(
                201, 200, "ollama_llama_server.exe", r"C:\Apps\Ollama\lib\ollama_llama_server.exe", create_time=25.0
            ),
            202: ProcMeta(
                202, 200, "vision_worker.exe", r"C:\Apps\Ollama\vision_worker.exe", create_time=26.0
            ),
            300: ProcMeta(300, 100, "chrome.exe", r"C:\Apps\Chrome\chrome.exe", create_time=30.0),
            301: ProcMeta(301, 300, "chrome.exe", r"C:\Apps\Chrome\chrome.exe", create_time=31.0),
        }
        gpu = {
            201: {"dedicated_mib": 5000.0, "shared_mib": 100.0, "gpu_util": 20.0, "api_type": "CUDA", "engines": {}},
            202: {"dedicated_mib": 500.0, "shared_mib": 50.0, "gpu_util": 2.0, "api_type": "CUDA", "engines": {}},
            300: {"dedicated_mib": 200.0, "shared_mib": 40.0, "gpu_util": 1.0, "api_type": "3D", "engines": {"3D": 1.0}},
            301: {"dedicated_mib": 800.0, "shared_mib": 120.0, "gpu_util": 5.0, "api_type": "3D", "engines": {"3D": 5.0}},
        }

        roots = build_process_tree(gpu, proc_provider=lambda pid: meta.get(pid), self_pid=9999)
        self.assertEqual([r["name"] for r in roots], ["ollama.exe", "chrome.exe"])

        ollama = roots[0]
        self.assertEqual(ollama["self_dedicated_mib"], 0.0)
        self.assertEqual(ollama["tree_dedicated_mib"], 5500.0)
        self.assertEqual(ollama["descendant_count"], 2)
        self.assertEqual(ollama["api_type"], "CUDA")

        chrome = roots[1]
        self.assertEqual(chrome["self_dedicated_mib"], 200.0)
        self.assertEqual(chrome["tree_dedicated_mib"], 1000.0)
        self.assertEqual(chrome["descendant_count"], 1)

    def test_pid_reuse_guard_does_not_reparent_under_newer_process(self) -> None:
        meta = {
            500: ProcMeta(500, 1, "weird_new.exe", r"C:\Apps\A\weird_new.exe", create_time=999.0),
            501: ProcMeta(501, 500, "weird_child.exe", r"C:\Apps\A\weird_child.exe", create_time=100.0),
        }
        gpu = {
            501: {"dedicated_mib": 300.0, "shared_mib": 0.0, "gpu_util": 0.0, "api_type": "3D", "engines": {}},
        }
        roots = build_process_tree(gpu, proc_provider=lambda pid: meta.get(pid), self_pid=9999)
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0]["pid"], 501)

    def test_protected_processes_cannot_be_terminated(self) -> None:
        self.assertTrue(is_protected_process(1460, "dwm.exe", self_pid=9999))
        self.assertTrue(is_protected_process(9999, "python.exe", self_pid=9999))
        self.assertFalse(is_protected_process(1234, "ollama.exe", self_pid=9999))

        calls: list[tuple[str, int]] = []
        procs = {1460: _FakeProc(1460, "dwm.exe", calls=calls)}
        res = terminate_process(1460, self_pid=9999, process_factory=lambda pid: procs[pid])
        self.assertFalse(res["ok"])
        self.assertEqual(calls, [])

    def test_terminate_tree_kills_bottom_up(self) -> None:
        calls: list[tuple[str, int]] = []
        leaf = _FakeProc(3003, "worker.exe", calls=calls)
        mid = _FakeProc(3002, "runner.exe", children=[leaf], calls=calls)
        root = _FakeProc(3001, "ollama.exe", children=[mid], calls=calls)
        mapping = {3001: root, 3002: mid, 3003: leaf}

        res = terminate_tree(
            3001,
            force=False,
            estimated_vram_mib=4096.0,
            self_pid=9999,
            process_factory=lambda pid: mapping[pid],
        )
        self.assertTrue(res["ok"])
        self.assertEqual(calls, [("terminate", 3003), ("terminate", 3002), ("terminate", 3001)])
        self.assertEqual(res["closed_pids"], [3003, 3002, 3001])
        self.assertEqual(res["freed_estimated_mib"], 4096.0)

    def test_terminate_handles_access_denied_explicitly(self) -> None:
        procs = {4001: _FakeProc(4001, "elevated.exe", deny_on_kill=True)}
        res = terminate_process(4001, self_pid=9999, process_factory=lambda pid: procs[pid])
        self.assertFalse(res["ok"])
        self.assertTrue(res["access_denied"])
        self.assertEqual(res["failed"][0]["pid"], 4001)


if __name__ == "__main__":
    unittest.main()
