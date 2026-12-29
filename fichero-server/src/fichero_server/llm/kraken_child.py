"""Kraken's page reads in a child process of their own (`recipes-run.memory.kraken-in-its-own-child`, #6861).

Kraken's models (torch, the line finder, the reader) used to live in the engine's process until the idle release, and a page
that ran away (the line vectoriser is unbounded on a noisy page, kraken issue #765) could not be stopped. Each page now runs
in a child the engine's seed forked (`db/embed_process.fork_from_seed`, as the search model's child is): its memory leaves
with it, and a page past `PAGE_TIMEOUT_SECONDS` is killed with its child, failing that page in words, never the engine.

A child reads one page at a time and keeps its models between pages; two pages at once use two children. The engine
imports no Kraken model. Without a seed (a test, a dev server started without `main`) or with
`FICHERO_KRAKEN_IN_PROCESS=1`, `in_use()` is False and the pages read in the engine as before.
"""
from __future__ import annotations

import copy
import logging
import multiprocessing
import os
import pickle
import threading
from typing import Any

logger = logging.getLogger(__name__)

#: How long one page may take in the child before the child is killed. The measured pages take 3 to 40 s (a 4-core Mac:
#: minutes); a page past this is a runaway.
PAGE_TIMEOUT_SECONDS = 600.0


#: The raw reads a page can ask of a child, by name (`kraken_runtime`'s functions).
PAGE_OPS = {"segment": "_segment_raw", "recognize": "_recognize_raw", "read_given": "_read_given_raw"}

#: Stands in `kraken_runtime._RESIDENT` for a model a child holds, so the memory guard, the embedder's release and the idle
#: release see it.
IN_A_CHILD = object()


class KrakenChildFailed(RuntimeError):
    """The page's child did not answer; the message is for the person."""


def in_use() -> bool:
    """Whether pages read in a child: the engine made a seed, and the in-process switch is off."""
    from fichero_server.db import embed_process

    return embed_process._SEED is not None and os.environ.get("FICHERO_KRAKEN_IN_PROCESS") != "1"


# --- the child ---------------------------------------------------------------------------------------------------------

def serve(conn: Any) -> None:
    """The child: read the pages the engine sends until its pipe closes or the engine is gone."""
    from fichero_server.db import embed_process

    engine_pid = os.getppid()
    embed_process._stop_lancedbs_loop()
    embed_process._let_go_of_the_engines_files(conn.fileno())
    from fichero_server.llm import kraken_runtime as runtime

    runtime._say_line_cap = lambda count: None  # the engine says it, from the page's result (`page_op`)
    try:
        while True:
            try:
                while not conn.poll(2.0):  # an idle child still notices that its engine was killed (it is re-parented)
                    if os.getppid() != engine_pid:
                        os._exit(0)
                name, args, threads, priority, lifted = conn.recv()
            except EOFError:
                break
            runtime._PAGE.clear()
            try:
                from fichero_server.core.compute_preferences import apply_to_this_thread

                apply_to_this_thread(priority, lift_to_utility=lifted)
                cap_torch_threads(threads)
                reply: tuple = ("done", getattr(runtime, PAGE_OPS[name])(*args), dict(runtime._PAGE.notes))
            except BaseException as exc:  # noqa: BLE001 -- the page fails; the child stays
                reply = ("raised", _sendable(exc))
            try:
                conn.send(reply)
            except Exception as exc:  # noqa: BLE001 -- a result that will not pickle fails this page in words
                conn.send(("raised", RuntimeError(f"the page's answer could not be sent: {type(exc).__name__}: {exc}")))
    finally:
        os._exit(0)


def _sendable(exc: BaseException) -> BaseException:
    """The exception itself when it survives a pipe, else its words. `pickle.dumps` proves its parts pickle; `copy.copy`
    rebuilds it from the same reduce tuple the engine's unpickling calls (`type(*args)` then its state), so one whose
    `__init__` will not take its own args is told by its text instead of failing inside the engine's `recv`."""
    try:
        pickle.dumps(exc)
        copy.copy(exc)
        return exc
    except Exception:  # noqa: BLE001 -- an exception that will not pickle is told by its text
        return RuntimeError(f"{type(exc).__name__}: {exc}")


# --- the engine's side -------------------------------------------------------------------------------------------------

class _Child:
    def __init__(self) -> None:
        from fichero_server.db import embed_process

        seeded = embed_process.fork_from_seed((__name__, "serve"), ())
        if seeded is not None:
            self.conn, self.process = seeded
        else:  # no seed (a test): the engine forks it
            context = multiprocessing.get_context("fork")
            self.conn, child = context.Pipe(duplex=True)
            self.process = context.Process(target=serve, args=(child,), daemon=True)
            self.process.start()
            child.close()

    def stop(self) -> None:
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001 -- the pipe was closed or broke; the process is ended below
            logger.warning("kraken child: closing the pipe failed", exc_info=True)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(5)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(5)


_IDLE: list[_Child] = []
_LOCK = threading.Lock()


def call(name: str, args: tuple, *, threads: int, priority: str, lifted: bool, keep: int) -> tuple[Any, dict[str, Any]]:
    """Read one page (`name`: a key of `kraken_runtime.PAGE_OPS`) in an idle child, or a new one; (its result, the stage
    times it noted). At most `keep` children stay idle after it. A child that is late, or dies, is ended and the page fails
    in words; a failure inside the page raises as it would have in the engine."""
    with _LOCK:
        child = _IDLE.pop() if _IDLE else None
    if child is None or not child.process.is_alive():
        child = _Child()
    try:
        child.conn.send((name, args, threads, priority, lifted))
        if not child.conn.poll(PAGE_TIMEOUT_SECONDS):
            child.stop()
            raise KrakenChildFailed(
                f"Kraken took more than {PAGE_TIMEOUT_SECONDS / 60:g} minutes on this page, so it was stopped. "
                "The next page reads normally.")
        reply = child.conn.recv()
    except (EOFError, OSError):
        child.stop()
        raise KrakenChildFailed("Kraken's process stopped while reading this page; the next page starts a new one.") from None
    if reply[0] == "raised":
        _give_back(child, keep)  # the child is fine: the page was not
        raise reply[1]
    _give_back(child, keep)
    return reply[1], reply[2]


def _give_back(child: _Child, keep: int) -> None:
    with _LOCK:
        _IDLE.append(child)
        surplus = [_IDLE.pop(0) for _ in range(max(0, len(_IDLE) - max(1, keep)))]
    for extra in surplus:
        extra.stop()


def close_all() -> None:
    """End every idle child: the models they hold leave with them."""
    with _LOCK:
        gone, _IDLE[:] = list(_IDLE), []
    for child in gone:
        child.stop()


def page_op(name: str, *args: Any) -> Any:
    """One raw read, here or in a child: the engine's thread waits for the child, and what the child loaded is recorded in
    `kraken_runtime._RESIDENT`. Called inside `kraken_runtime._kraken_call`, after it chose the threads and priority."""
    from fichero_server.llm import kraken_runtime as rt

    if not in_use():
        return getattr(rt, PAGE_OPS[name])(*args)
    priority, qos = str(rt._PAGE.get("priority", "balanced")), str(rt._PAGE.get("qos", ""))
    result, notes = call(name, args, threads=int(rt._PAGE.get("threads") or 1), priority=priority,
                         lifted=priority == "background" and qos == "utility", keep=rt._INFERENCE_LOCK.last_allowed or 1)
    rt._PAGE.update(**notes)
    for kind, key in rt._WANTED.get().items():
        if key is not None:
            rt._RESIDENT[kind] = (key, IN_A_CHILD)
    if name == "segment" and len(result["lines"]) >= rt.LINE_CAP_NEAR:
        rt._say_line_cap(len(result["lines"]))
    return result


def cap_torch_threads(threads: int) -> None:
    """Bound torch's pool for the pages this process reads (the engine's, or a child's)."""
    from fichero_server.llm import kraken_runtime as rt

    rt.quiet_coreml_warning()  # before the first load: the warning is said while torch/kraken import (#5846)
    try:
        import torch

        # Process-wide in torch: balanced never pegs the machine, fast may. Once per plan, not per page (#6229).
        with rt._THREADS_LOCK:
            if (rt._THREADS_SET_ON, rt._THREADS_NOW) != (torch, threads):
                torch.set_num_threads(threads)
                rt._THREADS_SET_ON, rt._THREADS_NOW = torch, threads
        try:
            torch.set_num_interop_threads(1)  # one page at a time: no inter-op parallelism to pay for
        except RuntimeError:
            pass  # torch allows it once, before any parallel work: a later call is already bound
        rt.quiet_coreml_warning()
    except (ImportError, RuntimeError):
        # Narrow on purpose: a throttle that crashes the work is worse than an unthrottled page.
        logger.warning("could not cap torch threads for kraken", exc_info=True)
