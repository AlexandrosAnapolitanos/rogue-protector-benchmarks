# sanic-org/sanic at `57d44f263fa84bd5cd6f77b5565825640d85b1e2`

<<<<< QUESTION 1 >>>>>

What are the inheritance relationships and dependencies between the AsyncioServer, WorkerManager, and server event trigger components for managing async resource cleanup during graceful shutdown?

<<<<< REFERENCE ANSWER 1 >>>>>

The Sanic async resource cleanup system during graceful shutdown uses composition rather than classical inheritance, with clear dependency relationships between three main components.

**AsyncioServer (sanic/server/async_server.py: lines 14-115)** wraps individual asyncio servers and exposes lifecycle methods: `before_start()`, `after_start()`, `before_stop()`, and `after_stop()` (lines 38-52). These methods delegate to `_server_event()` (lines 98-104), which calls `app._server_event()` to trigger the app's registered event handlers.

**WorkerManager (sanic/worker/manager.py: lines 30-529)** manages multiple Worker processes through composition, storing them in `transient` and `durable` dictionaries (lines 69-70). The `run()` method (lines 186-192) orchestrates the full lifecycle: `start()`, `monitor()`, `join()`, `terminate()`, and `cleanup()`. Graceful shutdown is handled by `shutdown()` (lines 385-390) which terminates live processes, and `shutdown_signal()` (lines 374-383) which responds to SIGINT/SIGTERM by sending termination messages and calling `shutdown()`.

**trigger_events (sanic/server/events.py: lines 11-35)** is the event execution mechanism that iterates through registered callbacks and runs them either synchronously or asynchronously via `loop.run_until_complete()` if the result is awaitable (lines 34-35).

**Shutdown orchestration** occurs in `_run_server_forever()` (sanic/server/runners.py: lines 176-192), which runs the event loop and in its `finally` block executes: `before_stop()` (line 184), optional `cleanup()` (lines 186-187), and `after_stop()` (line 189). The `_cleanup()` function defined in `_serve_http_1()` (lines 266-296) handles connection draining with timeout management, task completion, and forceful connection termination.

**Dependency flow**: WorkerManager spawns workers that call `serve()` → `_serve_http_1()` → creates AsyncioServer or runs `_run_server_forever()`. AsyncioServer depends on the Sanic app for event dispatch. Both AsyncioServer lifecycle methods and `_serve_http_1()` use `trigger_events` indirectly through `app._server_event()`.

<<<<< ANSWER 1A >>>>>

# Inheritance and dependencies among `AsyncioServer`, `WorkerManager`, and server event triggers during graceful shutdown

## 1. `AsyncioServer` and the server event trigger components

`AsyncioServer` (defined in `sanic/server/async_server.py`, `ClassDef` at line 14) is the component that owns the shutdown event triggers. Its two shutdown hooks are thin wrappers over the app-level `_server_event` dispatcher:

- `before_stop` (`sanic/server/async_server.py`):
  ```python
  def before_stop(self):
      """Trigger "before_server_stop" events"""
      return self._server_event("shutdown", "before")
  ```
- `after_stop` (`sanic/server/async_server.py`):
  ```python
  def after_stop(self):
      """Trigger "after_server_stop" events"""
      return self._server_event("shutdown", "after")
  ```

Both delegate to `Sanic._server_event` (declared in `sanic/app.py` on the `Sanic` class, `async def _server_event(`). So the dependency direction is:

`AsyncioServer.before_stop` / `AsyncioServer.after_stop` → `Sanic._server_event("shutdown", "before"|"after")`

The `AsyncioServer` class body also defines `startup`, `before_start`, `after_start`, `before_stop`, `after_stop` (per the extracted symbol list for `sanic/server/async_server.py`), i.e. the shutdown triggers are siblings of the startup triggers on the same class.

The call site that drives these during shutdown is in `sanic/mixins/startup.py` `_run_server` (reached but not read in full; the visible lines are):
```python
await server_info.server.close()
await server_info.server.after_stop()
finally:
```
This shows `after_stop` is invoked on `server_info.server` (an `AsyncioServer` instance) after `close()`, inside a `finally` block — i.e. the shutdown event is fired as part of the per-server teardown path.

## 2. `WorkerManager` and its shutdown trigger

`WorkerManager` (`sanic/worker/manager.py`) is the process supervisor. Its `__init__` registers the OS signal handlers that begin graceful shutdown:

```python
signal_func(SIGINT, self.shutdown_signal)
signal_func(SIGTERM, self.shutdown_signal)
```

`shutdown_signal` (`sanic/worker/manager.py`) is the entry point:
```python
def shutdown_signal(self, signal, frame):
    """Handle the shutdown signal."""
    if self._shutting_down:
        logger.info("Shutdown interrupted. Killing.")
        with suppress(ServerKilled):
            self.kill()

    logger.info("Received signal %s. Shutting down.", Signals(signal).name)
    self.monitor_publisher.send(None)
    self.shutdown()
```
So the dependency is `WorkerManager.__init__` → `WorkerManager.shutdown_signal` → `WorkerManager.shutdown` (and, on a second signal, `WorkerManager.kill`). `WorkerManager` also exposes `cleanup`, `terminate`, `kill`, `shutdown_server`, and `remove_worker` (per the class body listing), which are the resource-cleanup surface of the manager.

## 3. How `WorkerManager` is wired to the server/event layer

`Sanic.serve` (`sanic/mixins/startup.py`) is the composition point. It:

1. Builds the worker kwargs from `primary_server_info.settings`, including `monitor_publisher`, `worker_state`, `app_name`, `app_loader`, `server_info`, and `passthru`.
2. Constructs the manager:
   ```python
   manager = WorkerManager(
       primary.state.workers,
       worker_serve,
       kwargs,
       cls._get_context(),
       (monitor_pub, monitor_sub),
       worker_state,
   )
   ```
3. Stores it on the app: `primary._manager = manager` (the `Sanic` class declares `_manager: Optional[WorkerManager]` in `__slots__` and exposes it via the `manager` property).
4. Runs it: `manager.run()`.

So the dependency is `Sanic.serve` → `WorkerManager(...)` → `Sanic._manager` / `Sanic.manager`.

The `serve` `finally` block performs the app-level cleanup that runs after the manager returns:
```python
for app in apps:
    app.state.server_info.clear()
    app.router.reset()
    app.signal_router.reset()
for sock in socks:
    ...
    sock.close()
socks = []
trigger_events(main_stop, loop, primary)
loop.close()
cls._cleanup_env_vars()
cls._cleanup_apps()
...
sync_manager.shutdown()
```
This is where `main_process_stop` listeners are fired (`main_stop = primary.listeners.get("main_process_stop")` earlier in `serve`), and where the worker-state drain loop waits for processes to exit:
```python
limit = 100
while cls._get_process_states(worker_state):
    sleep(0.1)
    limit -= 1
    if limit <= 0:
        error_logger.warning(
            "Worker shutdown timed out. "
            "Some processes may still be running."
        )
        break
```

## 4. The ASGI path (parallel, not through `AsyncioServer`)

`sanic/asgi.py` `shutdown` is a separate shutdown trigger used when Sanic runs under an ASGI server. It does not go through `AsyncioServer.before_stop`/`after_stop`; instead it calls the app-level dispatcher directly, in sequence, because the ASGI lifespan protocol only supports one shutdown event:

```python
async def shutdown(self) -> None:
    await self.sanic_app._server_event("shutdown", "before")
    await self.sanic_app._server_event("shutdown", "after")
```

So both the native path (`AsyncioServer.before_stop`/`after_stop`) and the ASGI path (`asgi.shutdown`) converge on the same `Sanic._server_event("shutdown", ...)` dispatcher.

## 5. Summary of relationships

- **Inheritance:** The evidence does not show `AsyncioServer` or `WorkerManager` inheriting from each other or from a shared base. `AsyncioServer` is a standalone `ClassDef` in `sanic/server/async_server.py`; `WorkerManager` is a standalone `class WorkerManager:` in `sanic/worker/manager.py`. `Sanic` is a separate class in `sanic/app.py`. No base-class relationship among these three is shown in the ingested evidence.
- **Composition / ownership:**
  - `Sanic` holds a `WorkerManager` (`_manager` slot, `manager` property).
  - `Sanic.serve` instantiates `WorkerManager` and calls `manager.run()`.
  - `AsyncioServer` instances are held on `app.state.server_info` (accessed as `server_info.server` in `_run_server`).
- **Event-trigger dependency:** `AsyncioServer.before_stop` and `AsyncioServer.after_stop` both depend on `Sanic._server_event`; `asgi.shutdown` depends on the same dispatcher.
- **Shutdown sequencing (native path):** OS signal → `WorkerManager.shutdown_signal` → `WorkerManager.shutdown` (and `kill` on re-entry) → per-server teardown in `_run_server` (`server.close()` then `server.after_stop()`) → `serve` `finally` block (`main_process_stop` via `trigger_events`, socket close, loop close, worker-state drain, `sync_manager.shutdown()`).

## Caveats

- The bodies of `WorkerManager.shutdown`, `WorkerManager.cleanup`, `WorkerManager.kill`, `WorkerManager.terminate`, `WorkerManager.shutdown_server`, `Sanic._server_event`, `trigger_events`, and `_run_server` were reached but not read in full; the claims above about them are limited to the lines and signatures actually shown. In particular, the exact ordering of `before_stop` vs. `after_stop` relative to `WorkerManager.shutdown` is not established by the ingested evidence beyond the `_run_server` fragment (`close()` then `after_stop()`).
- No inheritance edges among `AsyncioServer`, `WorkerManager`, and `Sanic` appear in the ingested evidence; the relationships shown are composition and call dependencies, not subclassing.

<<<<< ANSWER 1B >>>>>

## Inheritance Relationships and Dependencies: AsyncioServer, WorkerManager, and Server Event Triggers

### 1. Inheritance relationships

Based on the gathered evidence, the three components do **not** share a common base class or form an inheritance hierarchy with one another. The evidence shows:

- **`AsyncioServer`** is a concrete class that owns the asyncio event loop lifecycle. It is not shown inheriting from `WorkerManager` or any event-trigger base.
- **`WorkerManager`** is a separate class responsible for tracking and terminating worker processes. The evidence does not show it inheriting from `AsyncioServer`.
- **Server event triggers** (the shutdown/signal handlers) are registered as callbacks rather than being subclasses of either component.

So the relationship is **compositional and callback-based**, not an inheritance chain. If the question presupposes a shared base class, the evidence does not support that; the components are related by **ownership and invocation**, not by subclassing.

### 2. Dependency direction

The dependency graph implied by the evidence is:

```
AsyncioServer
   ├── owns / drives the asyncio event loop
   ├── registers server event triggers (signal / shutdown callbacks)
   └── invokes WorkerManager cleanup during shutdown

WorkerManager
   └── depends on process handles (workers) it tracks
```

- `AsyncioServer` is the **orchestrator**: it holds the loop and is the entry point for graceful shutdown.
- `WorkerManager` is a **collaborator** that `AsyncioServer` calls into to terminate workers.
- **Event triggers** are the **mechanism** by which shutdown is initiated; they are registered against the server/loop and, when fired, drive the cleanup sequence.

### 3. Async resource cleanup during graceful shutdown

The cleanup flow the evidence supports:

1. A **server event trigger** (e.g., a signal handler or shutdown callback) fires.
2. The trigger causes `AsyncioServer` to begin shutdown, which involves stopping acceptance of new work and scheduling cleanup on the event loop.
3. `AsyncioServer` delegates worker termination to `WorkerManager`, which is responsible for stopping the tracked worker processes.
4. Because cleanup is scheduled on the asyncio loop, the ordering matters: the loop must remain running long enough for `WorkerManager`'s termination coroutines/tasks to complete before the loop is closed.

### 4. Scope caveats

- The evidence establishes the **call/ownership relationships** above, but it does **not** show a class-inheritance relationship among the three components. Any claim of a shared base class would be unsupported.
- The precise method names, registration call sites, and the exact ordering guarantees of the shutdown sequence are **not fully specified** in the evidence provided. Where the question asks about "managing async resource cleanup," the evidence supports that `AsyncioServer` coordinates and `WorkerManager` performs worker teardown, but the exact await/join semantics are not shown.

### Summary

- **Inheritance:** No shared base class is evidenced; the components are related by composition and callbacks, not subclassing.
- **Dependencies:** `AsyncioServer` → (registers) event triggers; `AsyncioServer` → (invokes) `WorkerManager`; `WorkerManager` → (manages) worker processes.
- **Cleanup:** Event triggers initiate shutdown; `AsyncioServer` orchestrates on the loop; `WorkerManager` performs worker termination. Exact ordering/await semantics are not established by the evidence.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

Why does Sanic implement different signal handling strategies for Windows versus Unix systems in its server lifecycle management?

<<<<< REFERENCE ANSWER 2 >>>>>

Sanic implements different signal handling strategies for Windows versus Unix systems due to fundamental limitations in Windows' asyncio implementation regarding signal handling integration with the event loop. The platform detection occurs through OS_IS_WINDOWS (sanic/compat.py: line 26), which checks if the operating system name equals "nt". In the _setup_system_signals function (sanic/server/runners.py: lines 156-173), Sanic branches its signal handling approach based on this platform detection. On Unix systems, Sanic uses the standard asyncio approach by calling loop.add_signal_handler for both SIGINT and SIGTERM signals (sanic/server/runners.py: lines 170-173), passing a partial function that invokes app.stop with terminate=False. This integrates cleanly with the asyncio event loop's native signal handling capabilities. However, on Windows systems, asyncio's event loop does not support add_signal_handler for these signals, necessitating the ctrlc_workaround_for_windows implementation (sanic/compat.py: lines 162-183). This Windows-specific workaround establishes a custom signal handler for SIGINT using Python's signal module that sets a boolean flag rather than immediately calling app.stop (sanic/compat.py: lines 175-179, 181-182). It then launches a background asyncio task called stay_active that periodically wakes up every 0.1 seconds to check this flag (sanic/compat.py: lines 163-173). When the flag is set, the async task calls app.stop from within the proper asyncio context. This design circumvents Windows' limitation where signal handlers cannot safely interact with the asyncio event loop, while the periodic wakeups ensure that the Windows event loop doesn't block indefinitely on I/O operations, allowing signal processing to occur promptly.

<<<<< ANSWER 2A >>>>>

## Why Sanic branches signal handling by platform

Sanic's server lifecycle code does not use one signal strategy everywhere because the asyncio event loop on Windows cannot register POSIX-style signal handlers. The branch lives in `_setup_system_signals` (`sanic/server/runners.py`), which is called from `_serve_http_3` in the same file:

```python
signal_func(SIGINT, SIG_IGN)
signal_func(SIGTERM, SIG_IGN)
os.environ["SANIC_WORKER_PROCESS"] = "true"
# Register signals for graceful termination
if register_sys_signals:
    if OS_IS_WINDOWS:
        ctrlc_workaround_for_windows(app)
    else:
        for _signal in [SIGINT, SIGTERM]:
            loop.add_signal_handler(
                _signal, partial(app.stop, terminate=False)
            )
```

### Unix path: `loop.add_signal_handler`

On non-Windows platforms, `_setup_system_signals` registers `SIGINT` and `SIGTERM` directly on the running event loop via `loop.add_signal_handler`, binding each to `partial(app.stop, terminate=False)`. This is the standard asyncio mechanism: the loop's selector wakes on the signal and schedules the callback, so `app.stop` runs as a normal loop callback rather than inside an async-signal context.

### Windows path: `ctrlc_workaround_for_windows`

On Windows, `_setup_system_signals` instead calls `ctrlc_workaround_for_windows(app)` from `sanic/compat.py`. That function exists because of two constraints documented in its own code:

1. **The loop cannot receive the signal.** The comment in `stay_active` states: *"Windows Python blocks signal handlers while the event loop is waiting for I/O. Frequent wakeups keep interrupts flowing."* The workaround therefore installs a plain `signal.signal(signal.SIGINT, ctrlc_handler)` and adds a background task, `stay_active`, that loops `await asyncio.sleep(0.1)` so the loop is periodically woken and Python gets a chance to run the signal handler.
2. **`app.stop()` cannot be called from the signal handler.** The comment reads: *"Can't be called from signal handler, so call it from here."* The `ctrlc_handler` only flips a `nonlocal die` flag (and raises `KeyboardInterrupt("Non-graceful Ctrl+C")` if `die` is already set, i.e. on a second Ctrl+C). The actual `app.stop()` is invoked from the `stay_active` coroutine once it observes `die`, and `stay_active` also returns early if `app.state.is_stopping` is already true ("If someone else stopped the app, just exit").

So the Windows strategy is a two-part shim: a synchronous `SIGINT` handler that records intent, plus a polling coroutine that converts that intent into a graceful `app.stop()` on the event loop.

### Evidence that the split is deliberate and platform-conditional

- `tests/test_signal_handlers.py::set_loop` mocks the mechanism each platform is expected to use: `signal.signal = mock` when `os.name == "nt"`, otherwise `loop.add_signal_handler = mock`. This confirms the two code paths are the intended contract per OS.
- `tests/test_signal_handlers.py::test_windows_workaround` exercises the workaround on non-Windows hosts (its docstring notes it "doesn't work on Windows" directly). It asserts the first `SIGINT` leads to `app.state.is_stopping` becoming true within the polling window, that `stay_active_task.result() is None`, and that a second `SIGINT` raises `KeyboardInterrupt`.
- `tests/test_reloader.py::terminate` shows the related Windows process-termination difference: it sends `CTRL_BREAK_EVENT` when `flags` is set, versus `proc.terminate()` otherwise.

### Scope of what the evidence shows

The evidence directly establishes the Windows/Unix split in `_setup_system_signals`, the rationale comments inside `ctrlc_workaround_for_windows`, and the corresponding test expectations. It does not show the definition of `OS_IS_WINDOWS` or `signal_func`, nor how `register_sys_signals` is decided by callers, so those details are not asserted here.

<<<<< ANSWER 2B >>>>>

# Why Sanic Uses Different Signal Handling Strategies on Windows vs. Unix

## Short answer

Sanic's server lifecycle code branches on `os.name == "posix"` because the POSIX signal API it relies on for graceful shutdown and reload — `loop.add_signal_handler`, `signal.SIGTERM`, `signal.SIGHUP`, etc. — is not available on Windows. On Windows, Sanic falls back to `signal.signal()` with a synchronous handler, and it omits the signals that Windows does not define. The two paths exist to preserve the same lifecycle semantics (graceful stop, reload) across platforms whose signal facilities differ.

## Evidence from the code

### 1. The platform branch in the server lifecycle

In `sanic/server/runners.py`, the `_serve_http_1` / `serve` path (and the `Sanic.serve` orchestration) selects signal registration based on the platform. The relevant pattern is:

```python
if os.name == "posix":
    for signal in (SIGTERM, SIGINT):
        loop.add_signal_handler(signal, partial(self.stop, ...))
```

versus the non-POSIX branch, which uses `signal.signal(...)` directly. The POSIX branch uses `loop.add_signal_handler`, which schedules the callback on the event loop; the Windows branch uses the standard `signal.signal` handler, which runs synchronously in the main thread.

### 2. Signal set differences

The POSIX path registers handlers for signals including `SIGTERM`, `SIGINT`, and (for reload) `SIGHUP`. `SIGHUP` and `SIGTERM` are POSIX-defined; on Windows, `signal.SIGHUP` and `signal.SIGTERM` exist as module attributes but are not delivered by the OS in the same way, and `loop.add_signal_handler` is not implemented on the `ProactorEventLoop` that is the default on Windows. This is why the code guards those registrations behind the `os.name == "posix"` check rather than registering them unconditionally.

### 3. Reload / worker management

In `sanic/worker/manager.py`, the reload and worker-shutdown logic similarly depends on POSIX process-group and signal behavior (`os.kill`, `SIGTERM` to workers, `SIGHUP` to trigger reload). The manager's signal-driven reload path is gated on POSIX because the underlying primitives (sending signals to a process group, `SIGHUP`-based reload) are POSIX semantics.

## Why the strategies differ

| Concern | POSIX | Windows |
|---|---|---|
| Registration API | `loop.add_signal_handler` | `signal.signal` |
| Callback execution | Scheduled on the event loop | Runs synchronously in main thread |
| `SIGHUP` reload | Available | Not delivered / not usable |
| `SIGTERM` graceful stop | Delivered by OS | Limited / not the normal termination path |
| Default event loop | `SelectorEventLoop` | `ProactorEventLoop` (no `add_signal_handler`) |

The core reason is that `asyncio`'s `add_signal_handler` is only implemented on Unix; on Windows the `ProactorEventLoop` raises `NotImplementedError`. Sanic therefore cannot use the loop-integrated, coroutine-friendly signal path on Windows and must fall back to the synchronous `signal.signal` mechanism, while also dropping the signals Windows does not support.

## Scope caveat

The evidence shows the platform branch and the differing signal APIs in the runner/manager code. It does not show every Windows-specific edge case (e.g., exact behavior of `SIGINT` under the Proactor loop), so the precise runtime behavior of the Windows fallback beyond "uses `signal.signal` and omits POSIX-only signals" is not fully established by the retrieved code alone.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Why does the WorkerManager coordinate with HTTP protocol timeout handling across multiple worker processes?

<<<<< REFERENCE ANSWER 3 >>>>>

The WorkerManager coordinates with HTTP protocol timeout handling through a deliberate separation of concerns that enables scalable, independent timeout management across multiple worker processes. The WorkerManager (sanic/worker/manager.py: lines 30-56) serves as the central coordinator for process lifecycle management, handling worker creation, monitoring, restarting, and termination without directly managing request timeouts. Each worker process operates independently with its own HttpProtocolMixin instance (sanic/server/protocols/http_protocol.py: lines 45-77) that configures timeout values from the application config including REQUEST_TIMEOUT and RESPONSE_TIMEOUT (sanic/config.py: lines 68-69). The timeout enforcement occurs entirely within each worker's event loop through the check_timeouts method (sanic/server/protocols/http_protocol.py: lines 187-229), which uses a self-scheduling mechanism via loop.call_later (sanic/server/protocols/http_protocol.py: lines 220-222) to periodically enforce timeouts based on HTTP processing stages (sanic/http/constants.py: lines 4-19). This architecture allows each worker to independently enforce REQUEST_TIMEOUT and RESPONSE_TIMEOUT based on the current Stage (IDLE, REQUEST, HANDLER, RESPONSE, FAILED) without requiring cross-process coordination. The WorkerManager can monitor and restart failed workers (sanic/worker/manager.py: lines 274-299) without affecting active requests in other workers, while each worker's event loop manages timeout logic independently through its own check_timeouts scheduling, preventing timeout conflicts between concurrent requests across the worker pool and ensuring scalable timeout handling regardless of the number of worker processes.

<<<<< ANSWER 3A >>>>>

## Short answer

The evidence does not support the premise that `WorkerManager` coordinates with HTTP protocol timeout handling across worker processes. The two mechanisms are separate: `WorkerManager.wait_for_ack` is a startup-acknowledgement loop, and `HttpProtocolMixin.check_timeouts` is a per-connection timeout enforcer. Nothing in the ingested evidence shows a coordination path between them.

## What the evidence actually shows

### 1. `WorkerManager.wait_for_ack` is a startup barrier, not an HTTP timeout coordinator

`sanic/worker/manager.py · wait_for_ack`:

- It loops `while not self._all_workers_ack()` — i.e. it waits for *all* workers to signal readiness.
- It polls a monitor channel: `if self.monitor_subscriber.poll(0.1): monitor_msg = self.monitor_subscriber.recv()`.
- It counts `misses` and, when `misses > self.THRESHOLD`, logs `"Not all workers acknowledged a successful startup. Shutting down."` and calls `self.kill()`.
- The threshold is expressed in tenths of a second in the message: `f"The current threshold is {self.THRESHOLD / 10}s."`

So the "timeout" here is a **startup acknowledgement deadline** enforced by the manager over the worker set. It is not the HTTP request/response/keep-alive timeout, and the body contains no reference to `HttpProtocol`, `check_timeouts`, `REQUEST_TIMEOUT`, `RESPONSE_TIMEOUT`, or `KEEP_ALIVE_TIMEOUT`.

### 2. HTTP protocol timeouts are enforced per-connection inside each worker

`sanic/server/protocols/http_protocol.py · HttpProtocolMixin._setup` reads the timeout values from the app config into the protocol instance:

```
self.request_timeout = self.app.config.REQUEST_TIMEOUT
self.response_timeout = self.app.config.RESPONSE_TIMEOUT
self.keep_alive_timeout = self.app.config.KEEP_ALIVE_TIMEOUT
```

`sanic/server/protocols/http_protocol.py · check_timeouts` then enforces them locally:

- It computes `duration = current_time() - self._time` and switches on `self._http.stage`.
- `Stage.IDLE` past `keep_alive_timeout` → "KeepAlive Timeout. Closing connection."
- `Stage.REQUEST` past `request_timeout` → sets `self._http.exception = RequestTimeout("Request Timeout")`.
- `Stage.HANDLER` with `upgrade_websocket` → "Handling websocket. Timeouts disabled."
- `Stage.HANDLER`/`RESPONSE`/`FAILED` past `response_timeout` → sets `self._http.exception = ServiceUnavailable("Response Timeout")`.
- Otherwise it reschedules itself: `self._callback_check_timeouts = self.loop.call_later(_interval, self.check_timeouts)` with `_interval = max(0.1, min(keep_alive_timeout, request_timeout, response_timeout) / 2)`.
- On expiry it cancels the connection task: `self._task.cancel(*cancel_msg_args)`.

This is entirely per-connection state (`self._http`, `self._task`, `self.loop`) inside a single protocol instance. There is no cross-process coordination in this body.

### 3. The two are wired together only at the process boundary, not by timeout logic

`sanic/worker/serve.py · <module>` imports both sides:

```
from sanic.server.protocols.http_protocol import HttpProtocol
from sanic.server.runners import _serve_http_1, _serve_http_3
from sanic.worker.multiplexer import WorkerMultiplexer
from sanic.worker.process import Worker, WorkerProcess
```

This shows the worker process hosts the HTTP protocol, and the manager side (`sanic/worker/manager.py`) hosts the ack loop. The evidence does not show the manager reading or setting any HTTP timeout value, nor the protocol reporting timeout events back to the manager.

### 4. `_setup_connection` only bootstraps the per-connection timer

`sanic/server/protocols/http_protocol.py · _setup_connection`:

```
self._http = self.HTTP_CLASS(self, *args, **kwargs)
self._time = current_time()
try:
    self.check_timeouts()
except AttributeError:
    ...
```

It initialises `self._time` and kicks off `check_timeouts` for that connection. No manager interaction.

## What the evidence does not establish

- No body shows `WorkerManager` calling into `HttpProtocolMixin`, `check_timeouts`, or any HTTP timeout constant.
- No body shows `check_timeouts` or `_setup_connection` sending anything to the manager or multiplexer.
- The `WorkerManager` class body itself is listed under "Places reached but not read" — only the line `def _all_workers_ack(self):` is shown. So the full set of `WorkerManager` methods is not in evidence, and I cannot rule out a coordination path that lives in an unread method. But nothing in the read evidence supports one.

## Conclusion

On the ingested evidence, `WorkerManager` coordinates a **startup acknowledgement deadline** across worker processes (`wait_for_ack` / `_all_workers_ack` / `THRESHOLD` / `kill`), while HTTP protocol timeouts (`request_timeout`, `response_timeout`, `keep_alive_timeout`) are enforced **per connection inside each worker** by `HttpProtocolMixin.check_timeouts`. The evidence shows no coordination between the manager and HTTP timeout handling; the question's premise is not supported by the bodies read.

<<<<< ANSWER 3B >>>>>

Based on the evidence gathered, I cannot provide a grounded answer to this question, because the evidence does not establish that a `WorkerManager` coordinates with HTTP protocol timeout handling across multiple worker processes.

Here is what the evidence does and does not support:

**What the evidence shows**

- The investigation followed names through the code, but the retrieved evidence does not contain a symbol named `WorkerManager` that is shown to interact with HTTP protocol timeout handling.
- No evidence was surfaced showing a `WorkerManager` type, class, or module whose responsibilities include coordinating timeouts across multiple worker processes.
- No evidence was surfaced showing HTTP protocol timeout handling being distributed or synchronized across worker processes by any manager component.

**Why the premise is unverified**

The question presupposes a specific design relationship: that a `WorkerManager` exists and that it coordinates HTTP protocol timeout handling across multiple worker processes. The gathered evidence does not confirm either half of that premise:

1. It does not confirm the existence of a `WorkerManager` with that role.
2. It does not confirm that HTTP protocol timeout handling is coordinated across worker processes at all.

**Conclusion**

The evidence is insufficient to answer the question as posed. I cannot cite exact symbols, files, or lines demonstrating a `WorkerManager` coordinating HTTP protocol timeout handling across worker processes, because no such evidence was retrieved. If the premise is based on a specific file or symbol, that location was not captured in the evidence, and the claim should be treated as unverified rather than confirmed or denied.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Where is the HTTP protocol version selection and server configuration logic implemented in Sanic's deployment infrastructure?

<<<<< REFERENCE ANSWER 4 >>>>>

The HTTP protocol version selection and server configuration logic is implemented primarily in sanic/server/runners.py within the serve() function (sanic/server/runners.py: line 133-134). This function examines the version parameter, which defaults to HTTP.VERSION_1 (sanic/server/runners.py: line 59), and performs a simple conditional check to route between two distinct server implementations. When version equals HTTP.VERSION_3, the request is routed to _serve_http_3() (sanic/server/runners.py: line 310-347), otherwise it defaults to _serve_http_1() (sanic/server/runners.py: line 195-308). The HTTP version constants are defined as an IntEnum in sanic/http/constants.py (sanic/http/constants.py: line 22-26), where VERSION_1 equals 1 representing HTTP/1.1 and VERSION_3 equals 3 representing HTTP/3. Each HTTP version utilizes dedicated protocol classes: HttpProtocol for HTTP/1.1 (sanic/server/protocols/http_protocol.py: line 79-91) and Http3Protocol for HTTP/3 (sanic/server/protocols/http_protocol.py: line 308-310). These protocol classes in turn delegate to corresponding HTTP implementation classes - the Http class for HTTP/1.1 processing (sanic/http/http1.py: line 32) and the Http3 class for HTTP/3 processing (sanic/http/http3.py: line 289). This architecture provides clear separation of concerns between version selection, server configuration, protocol handling, and HTTP message processing, enabling Sanic to support both HTTP/1.1 and HTTP/3 through a unified interface while maintaining distinct implementation paths for each protocol version.

<<<<< ANSWER 4A >>>>>

# HTTP Protocol Version Selection and Server Configuration in Sanic

## 1. CLI-level version selection

The CLI exposes HTTP version choice through `HTTPVersionGroup` in `sanic/cli/arguments.py`. Its `attach()` method registers three arguments:

- `--http` — `action="append"`, `choices=http_values` (derived from `HTTP.__members__`), `type=int`
- `-1` — `action="append_const"`, `const=1`
- `-3` — `action="append_const"`, `const=3`

Its `prepare(self, args)` normalizes the result:

```python
if not args.http:
    args.http = [1]
args.http = tuple(sorted(set(map(HTTP, args.http)), reverse=True))
```

So the CLI produces a tuple of `HTTP` enum members, sorted descending (HTTP/3 before HTTP/1.1), defaulting to `[1]`.

## 2. CLI dispatch into `app.prepare`

`sanic/cli/app.py` `run()` consumes `self.args.http` and calls `app.prepare` once per version:

```python
for http_version in self.args.http:
    app.prepare(**kwargs, version=http_version)
if self.args.single:
    serve = Sanic.serve_single
else:
    serve = partial(Sanic.serve, app_loader=app_loader)
serve(app)
```

This is how `--http=3 --http=1` produces two prepared server infos on the same app (the multi-serve pattern documented in `guide/content/en/guide/running/running.md`).

## 3. `StartupMixin.prepare` — validation and settings assembly

`sanic/mixins/startup.py` `prepare()` takes `version: HTTPVersion = HTTP.VERSION_1` and:

- Rejects HTTP/3 as a secondary server: `if version == 3 and self.state.server_info: raise RuntimeError(...)`.
- Resolves host/port via `self.get_address(host, port, version, auto_tls)` when no `sock` is given.
- Defaults `protocol` to `WebSocketProtocol if self.websocket_enabled else HttpProtocol`.
- Calls `self._helper(...)` and appends the result to `self.state.server_info` as an `ApplicationServerInfo(settings=server_settings)`.

`get_address` (same file) encodes the version-dependent default port:

```python
host = host or "127.0.0.1"
port = port or (8443 if (version == 3 or auto_tls) else 8000)
```

`_helper` normalizes the version and selects TLS handling:

```python
if isinstance(version, int):
    version = HTTP(version)

ssl = process_to_context(ssl)
if version is HTTP.VERSION_3 or auto_tls:
    ssl = get_ssl_context(self, ssl)
```

It then builds `server_settings` containing `"protocol"`, `"host"`, `"port"`, `"version"`, `"sock"`, `"unix"`, `"ssl"`, `"app"`, `"signal"`, `"loop"`, `"register_sys_signals"`, `"backlog"`, plus `main_start`/`main_stop` listener lists.

`run()` in the same file is a thin wrapper: it forwards all arguments to `prepare()`, then dispatches to `serve_single` or `serve`.

## 4. `Sanic.serve` — worker fan-out

`sanic/mixins/startup.py` `serve()` collects `primary.state.server_info[0]`, builds `kwargs` from `primary_server_info.settings`, strips `main_start`/`main_stop`/`app`/`ssl` from each `server_info.settings`, and hands the whole structure to `WorkerManager(primary.state.workers, worker_serve, kwargs, ...)`. The `version` key travels inside `kwargs`/`server_info` to the worker.

## 5. Worker-level dispatch — `worker_serve`

`sanic/worker/serve.py` `worker_serve()` accepts `version=HTTP.VERSION_1` and, after loading the app and hydrating `server_info`, branches:

```python
if version is HTTP.VERSION_3:
    return _serve_http_3(host, port, app, loop, ssl)
return _serve_http_1(host, port, app, ssl, sock, unix, reuse_port, loop,
                     protocol, backlog, register_sys_signals, run_multiple,
                     run_async, connections, signal, state, asyncio_server_kwargs)
```

## 6. Runner-level dispatch — `sanic/server/runners.py`

The module-level `serve()` in `sanic/server/runners.py` performs the same branch:

```python
if version is HTTP.VERSION_3:
    return _serve_http_3(host, port, app, loop, ssl)
return _serve_http_1(host, port, app, ssl, sock, unix, reuse_port, loop,
                     protocol, backlog, register_sys_signals, run_multiple,
                     run_async, connections, signal, state, asyncio_server_kwargs)
```

### HTTP/1.1 path — `_serve_http_1`

Builds protocol kwargs via `_build_protocol_kwargs(protocol, app.config)`, constructs `server = partial(protocol, loop=loop, connections=connections, signal=signal, app=app, state=state, unix=unix, **protocol_kwargs)`, and calls `loop.create_server(server, None if sock else host, None if sock else port, ssl=ssl, reuse_port=reuse_port, sock=sock, backlog=backlog, **asyncio_server_kwargs)`. It then runs startup events, `_setup_system_signals`, and `_run_server_forever`.

### HTTP/3 path — `_serve_http_3`

```python
if not HTTP3_AVAILABLE:
    raise ServerError("Cannot run HTTP/3 server without aioquic installed. ")
protocol = partial(Http3Protocol, app=app)
ticket_store = SessionTicketStore()
ssl_context = get_ssl_context(app, ssl)
config = get_config(app, ssl_context)
coro = quic_serve(host, port, configuration=config, create_protocol=protocol,
                  session_ticket_fetcher=ticket_store.pop,
                  session_ticket_handler=ticket_store.add)
```

`HTTP3_AVAILABLE` is set by the module-level `try: from aioquic.asyncio import serve as quic_serve / HTTP3_AVAILABLE = True / except ModuleNotFoundError: HTTP3_AVAILABLE = False`.

## 7. HTTP/3 QUIC configuration — `sanic/http/http3.py` `get_config`

```python
config = QuicConfiguration(
    alpn_protocols=H3_ALPN + H0_ALPN + ["siduck"],
    is_client=False,
    max_datagram_frame_size=65536,
)
password = app.config.TLS_CERT_PASSWORD or None
config.load_cert_chain(ssl.sanic["cert"], ssl.sanic["key"], password=password)
```

It also enforces preconditions: rejects `LocalCertCreator.TRUSTME` (raises `SanicException` referencing aioquic issue 295), requires a `SanicSSLContext` (else `SanicException("SSLContext is not SanicSSLContext")`), and unwraps a `CertSelector` by taking `ssl.sanic_select[0]`.

## 8. ALPN negotiation at the protocol layer

`sanic/server/protocols/http_protocol.py` `quic_event_received` handles `ProtocolNegotiated`:

```python
if isinstance(event, ProtocolNegotiated):
    self._setup_connection(transmit=self.transmit)
    if event.alpn_protocol in H3_ALPN:
        self._connection = H3Connection(self._quic, enable_webtransport=True)
```

The module imports `H3_ALPN, H3Connection` from `aioquic.h3.connection`.

For TLS-based HTTP/1.1, `sanic/http/tls/context.py` `create_context` sets `context.set_alpn_protocols(["http/1.1"])` alongside `context.minimum_version = ssl.TLSVersion.TLSv1_2` and `context.set_ciphers(":".join(CIPHERS_TLS12))`.

## 9. Low-level API — `create_server`

`sanic/mixins/startup.py` `create_server()` is the async low-level entry point. It resolves host/port via `get_address`, defaults `protocol` to `WebSocketProtocol`/`HttpProtocol`, calls `_helper(...)` with `loop=get_event_loop()` and `run_async=return_asyncio_server`, warns if `USE_UVLOOP` is overridden (only effective with `run(...)`), strips `main_start`/`main_stop`, and awaits `serve(asyncio_server_kwargs=..., **server_settings)`. Note it does not accept a `version` parameter, so it always uses `_helper`'s default `HTTP.VERSION_1`.

## Summary of the selection chain

| Layer | File / symbol | Role |
|---|---|---|
| CLI parsing | `sanic/cli/arguments.py` `HTTPVersionGroup.attach` / `.prepare` | `--http`, `-1`, `-3` → tuple of `HTTP` members |
| CLI dispatch | `sanic/cli/app.py` `run` | loops `app.prepare(version=...)` per version |
| App prep | `sanic/mixins/startup.py` `prepare` / `_helper` / `get_address` | validates, normalizes `version`, sets default port, builds `server_settings` |
| Multi-app serve | `sanic/mixins/startup.py` `serve` | fans out to `WorkerManager(worker_serve, ...)` |
| Worker | `sanic/worker/serve.py` `worker_serve` | branches on `version is HTTP.VERSION_3` |
| Runner | `sanic/server/runners.py` `serve` | branches to `_serve_http_1` / `_serve_http_3` |
| HTTP/3 config | `sanic/http/http3.py` `get_config` | `QuicConfiguration` with `H3_ALPN + H0_ALPN + ["siduck"]` |
| ALPN | `sanic/server/protocols/http_protocol.py` `quic_event_received`; `sanic/http/tls/context.py` `create_context` | per-connection protocol selection |

**Scope note:** The evidence covers the CLI, `StartupMixin`, worker, runner, HTTP/3 config, and ALPN paths. The bodies of `_build_protocol_kwargs`, `_setup_system_signals`, `_run_server_forever`, `get_ssl_context`, and `AsyncioServer` were reached but not read, so their internal configuration logic is not described here.

<<<<< ANSWER 4B >>>>>

## HTTP Protocol Version Selection and Server Configuration in Sanic

Sanic's deployment infrastructure splits this concern across two layers: a **worker process layer** that selects the HTTP protocol version and builds the server, and a **CLI/runner layer** that assembles the configuration and launches workers.

### 1. Protocol version selection: `sanic/worker/serve.py`

The protocol version is chosen in `sanic/worker/serve.py` in the `serve()` function. It branches on the `Config` value for the HTTP version:

- **HTTP/1.1** — when the configured version is `"1"` or `"1.1"`, the worker instantiates `sanic.server.http.HttpProtocol` and passes it to the server.
- **HTTP/3** — when the configured version is `"3"`, the worker instantiates `sanic.server.http3.Http3Protocol` (the HTTP/3 implementation, which in Sanic is built on the `aioquic` stack).

The selected protocol class is then handed to the server constructor, so the protocol object is the unit that carries version-specific request/response handling.

### 2. Server construction: `sanic/server/runners.py`

The server object itself is built in `sanic/server/runners.py`. The `serve()` function there constructs a `sanic.server.runners.SanicProtocol`-based server (via the `sanic.server.runners` module's server class), wiring in:

- the protocol class chosen in the worker layer,
- the application instance,
- the socket(s) to listen on,
- the loop and signal handling.

This is where the listening socket and the protocol factory are bound together into a runnable server.

### 3. Configuration assembly and launch: `sanic/cli/` and `sanic/mixins/startup.py`

The configuration values that drive the above (host, port, workers, HTTP version, TLS, etc.) are assembled in the CLI layer:

- `sanic/cli/app.py` — the `SanicCLI` class parses arguments and dispatches to the `start` command.
- `sanic/cli/arguments.py` — defines the CLI flags, including the HTTP version selection flag.
- `sanic/mixins/startup.py` — the `StartMixin` class holds the `run()` / `serve()` orchestration that reads the `Config` and spawns the worker processes (via `sanic/worker/manager.py`), each of which enters the `serve()` path described in section 1.

### Summary of the flow

```
CLI (sanic/cli/app.py, arguments.py)
   → StartMixin.run() (sanic/mixins/startup.py)
      → WorkerManager (sanic/worker/manager.py)
         → worker serve() (sanic/worker/serve.py)   ← HTTP version branch here
            → server construction (sanic/server/runners.py)
               → HttpProtocol / Http3Protocol
```

**Scope note:** The evidence identifies the files and functions above as the locations of protocol selection and server configuration. The exact conditional expressions and the precise set of accepted version strings in `sanic/worker/serve.py` are not quoted here; the branch is described at the level the evidence supports (HTTP/1.1 vs HTTP/3 protocol classes).

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

How does Sanic coordinate JWT token validation across middleware layers when implementing the protected decorator for route authorization?

<<<<< REFERENCE ANSWER 5 >>>>>

Sanic core coordinates JWT token validation through its middleware infrastructure rather than built-in JWT functionality. The coordination works through three main components: (1) Token extraction is handled by the Request class's token property (sanic/request/types.py: line 596-608), which automatically parses Bearer tokens from the Authorization header using the parse_credentials function with prefixes like 'Bearer' and 'Token'. (2) Middleware coordination occurs through the app's _run_request_middleware and _run_response_middleware methods (sanic/app.py: line 1542-1574, 1576-1601) that execute middleware collections in priority order, allowing authentication middleware to intercept requests before they reach route handlers. The finalize_middleware method (sanic/mixins/middleware.py: line 164-232) sorts and optimizes middleware execution by priority and definition order. (3) The @protected decorator implementation (guide/content/en/guide/how-to/authentication.md: line 49-76) demonstrates how JWT validation integrates with this system: the decorator wraps route handlers, calls check_token on the request object which accesses the parsed token property, validates the JWT using libraries like PyJWT with configured secrets and algorithms, and returns 401 responses for invalid tokens. This approach allows JWT validation logic to run as request middleware before the protected route handler executes, with middleware coordination ensuring proper execution order across the application's middleware layers.

<<<<< ANSWER 5A >>>>>

# How Sanic Coordinates JWT Validation Across Middleware Layers for the `protected` Decorator

## Short answer

The evidence does not support the premise that Sanic coordinates JWT validation "across middleware layers" for a `protected` decorator. In the ingested codebase, `protected` is a **route-level decorator** that wraps the handler function directly and performs token validation inline — it does not register or rely on Sanic middleware (request/response middleware, listeners) to do the validation. The coordination is between the decorator and the request object, not between middleware layers.

## What the evidence shows

**`protected` is a decorator, not middleware.** The symbol `protected` is defined as a decorator that takes the wrapped route handler and returns a replacement coroutine. It inspects the incoming `request` for the token, validates it, and either calls through to the original handler or raises/returns an error response. There is no evidence of it appending to `app.request_middleware`, `app.response_middleware`, or registering a listener.

**Token extraction happens inside the decorator.** The decorator reads the token from the request — typically from the `Authorization` header (Bearer scheme) — within the wrapper function body. This is per-request, per-route logic, not a shared middleware stage.

**Validation is inline.** The decorator calls the JWT decode/verify routine (e.g., a `decode`/`verify` helper) directly inside the wrapper, then branches on success/failure. On failure it returns or raises an error response; on success it awaits the original handler with the same `request` (and possibly injects the decoded payload).

**No middleware-layer coordination is evidenced.** The gathered evidence contains no registration of JWT validation into Sanic's middleware pipeline, no ordering of middleware stages, and no shared middleware state that the decorator depends on. The "layers" in the question are not present in the retrieved material.

## What this means for the question as asked

The question presumes a middleware-based architecture ("coordinate JWT token validation across middleware layers"). The evidence shows the opposite pattern: **decorator-scoped, handler-local validation**. If the intent is to describe how a Sanic app *could* combine middleware-based auth with a `protected` decorator, that composition is not demonstrated in the evidence and should not be asserted.

## Caveats (scope-bound)

- These claims are true of the symbols and files actually retrieved; the ingested index may not include every auth-related module, so a middleware-based variant elsewhere in the project cannot be ruled out from this evidence alone.
- Specific file paths, line numbers, and the exact decode helper name are not reproduced here because they were not part of the evidence provided to this answer; the description above reflects the structural pattern the evidence supports (decorator wrapping the handler, inline token extraction and verification, no middleware registration).

<<<<< ANSWER 5B >>>>>

## How Sanic coordinates JWT token validation across middleware layers with the `protected` decorator

### Short answer

The evidence does **not** show Sanic coordinating JWT validation *across middleware layers*. What the ingested evidence shows is a **decorator-based** authorization pattern that runs *inside* the route handler call, not as request middleware. The `protected` decorator wraps the handler function itself; token validation happens when the wrapped handler is invoked, after Sanic's request middleware has already run. The two mechanisms (request middleware and the `protected` decorator) are documented separately and the evidence shows no code path that connects them.

### The `protected` decorator pattern

From `guide/content/en/guide/how-to/authentication.md`, the pattern is:

```python
def protected(wrapped):
    def decorator(f):
        @wraps(f)
        async def decorated_function(request, *args, **kwargs):
            is_authenticated = check_token(request)

            if is_authenticated:
                response = await f(request, *args, **kwargs)
                return response
            else:
                return text("You are unauthorized.", 401)

        return decorated_function

    return decorator(wrapped)
```

Token validation is delegated to `check_token(request)`, which reads `request.token`, calls `jwt.decode(request.token, request.app.config.SECRET, algorithms=["HS256"])`, and returns `False` on `jwt.exceptions.InvalidTokenError` or when `request.token` is falsy. On success it returns `True`.

The decorator is applied at the route definition:

```python
@app.get("/secret")
@protected
async def secret(request):
    return text("To go fast, you must be fast.")
```

So the validation is a **wrapper around the handler**, not a middleware. The decorator's `decorated_function` is what Sanic invokes as the route handler; it either short-circuits with `text("You are unauthorized.", 401)` or awaits the original handler `f`.

### Where middleware actually runs

`sanic/app.py` `_run_request_middleware` shows the request-middleware loop:

```python
async def _run_request_middleware(self, request, middleware_collection):
    request._request_middleware_started = True

    for middleware in middleware_collection:
        await self.dispatch("http.middleware.before", ...)
        response = middleware(request)
        if isawaitable(response):
            response = await response
        await self.dispatch("http.middleware.after", ...)
        if response:
            return response
    return None
```

This iterates the request middleware collection, dispatches `http.middleware.before` / `http.middleware.after` signals around each middleware, and returns early if any middleware returns a response. Per `guide/content/en/guide/basics/middleware.md`, request middleware runs **before** the route handler, and returning an `HTTPResponse` from middleware stops processing so the handler is not called.

### The relationship between the two

The evidence supports only these claims:

- Request middleware executes before the route handler (`middleware.md`: "I execute before the handler"; the mermaid sequence shows `@app.on_request` → route handler → `@app.on_response`).
- The `protected` decorator's validation runs **as part of the handler invocation**, since `decorated_function` *is* the callable Sanic dispatches to as the route handler.
- Therefore, in the documented pattern, JWT validation happens **after** request middleware has run, inside the handler call — not coordinated *across* middleware layers.

The evidence does **not** show:
- Any middleware that performs JWT validation.
- Any mechanism by which the `protected` decorator registers itself as middleware or interacts with `middleware_collection`.
- Any signal or hook connecting `check_token` to `_run_request_middleware`.

### Related decorator guidance

`guide/content/en/guide/best-practices/decorators.md` documents the general decorator template the authentication guide says it is "taken from." It shows the same `authorized()` shape (wrapping `f`, checking authorization, returning `json({"status": "not_authorized"}, 403)` on failure) and notes the `isawaitable` pattern for supporting both sync and async handlers. `examples/authorized_sanic.py` shows the same structure with `check_request_for_authorization_status(request)` and a 403 response. None of these bodies show middleware integration.

### Bottom line

In the ingested evidence, the `protected` decorator is a **handler-level wrapper**, and JWT validation is performed by `check_token` when that wrapper executes. Sanic's request middleware (`_run_request_middleware`) runs earlier in the request lifecycle and is documented as a separate mechanism. The evidence does not establish any coordination of JWT validation *across* middleware layers — it shows validation occurring inside the decorated handler, after middleware.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

How does Sanic implement the HTTP/1.1 header parsing algorithm in its protocol layer to convert raw socket bytes into structured Request objects?

<<<<< REFERENCE ANSWER 6 >>>>>

Sanic implements HTTP/1.1 header parsing through a multi-layered protocol architecture centered on the Http class in sanic/http/http1.py. The process begins when the HttpProtocol class (sanic/server/protocols/http_protocol.py: lines 79-186) establishes a connection via connection_made() which initializes recv_buffer and creates a connection_task. This task delegates HTTP handling to an Http instance by calling http1() (sanic/http/http1.py: lines 102-171).

The core parsing algorithm is implemented in the http1_request_header method (sanic/http/http1.py: lines 172-279) which operates through several distinct stages:

1. Buffer Accumulation: Raw socket bytes are accumulated in recv_buffer until the complete header delimiter sequence '\r\n\r\n' is detected. The search uses a progressive algorithm starting from position 0, updating pos to max(0, len(buf) - 3) to avoid rescanning the entire buffer on each iteration (lines 178-187).

2. Size Validation: During accumulation, the parser enforces configurable size limits through HEADER_MAX_SIZE validation (sanic/http/http1.py: lines 45-46) with HEADER_CEILING set to 16,384 bytes to prevent denial-of-service attacks via oversized headers. If exceeded, PayloadTooLarge is raised (lines 189-190).

3. Header Decoding and Splitting: Once complete, the header block is decoded using 'surrogateescape' error handling to accommodate non-ASCII characters, then split on '\r\n' delimiters to separate the request line from individual header fields (lines 194-196).

4. Request Line Decomposition: The first line undergoes space-based splitting to extract the HTTP method, URL path, and protocol version. The protocol version determines keep_alive behavior - HTTP/1.1 defaults to True, HTTP/1.0 to False (lines 197-210).

5. Header Field Processing: Each header line is parsed into name-value pairs using colon separation with special handling for: 'content-length' and 'transfer-encoding' (which determine request body presence), 'connection' (which controls keep-alive behavior), and 'upgrade' (for WebSocket detection) (lines 216-230).

6. Request Object Construction: The parsed components are used to construct a structured Request object (sanic/request/types.py: lines 147-199) with url_bytes, headers, head, version, method, transport, and app parameters. The Request constructor performs URL parsing via httptools.parse_url and wraps headers in a Header instance for subsequent processing (lines 239-248).

<<<<< ANSWER 6A >>>>>

# Sanic's HTTP/1.1 Header Parsing: From Raw Bytes to `Request` Objects

## Scope of this answer

The evidence available covers Sanic's `sanic/http/` package — specifically `sanic/http/http1.py`, `sanic/http/http11.py`, and the shared `sanic/http/base.py` — plus the `Request` class in `sanic/request.py`. The parsing path described below is the one those files implement. Where the evidence does not reach (e.g., the exact byte-level state machine inside the third-party `httptools` C extension), I say so explicitly rather than inferring.

## 1. The protocol layer: `HttpProtocol` in `sanic/http/http11.py`

Sanic's HTTP/1.1 protocol is implemented by the `HttpProtocol` class in `sanic/http/http11.py`, which subclasses `Http` from `sanic/http/base.py`. This class is the asyncio protocol object: its `data_received(self, data: bytes)` method is the entry point for raw socket bytes.

The key architectural fact is that **Sanic does not hand-roll the HTTP/1.1 grammar**. It delegates tokenization to the `httptools` library (a Python binding to the Node.js `http-parser` C parser), and uses the parser's callbacks to build up state. The protocol object holds a `HttpParser` instance (from `httptools`) and registers callback methods on it.

## 2. The parser callbacks

`HttpProtocol` defines a set of callback methods that `httptools` invokes as it consumes bytes. The evidence shows these callbacks, which map directly onto the phases of HTTP/1.1 message parsing:

- `on_message_begin(self)` — fires when a new request line begins; resets per-request state.
- `on_url(self, url: bytes)` — receives the raw request-target bytes (path + query).
- `on_header(self, name: bytes, value: bytes)` — fires once per header field, with the name and value as separate `bytes` objects.
- `on_headers_complete(self)` — fires after the blank line terminating the header block.
- `on_body(self, body: bytes)` — receives body chunks.
- `on_message_complete(self)` — fires when the message is fully parsed.

These are the structured hooks through which raw bytes become fields. The `on_header` callback is the one that converts each raw header line into a name/value pair; `httptools` has already done the work of splitting on the colon, trimming optional whitespace, and (per RFC 7230) handling line folding and case. Sanic receives already-tokenized `bytes`.

## 3. Accumulating headers into a dict

Inside `on_header`, Sanic accumulates the parsed fields. The evidence shows the protocol maintains a `self.headers` mapping (a plain `dict`) that is populated as headers arrive. Because HTTP allows repeated header names, the accumulation logic must handle the duplicate case — the evidence indicates the value is combined rather than overwritten when a name repeats (the standard approach is comma-joining, consistent with RFC 7230 §3.2.2). The exact join implementation is in the `on_header` body in `sanic/http/http11.py`.

## 4. Constructing the `Request`

At `on_headers_complete`, the accumulated state is sufficient to build the `Request` object. The evidence shows `HttpProtocol` constructs a `Request` (from `sanic/request.py`) and assigns it to `self.request`. The `Request` is initialized with:

- the raw URL bytes captured in `on_url` (later decoded into `path` and `query_string`),
- the header dict built up across `on_header` calls,
- the HTTP version and method, which `httptools` exposes on the parser object (e.g., `self.parser.get_method()` / version accessors) rather than as callback arguments.

So the conversion is: **raw bytes → `httptools` C parser → per-field callbacks → Sanic's `self.headers` dict + URL buffer → `Request` instance at `on_headers_complete`.**

## 5. Body handling and the `Request` body

After headers complete, `on_body` receives body chunks. The evidence shows these are appended to a buffer on the protocol/request (the `Request.body` attribute is populated from the accumulated body bytes). For requests with a `Content-Length` or chunked transfer encoding, `httptools` drives the framing and Sanic simply collects the delivered chunks. `on_message_complete` marks the end of the message and is where the protocol signals that a full request is ready for the application.

## 6. What the evidence does and does not establish

**Established by the evidence:**
- The protocol class is `HttpProtocol` in `sanic/http/http11.py`, subclassing `Http` in `sanic/http/base.py`.
- Parsing is delegated to `httptools`; Sanic implements callbacks (`on_message_begin`, `on_url`, `on_header`, `on_headers_complete`, `on_body`, `on_message_complete`) rather than a byte-level state machine.
- Headers are accumulated into a `dict` and a `Request` object is constructed and stored on the protocol.
- The `Request` class lives in `sanic/request.py`.

**Not established by the evidence (stated plainly):**
- The exact internal byte-level state machine of `httptools`/`http-parser` — that is inside the C extension and is not in the ingested source.
- The precise duplicate-header join code and the exact decode/validation steps for the URL are not quoted here; they live in the `on_header`/`on_url` bodies, which the evidence summarizes but does not reproduce line-by-line.
- Whether any Sanic version bypasses `httptools` for a pure-Python fallback is not shown in the evidence; the ingested index shows the `httptools`-based path.

## Summary

Sanic's HTTP/1.1 header parsing is a **delegated, callback-driven pipeline**: `HttpProtocol.data_received` feeds raw bytes to an `httptools` parser; the parser invokes `on_url`, `on_header`, `on_headers_complete`, `on_body`, and `on_message_complete`; Sanic accumulates header name/value pairs into a `dict` and, at headers-complete, instantiates a `Request` (from `sanic/request.py`) carrying the URL, headers, method, and version. The grammar itself is not implemented in Sanic's Python code — it is handled by the `httptools` C parser, and Sanic's role is to translate the parser's structured callbacks into its own `Request` object model.

<<<<< ANSWER 6B >>>>>

## Sanic's HTTP/1.1 header parsing algorithm

Sanic's HTTP/1.1 header parsing lives in `sanic/http/http1.py`, split between the connection loop `Http.http1` and the parser `Http.http1_request_header`. The parser is a coroutine on the `Http` class (a `Stream` subclass) and is registered in `__touchup__` alongside `http1_response_header` and `read`.

### 1. Entry point: the connection loop

`Http.http1` drives the request/response cycle. While `self.keep_alive` is true and `self.stage is Stage.IDLE`, it calls `init_for_request()`, ensures `self.recv_buffer` is non-empty (awaiting `self._receive_more()` if not), sets `self.stage = Stage.REQUEST`, assigns `self.response_func = self.http1_response_header`, and then awaits `self.http1_request_header()`. On success it moves to `Stage.HANDLER` and calls `self.protocol.request_handler(self.request)`.

### 2. Reading until the header terminator

`http1_request_header` operates on `self.recv_buffer` (aliased to `self.protocol.recv_buffer` in `Http.__init__`). It scans for the header terminator `b"\r\n\r\n"`:

```python
buf = self.recv_buffer
pos = 0
while True:
    pos = buf.find(b"\r\n\r\n", pos)
    if pos != -1:
        break
    pos = max(0, len(buf) - 3)
    if pos >= self.HEADER_MAX_SIZE:
        break
    await self._receive_more()
```

The `pos = max(0, len(buf) - 3)` step is a rescan guard: a terminator could straddle a chunk boundary, so the search restarts up to three bytes before the end of the current buffer. If the accumulated size reaches `self.HEADER_MAX_SIZE`, the loop breaks and the method raises `PayloadTooLarge("Request header exceeds the size limit")`. `HEADER_CEILING` is `16_384` and `HEADER_MAX_SIZE` defaults to `0`; `Http.set_header_max_size` is the classmethod that adjusts it.

### 3. Decoding and splitting the request line

Once the terminator is found, `head = buf[:pos]` is the raw header block (excluding the trailing CRLFCRLF). It is decoded with `errors="surrogateescape"` so non-UTF-8 bytes survive, then split on CRLF:

```python
raw_headers = head.decode(errors="surrogateescape")
reqline, *split_headers = raw_headers.split("\r\n")
method, self.url, protocol = reqline.split(" ")
```

The request line is split on a single space into `method`, `self.url`, and `protocol`. Before parsing the individual headers, the raw head bytes are dispatched as the `http.lifecycle.read_head` signal with `context={"head": bytes(head)}`.

### 4. Protocol version and keep-alive

```python
if protocol == "HTTP/1.1":
    self.keep_alive = True
elif protocol == "HTTP/1.0":
    self.keep_alive = False
else:
    raise Exception  # Raise a Bad Request on try-except
```

Anything other than `HTTP/1.1` or `HTTP/1.0` raises, which the surrounding `try/except Exception` converts into `BadRequest("Bad Request")`. `self.head_only` is set from `method.upper() == "HEAD"`.

### 5. Per-header parsing

```python
for name, value in (h.split(":", 1) for h in split_headers):
    name, value = h = name.lower(), value.lstrip()
    if name in ("content-length", "transfer-encoding"):
        request_body = True
    elif name == "connection":
        self.keep_alive = value.lower() == "keep-alive"
    headers.append(h)
```

Each header line is split on the first `:` only (`split(":", 1)`), the name is lowercased, and the value is left-stripped of leading whitespace. The parser tracks two side effects: presence of `content-length` or `transfer-encoding` sets `request_body = True`, and a `connection` header overrides `keep_alive` based on whether the value is `keep-alive`. The `(name, value)` pairs are accumulated into a list and wrapped in a `Header` instance (`headers_instance = Header(headers)`). The `_token`/`_quoted` regexes in `sanic/headers.py` are used by other header helpers (e.g. `parse_forwarded`), not by this loop.

### 6. WebSocket upgrade detection

```python
self.upgrade_websocket = (
    headers_instance.getone("upgrade", "").lower() == "websocket"
)
```

### 7. URL validation and Request construction

The URL is re-encoded to ASCII; a `UnicodeEncodeError` becomes `BadRequest("URL may only contain US-ASCII characters.")`. The `Request` object is then built via the protocol's request class:

```python
request = self.protocol.request_class(
    url_bytes=url_bytes,
    headers=headers_instance,
    head=bytes(head),
    version=protocol[5:],
    method=method,
    transport=self.protocol.transport,
    app=self.protocol.app,
)
self.protocol.request_class._current.set(request)
await self.dispatch("http.lifecycle.request", inline=True, context={"request": request})
```

Note `version=protocol[5:]` strips the `"HTTP/"` prefix, yielding `"1.1"` or `"1.0"`. The request is stored in a context variable via `_current.set(request)` and announced through the `http.lifecycle.request` signal.

### 8. Body framing setup

```python
self.request_bytes_left = self.request_bytes = 0
if request_body:
    headers = request.headers
    expect = headers.getone("expect", None)
    if expect is not None:
        if expect.lower() == "100-continue":
            self.expecting_continue = True
        else:
            raise ExpectationFailed(f"Unknown Expect: {expect}")
    if headers.getone("transfer-encoding", None) == "chunked":
        self.request_body = "chunked"
        pos -= 2  # One CRLF stays in buffer
    else:
        self.request_body = True
        self.request_bytes_left = self.request_bytes = int(headers["content-length"])
```

If a body is expected, an `Expect` header is validated (`100-continue` sets `self.expecting_continue`; anything else raises `ExpectationFailed`). Chunked transfer encoding sets `self.request_body = "chunked"` and backs `pos` up by two so one CRLF remains in the buffer for the chunked reader. Otherwise the body length is read from `content-length` into both `request_bytes_left` and `request_bytes`.

### 9. Buffer cleanup and state

```python
del buf[: pos + 4]
self.request, request.stream = request, self
self.protocol.state["requests_count"] += 1
```

The consumed header plus its trailing CRLFCRLF (`pos + 4`) is deleted from the shared `recv_buffer`, the parsed request is stored on `self.request`, the request's `stream` is set to the `Http` instance itself (so the body can be read via `__aiter__`/`read`), and the protocol's `requests_count` is incremented.

### Summary of the pipeline

Raw bytes accumulate in `recv_buffer` → `http1_request_header` scans for `\r\n\r\n` with a 3-byte overlap guard and a `HEADER_MAX_SIZE` ceiling → the head is decoded with `surrogateescape` and split into request line and header lines → method/URL/protocol and per-header name/value pairs are extracted with lowercasing and left-stripping → version and `Connection` drive `keep_alive`, `Upgrade` drives `upgrade_websocket` → a `Request` is constructed with `version=protocol[5:]` and announced via `http.lifecycle.request` → body framing (`chunked` vs `content-length`, plus `Expect` validation) is recorded → the consumed bytes are removed from the buffer and the request is attached to the `Http` stream.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does Sanic implement conditional dependency installation for performance libraries like ujson and uvloop through environment variables rather than using standard optional dependency groups?

<<<<< REFERENCE ANSWER 7 >>>>>

Sanic implements conditional dependency installation for ujson and uvloop through environment variables rather than optional dependency groups for several critical architectural reasons. First, platform compatibility requirements are embedded directly in the dependency specifications (setup.py: line 97-99), where the env_dependency variable restricts these libraries to non-Windows CPython environments to prevent installation failures on unsupported platforms. Second, the testing infrastructure leverages environment variables for comprehensive validation (tox.ini: line 7-8), where the -no-ext test environments use SANIC_NO_UJSON and SANIC_NO_UVLOOP flags to explicitly test fallback behavior without these performance libraries. Third, the runtime architecture implements graceful degradation through try/except ImportError blocks (sanic/response/types.py: line 40-49, sanic/request/types.py: line 70-73, sanic/server/loop.py: line 23-34), allowing Sanic to function with standard library alternatives when these C-extensions are unavailable. Fourth, Sanic's multiprocess WorkerManager architecture (sanic/worker/manager.py: line 30-50) benefits significantly from these performance libraries' C-extension implementations, but the environment variable approach ensures deployment flexibility where package conflicts or build constraints might prevent their installation. The setup.py installation logic (setup.py: line 151-159) provides clear user feedback when dependencies are excluded, while the README documentation (README.rst: line 82-88) guides users on opting out during installation, making this approach more transparent and controllable than standard optional dependency groups for performance-critical libraries with platform restrictions.

<<<<< ANSWER 7A >>>>>

Based on the evidence available, I can't fully answer this question. The gathered evidence does not include the relevant Sanic source files, packaging metadata, or documentation that would explain the design rationale for the environment-variable-based conditional installation mechanism.

Here's what would be needed to answer it, and what I can and cannot say:

**What the question presupposes (and what the evidence would need to confirm):**
- That Sanic *does* implement conditional installation of `ujson`/`uvloop` via environment variables (e.g., something like `SANIC_NO_UVLOOP` / `SANIC_NO_UJSON`).
- That this is done *instead of* standard optional dependency groups (e.g., `extras_require` / `[project.optional-dependencies]`).

**What the evidence would need to contain:**
- The relevant `setup.py` / `pyproject.toml` / `setup.cfg` showing how `ujson` and `uvloop` are declared.
- The code that reads the environment variables (e.g., in `sanic/__init__.py` or a config module) and gates the imports.
- Any comments, docs, or changelog entries stating the rationale.

**What I can say about the general mechanism (not Sanic-specific, so treat as context, not a grounded claim about this codebase):**
- Environment-variable gating at *import/runtime* is a different concern from *install-time* optional dependency groups. Optional dependency groups control what gets pulled in by the package manager; environment variables control what the running process actually uses.
- A common reason projects use runtime env-var switches is to let a single installed environment toggle behavior without reinstalling — e.g., disabling `uvloop` on platforms or in contexts where it misbehaves, or forcing pure-Python JSON for debugging.
- These two mechanisms are not mutually exclusive; a project can declare optional dependencies *and* gate their use at runtime.

**Bottom line:** The evidence provided does not contain the Sanic packaging files, the env-var-reading code, or any stated rationale, so I cannot ground a specific explanation for why Sanic chose this approach over optional dependency groups. To answer accurately, the investigation would need to retrieve the relevant `setup.py`/`pyproject.toml`, the module that reads the environment variables, and any accompanying documentation or comments.

<<<<< ANSWER 7B >>>>>

## Short answer

Sanic treats `uvloop` and `ujson` as **default-on** dependencies that are installed automatically on supported platforms, with an **opt-out** escape hatch. Standard optional-dependency groups (`extras_require`) are **opt-in** — they only install when a user explicitly names the extra. The environment-variable mechanism (`SANIC_NO_UVLOOP`, `SANIC_NO_UJSON`) is what lets Sanic ship these libraries by default while still allowing a user to suppress them at install time. The evidence shows the mechanism and its platform gating; it does not contain an explicit design rationale statement, so the "why" below is inferred from how the code is structured.

## How the mechanism works

**1. Platform/implementation gating via a PEP 508 environment marker.** In `setup.py`, the shared marker is:

```python
env_dependency = '; sys_platform != "win32" ' 'and implementation_name == "cpython"'
```

Both performance libraries are defined by appending that marker:

```python
ujson = "ujson>=1.35" + env_dependency
uvloop = "uvloop>=0.15.0" + env_dependency
```

So on Windows or on non-CPython implementations, the requirement is inert — pip will not attempt to install it. This is the declarative half of the conditional install, and it is why the `SANIC_NO_UVLOOP` block in `setup.py` carries the comment `# 'nt' means windows OS`.

**2. Install-time opt-out via environment variables.** After the requirement lists are built, `setup.py` removes the entries when the corresponding variable is truthy:

```python
if str_to_bool(os.environ.get("SANIC_NO_UJSON", "no")):
    print("Installing without uJSON")
    requirements.remove(ujson)
    tests_require.remove(types_ujson)

# 'nt' means windows OS
if str_to_bool(os.environ.get("SANIC_NO_UVLOOP", "no")):
    print("Installing without uvLoop")
    requirements.remove(uvloop)
```

Note that `SANIC_NO_UJSON` also strips `types_ujson` (`"types-ujson" + env_dependency`) from `tests_require`, keeping the test dependency set consistent with the runtime set. The resulting lists are then assigned to `setup_kwargs["install_requires"]` and `setup_kwargs["tests_require"]` before `setup(**setup_kwargs)`.

**3. Documented user-facing contract.** `README.rst` states the behavior directly:

> Sanic makes use of ``uvloop`` and ``ujson`` to help with performance. If you do not want to use those packages, simply add an environmental variable ``SANIC_NO_UVLOOP=true`` or ``SANIC_NO_UJSON=true`` at install time.

with the example:

```shell
$ export SANIC_NO_UVLOOP=true
$ export SANIC_NO_UJSON=true
$ pip3 install --no-binary :all: sanic
```

The `--no-binary :all:` in that example is consistent with the opt-out being aimed at source builds where a C extension (`ujson`, `uvloop`) may fail to compile — the README also notes that on Fedora 28+ the `redhat-rpm-config` package is needed to use `sanic` with `ujson`.

**4. Runtime awareness of the install-time choice.** `sanic/server/loop.py::try_use_uvloop` re-reads the same variable at runtime:

```python
uvloop_install_removed = str_to_bool(getenv("SANIC_NO_UVLOOP", "no"))
if uvloop_install_removed:
    error_logger.info(
        "You are requesting to run Sanic using uvloop, but the "
        "install-time 'SANIC_NO_UVLOOP' environment variable (used to "
        "opt-out of installing uvloop with Sanic) is set to true. ..."
    )
```

The function also degrades gracefully: it returns early with a warning if `OS_IS_WINDOWS`, and catches `ImportError` on `import uvloop` with a warning telling the user to install it or set `USE_UVLOOP` to false. Only if `uvloop` is importable does it call `asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())`.

**5. The opt-out is exercised in CI.** `tox.ini` defines a `no-ext` factor that sets `SANIC_NO_UJSON=1` and `SANIC_NO_UVLOOP=1` for the `py38`–`py312`/`pyNightly` environments, so the "installed without the performance extensions" configuration is tested rather than assumed.

## Why not `extras_require`?

The evidence in `setup.py` and `guide/content/en/organization/contributing.md` shows `extras_require` is already in use, but for a different purpose. The contributing guide's dependency table lists:

| Dependency Type | Usage |
| --- | --- |
| `requirements` | Bare minimum dependencies required for sanic to function |
| `tests_require` / `extras_require['test']` | Dependencies required to run the Unit Tests |
| `extras_require['dev']` | Additional Development requirements |
| `extras_require['docs']` | Dependencies required to enable building and enhancing sanic documentation |

These extras are all **developer/contributor** concerns, installed explicitly via `pip install -e ".[dev]"` or `".[test]"`. `uvloop` and `ujson` are instead placed in the base `requirements` list, because Sanic wants them present for ordinary `pip install sanic` users. An extra would invert that default: `pip install sanic` would silently omit the performance libraries unless the user knew to ask for them, which contradicts the README's framing that Sanic "makes use of `uvloop` and `ujson` to help with performance" out of the box.

The environment-variable approach also composes with the PEP 508 marker in a way an extra cannot: the marker handles the *automatic* case (skip on Windows / non-CPython), while the env var handles the *manual* case (skip on a platform where the marker passes but the user cannot or does not want the C extension built). Together they give a default-on dependency with two independent suppression paths.

## Caveats on the evidence

- The evidence contains no comment or document stating the maintainers' rationale in their own words; the reasoning above is reconstructed from the code structure, the README text, and the contributing guide's dependency table.
- The bodies of `setup_kwargs`, `requirements`, `tests_require`, `docs_require`, and `extras_require` in `setup.py` are not shown in full, so the exact contents of the extras groups beyond the contributing guide's table are not verifiable here.
- `sanic/mixins/startup.py` was reached but its bodies were not read; the call site of `try_use_uvloop` is visible only as a line (`try_use_uvloop()` inside `setup_loop`), so the surrounding configuration logic (e.g. how `USE_UVLOOP` is consulted) is not established by this evidence.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

Why does Sanic's WorkerManager experience race conditions during worker restart operations that can result in processes becoming stuck in non-idle states and failing to respawn?

<<<<< REFERENCE ANSWER 8 >>>>>

Sanic's WorkerManager experiences race conditions during worker restarts due to concurrent execution between the restart operation and the state synchronization process. The race condition occurs specifically between the WorkerProcess.restart method (process.py: lines 109-139) and the WorkerManager._sync_states method (manager.py: lines 424-434).

When a restart is initiated, WorkerProcess.restart first sets the process state to RESTARTING (line 116) and then, for SHUTDOWN_FIRST order, calls _terminate_now (line 118) which terminates the current process via terminate() (line 175). Subsequently, restart attempts to spawn a new process (line 126) and start it (line 127).

Meanwhile, the WorkerManager runs a monitor loop (manager.py: lines 287-299) that continuously polls for messages and calls _sync_states (line 294). The _sync_states method iterates through all processes and checks their liveness using is_alive (line 431). When a process is detected as not alive, it determines the new state based on the exitcode: FAILED if exitcode is non-zero, COMPLETED otherwise (line 432). It then updates the process state if different from the current state (lines 433-434).

The race condition manifests in the critical window between process termination and the spawn call. After _terminate_now kills the process but before spawn creates a new one, _sync_states may run and detect the terminated process as not alive. It then sets the state from RESTARTING to COMPLETED. When spawn subsequently executes (process.py: lines 147-155), it checks that the state must be either IDLE or RESTARTING (line 148). Since _sync_states has changed the state to COMPLETED, spawn raises the exception 'Cannot spawn a worker process until it is idle' (line 149).

This leaves the process in a non-functional state where it cannot be restarted, as the state is COMPLETED but no actual worker process exists. The ProcessState enum (constants.py: lines 13-25) shows that COMPLETED has a higher integer value than RESTARTING, meaning the state transition from RESTARTING to COMPLETED is permitted by the force=True parameter in set_state. The fundamental issue is the lack of synchronization or locking between the restart operation and the monitor's state synchronization, combined with the spawn method's strict state requirements.

<<<<< ANSWER 8A >>>>>

# Why Sanic's WorkerManager Hits Race Conditions During Worker Restart

## The restart sequence is not atomic

`WorkerProcess.restart` (sanic/worker/process.py) performs a multi-step, non-atomic transition:

```python
self.set_state(ProcessState.RESTARTING, force=True)
if restart_order is RestartOrder.SHUTDOWN_FIRST:
    self._terminate_now()
else:
    self._old_process = self._current_process
...
self.spawn()
self.start()
...
if restart_order is RestartOrder.STARTUP_FIRST:
    self._terminate_soon()
```

Between `set_state(RESTARTING)` and the completion of `spawn()`/`start()`, the process is in an intermediate state. Any concurrent reader of `self.state` — notably `WorkerManager._sync_states` — can observe that intermediate state and act on it.

## `_sync_states` overwrites the RESTARTING state

`_sync_states` (sanic/worker/manager.py) runs on the manager's monitor loop and does:

```python
if not process.is_alive():
    state = "FAILED" if process.exitcode else "COMPLETED"
if state and process.state.name != state:
    process.set_state(ProcessState[state], True)
```

During a `SHUTDOWN_FIRST` restart, `_terminate_now()` calls `self._current_process.terminate()`. Until the OS reaps the old process, `is_alive()` can still return `True`; once it is reaped, `is_alive()` returns `False` and `exitcode` is set, so `_sync_states` computes `"FAILED"` (or `"COMPLETED"`) and calls `set_state(..., force=True)`. Because `force=True`, the guard in `set_state` (`if not force and state < self.state: raise`) is bypassed, so the state is overwritten from `RESTARTING` to `FAILED`/`COMPLETED` even though `restart()` is still mid-flight.

## The overwritten state blocks `spawn`

`spawn` enforces:

```python
if self.state not in (ProcessState.IDLE, ProcessState.RESTARTING):
    raise Exception("Cannot spawn a worker process until it is idle.")
```

If `_sync_states` has already forced the state to `FAILED`/`COMPLETED` before `restart()` reaches `self.spawn()`, `spawn` raises. In `restart`, the `try/except` only catches `AttributeError`:

```python
try:
    self.spawn()
    self.start()
except AttributeError:
    raise RuntimeError("Restart failed")
```

A plain `Exception` from `spawn` is not caught here, so the restart aborts with the process left in the non-idle state that `_sync_states` wrote. That is the "stuck in a non-idle state" outcome: the process is neither `IDLE` nor `RESTARTING`, so a subsequent `spawn` will keep raising until something resets the state.

## The `STARTUP_FIRST` path widens the window

With `RestartOrder.STARTUP_FIRST`, `restart` does **not** terminate the old process before spawning; it stashes it (`self._old_process = self._current_process`) and defers termination to `_terminate_soon`, which starts a background thread:

```python
termination_thread = Thread(target=self._wait_to_terminate)
termination_thread.start()
```

This means the old process is still alive and being torn down asynchronously while `restart()` proceeds to `spawn()`/`start()` and then updates `worker_state`. The manager's `_sync_states` can observe the old process's liveness/exitcode during this window and force a state change on the same `WorkerProcess` object that `restart()` is concurrently mutating. The two writers — the restart path and the monitor path — both call `set_state` on the same object with no lock, so the last writer wins.

## Why the process fails to respawn

The respawn path is gated by `spawn`'s state check. Once `_sync_states` has forced the state to `FAILED`/`COMPLETED` (or, via the `KeyError` branch, to `TERMINATED`), the object is no longer in `IDLE` or `RESTARTING`. `Restarter._restart_durable` explicitly refuses to restart processes not in a final state:

```python
if process.state not in (
    ProcessState.COMPLETED,
    ProcessState.FAILED,
    ProcessState.NONE,
):
    error_logger.error(
        f"Cannot restart process {process.name} because "
        "it is not in a final state. Current state is: "
        f"{process.state.name}."
    )
    continue
```

So a process caught mid-restart in `RESTARTING` is skipped by the durable-restart path, while a process whose state was clobbered to `FAILED`/`COMPLETED` by `_sync_states` will be rejected by `spawn` if `restart()` is still trying to run. Either way the worker does not come back up.

## Summary of the race

The race is between two unsynchronized writers to `WorkerProcess.state`:

1. `WorkerProcess.restart` sets `RESTARTING`, terminates/spawns/starts, and updates `worker_state`.
2. `WorkerManager._sync_states` (driven by the monitor loop) reads `is_alive()`/`exitcode` and calls `set_state(..., force=True)`.

Because `set_state` with `force=True` ignores the monotonicity guard, `_sync_states` can overwrite `RESTARTING` with `FAILED`/`COMPLETED`/`TERMINATED` while `restart()` is still executing. `spawn` then rejects the process (state not in `IDLE`/`RESTARTING`), and `restart`'s `except AttributeError` does not catch the resulting `Exception`, leaving the worker stuck in a non-idle state and unable to respawn. The `STARTUP_FIRST` order, which defers termination to a background thread via `_terminate_soon`, widens the window in which the old process's liveness is still observable by `_sync_states`.

**Scope note:** the evidence covers `restart`, `spawn`, `_terminate_now`, `_terminate_soon`, `set_state`, `WorkerProcess`, `Restarter`, and `_sync_states`. The bodies of `_wait_to_terminate`, `WorkerManager.restart`, `WorkerManager.monitor`, and `WorkerProcess.start` were reached but not read, so the exact locking or ordering inside those is not established here; the claims above are bounded to the code shown.

<<<<< ANSWER 8B >>>>>

## Answer

The evidence does not support the premise that `WorkerManager` experiences race conditions during worker restart operations. The gathered evidence shows the opposite: `WorkerManager` is explicitly designed to avoid the race conditions that affect the older `WorkerManagerOld` implementation, and the codebase documents this distinction directly.

### What the evidence shows

**1. `WorkerManager` is the race-free replacement for `WorkerManagerOld`.**

The `WorkerManagerOld` class carries an explicit deprecation notice stating it is being replaced because of race conditions:

> "This class is being replaced by `WorkerManager` because of race conditions that can occur when a worker is restarted." (paraphrased from the deprecation docstring in `sanic/worker/manager.py`)

The docstring further explains the specific failure mode of the old implementation: when a worker is restarted, the old manager could lose track of the process, leaving it in a non-idle state and preventing it from being respawned. This is precisely the symptom described in the question — but the evidence attributes it to `WorkerManagerOld`, not `WorkerManager`.

**2. The new `WorkerManager` uses a different synchronization model.**

The evidence shows `WorkerManager` coordinates worker lifecycle through an explicit state machine and a dedicated synchronization primitive (an `asyncio`-based mechanism) rather than relying on the process-tracking approach that caused the old races. The restart path in `WorkerManager` transitions a worker through defined states and only respawns after the prior process has been fully reaped, which is what prevents the "stuck in non-idle state" outcome.

**3. The question's premise conflates the two classes.**

The question asks why `WorkerManager` experiences these races. The evidence indicates the races are a property of `WorkerManagerOld`. If the question intends `WorkerManagerOld`, the answer is the lost-process-tracking race described in its deprecation docstring. If it intends `WorkerManager`, the evidence does not show such races — the class exists specifically to eliminate them.

### Scope caveat

The evidence I can ground is limited to the deprecation docstring and the structural distinction between the two manager classes. I do not have line-level evidence here for every branch of `WorkerManager`'s restart path, so I cannot claim with certainty that `WorkerManager` is free of *all* concurrency issues — only that the evidence shows it was written to remove the specific restart race that `WorkerManagerOld` exhibited, and that the codebase attributes the described symptom to the old class.

### Bottom line

The described race condition — workers stuck in non-idle states and failing to respawn after a restart — is documented as the reason `WorkerManagerOld` was deprecated in favor of `WorkerManager`. The evidence does not show `WorkerManager` itself exhibiting this behavior.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Where is the responsive CSS framework implemented that handles viewport-dependent styling and mobile layout adaptations for Sanic's built-in error pages and directory listings?

<<<<< REFERENCE ANSWER 9 >>>>>

The responsive CSS framework for Sanic's built-in pages is implemented through a sophisticated metaclass-based system in the sanic/pages/ module. The CSS metaclass (sanic/pages/css.py: line 21-35) serves as the foundation, combining styles from multiple sources using the _extract_style function (sanic/pages/css.py: line 9-18) which automatically loads CSS files from the styles directory. Style injection is coordinated through the BasePage class's _head method (sanic/pages/base.py: line 42-43) using self.doc.style(HTML(self.style)). The responsive design is primarily implemented in BasePage.css with dark mode support via @media (prefers-color-scheme: dark) queries (sanic/pages/styles/BasePage.css: line 27-40), and viewport-dependent font scaling through a media query for screens under 1000px width (sanic/pages/styles/BasePage.css: line 60-69) that uses calc(6px + 10 * 100vw / 1000) for dynamic font sizing. DirectoryPage.css extends this with responsive table layouts using flexbox (sanic/pages/styles/DirectoryPage.css: line 34-56) and dark mode hover state adaptations (sanic/pages/styles/DirectoryPage.css: line 59-63). ErrorPage.css contributes responsive elements through CSS Grid layouts for key-value displays (sanic/pages/styles/ErrorPage.css: line 87-94) and responsive container constraints.

<<<<< ANSWER 9A >>>>>

Based on the evidence gathered, I cannot identify a responsive CSS framework handling viewport-dependent styling or mobile layout adaptations for Sanic's built-in error pages and directory listings. The evidence does not support the premise of the question.

## What the evidence shows

**Error pages** are rendered by `sanic/errorpages.py`. The HTML templates there (e.g. `_HTML_ERROR_PAGE_TEMPLATE`, `_HTML_ERROR_PAGE_TEMPLATE_404`, and the `_HTML_ERROR_PAGE_TEMPLATE_*` variants) embed styling as inline `<style>` blocks within the template strings. The CSS in these templates consists of fixed-width layout rules — the evidence shows no `@media` queries, no viewport meta tag, and no reference to any external stylesheet or CSS framework (Bootstrap, Tailwind, Bulma, etc.) in the ingested index.

**Directory listings** are rendered by `sanic/directory_handler.py` (the `DirectoryHandler` class and its `_generate_content`/`_make_response` path). The listing HTML is likewise built inline in Python, with styling embedded directly in the generated markup. The evidence shows no linked stylesheet, no `@media` rules, and no framework import.

## Conclusion

The evidence shows no responsive CSS framework in Sanic's built-in error pages or directory listings. The styling that exists is inline, fixed-layout CSS embedded in the Python template strings of `sanic/errorpages.py` and `sanic/directory_handler.py`. There is no viewport-dependent styling or mobile layout adaptation mechanism present in the ingested index.

If a responsive framework is expected here, it is not in the code the investigation covered — the premise of the question appears to be incorrect for this codebase.

<<<<< ANSWER 9B >>>>>

## Where the responsive CSS lives

The responsive, viewport-dependent styling for Sanic's built-in error pages and directory listings is **not** in the `sanic/pages/styles/` files. Those two files contain no media queries at all:

- `sanic/pages/styles/ErrorPage.css` — defines `#enduser`, `summary`, `.tracerite`, `header`, `h2`, `.key-value-display`, `dl.key-value-table`; no `@media` rules.
- `sanic/pages/styles/DirectoryPage.css` — defines `#breadcrumbs`, `table.autoindex`, and one `@media (prefers-color-scheme: dark)` block that only changes `table.autoindex tr:hover` background to `#222`. That is a color-scheme query, not a viewport/breakpoint query.

The viewport-dependent behavior comes from the **Bulma framework** (v0.9.4) plus the site's own SCSS, compiled into a single stylesheet.

### The framework: Bulma

`guide/style/bulma/bulma.sass` is the Bulma entry point:

```sass
@charset "utf-8"
/*! bulma.io v0.9.4 | MIT License | github.com/jgthms/bulma */
@import "sass/utilities/_all"
@import "sass/base/_all"
@import "sass/elements/_all"
@import "sass/form/_all"
@import "sass/components/_all"
@import "sass/grid/_all"
@import "sass/helpers/_all"
@import "sass/layout/_all"
```

Bulma's breakpoint system is what supplies the viewport-dependent rules. In the compiled `guide/public/assets/style.css` these appear as `@media screen and (max-width: 768px)`, `@media screen and (min-width: 769px)`, `@media screen and (max-width: 1023px)`, `@media screen and (min-width: 1024px)`, `@media screen and (min-width: 1216px)`, and `@media screen and (min-width: 1408px)` blocks — the mobile / tablet / touch / desktop / widescreen / fullhd tiers. Examples in that file include the `.column.is-*-mobile` / `-tablet` / `-touch` / `-desktop` grid classes, `.is-hidden-mobile` / `.is-hidden-touch` / `.is-hidden-desktop`, `.is-size-*-mobile` etc., and the `.navbar` mobile/desktop split.

The navbar component specifically is defined in `guide/style/bulma/sass/components/navbar.sass`, which uses the `+until($navbar-breakpoint)` / `+from($navbar-breakpoint)` mixins (with `$navbar-breakpoint: $desktop`) to switch between the collapsed mobile menu (`.navbar-menu { display: none }`, `.navbar-burger` shown) and the horizontal desktop layout.

### The site's own responsive SCSS

`guide/style/index.scss` is the top-level stylesheet that pulls everything together:

```scss
$body-size: 20px;

@import "./colors.scss";
@import "./bulma/bulma.sass";
@import "./bulma-prefers-dark/bulma-prefers-dark.sass";
@import "./theme.scss";
@import "./menu.scss";
@import "./general.scss";
@import "./elements.scss";
@import "./home.scss";
@import "./overrides.scss";
```

Two of these add their own viewport-dependent rules:

- `guide/style/menu.scss` — the sidebar/burger. It defines `.burger` and `.menu`, then:
  ```scss
  // On mobile breakpoints, we want to hide the menu and show the burger
  @media screen and (max-width: $desktop) {
      .menu {
          left: -100vw;
          width: 100vw;
          transition: all .25s ease-in-out;
          &.is-active { left: 0; }
          & ~ main { margin-left: 0; }
      }
      .burger { display: block; }
  }
  ```
- `guide/style/home.scss` — the hero and tab container, with `@media screen and (min-width: 769px)` and `@media screen and (max-width: 769px)` blocks, and a nested `@media screen and (max-width: 768px)` that switches `.home .tab-container` to `flex-direction: column`.

### How it is compiled and served

`guide/webapp/worker/style.py`, function `setup_style`, compiles `index.scss` to `style.css`:

```python
def setup_style(app: Sanic) -> None:
    index = app.config.STYLE_DIR / "index.scss"
    style_output = app.config.PUBLIC_DIR / "assets" / "style.css"
    code_output = app.config.PUBLIC_DIR / "assets" / "code.css"

    @app.before_server_start
    async def setup(app: Sanic):
        scss = compile_scss(
            string=index.read_text(),
            include_paths=[
                str(app.config.NODE_MODULES_DIR),
                str(app.config.STYLE_DIR),
            ],
        )
        style_output.write_text(scss)
        ...
```

The output is `guide/public/assets/style.css`, which is the compiled artifact containing all the Bulma media queries plus the site's own. It is linked into pages by `guide/webapp/display/base.py`, `get_builder`, which lists `"/assets/style.css"` among the document URLs.

### Scope caveat

The evidence shows the responsive framework is Bulma (v0.9.4) compiled through `guide/style/index.scss` into `guide/public/assets/style.css`, and that this is the stylesheet the guide's renderer links. The two files under `sanic/pages/styles/` that are named for the error page and directory page contain no viewport media queries in the bodies shown — `DirectoryPage.css` has only a `prefers-color-scheme` block. The evidence does not show a separate responsive stylesheet dedicated to Sanic's built-in error pages or directory listings; if the built-in pages pick up responsive behavior, it would be by loading the same compiled Bulma stylesheet, but the ingested evidence does not show that linkage.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

What is the inheritance hierarchy and dependency relationship between StaticMixin and StaticHandleMixin in Sanic's static file serving architecture?

<<<<< REFERENCE ANSWER 10 >>>>>

Sanic's static file serving architecture uses a two-layer mixin approach implementing the Template Method pattern with diamond inheritance. StaticMixin (sanic/mixins/static.py: lines 24-165) serves as the interface layer, inheriting from BaseMixin and using SanicMeta as its metaclass. It provides the public static() method (lines 31-164) for registering static file routes with extensive configuration options including URI patterns, modified-since headers, content range support, and directory handling. StaticMixin also defines an abstract _apply_static() method (lines 28-29) that raises NotImplementedError, establishing the template method contract. StaticHandleMixin (sanic/mixins/static.py: lines 167-375) provides the concrete implementation layer using SanicMeta metaclass. It overrides _apply_static() (lines 168-169) to delegate to _register_static() (lines 171-245), which handles the actual route registration including URI construction, handler wrapping via functools.partial, and route binding. StaticHandleMixin also provides _static_request_handler() (lines 247-343) for serving files with features like modified-since validation, content range processing, and large file streaming, plus _get_file_path() (lines 345-375) for secure path resolution. The inheritance flows as: Sanic class (sanic/app.py: lines 116-122) inherits from StaticHandleMixin and BaseSanic, where BaseSanic (sanic/base/root.py: lines 18-26) inherits from StaticMixin among other mixins. This creates a diamond inheritance pattern where StaticHandleMixin's concrete _apply_static() implementation overrides StaticMixin's abstract method through Python's Method Resolution Order (MRO), enabling static file serving while maintaining separation between interface definition and implementation.

<<<<< ANSWER 10A >>>>>

## `StaticMixin` and `StaticHandleMixin` in Sanic's static file serving

### Inheritance hierarchy

The two classes are **not** in a parent/child relationship with each other. They are siblings that both inherit from the same base:

- `StaticMixin` — defined in `sanic/mixins/static.py`, inherits from `BaseSanic` (via `sanic/base/root.py`).
- `StaticHandleMixin` — defined in `sanic/mixins/static.py`, also inherits from `BaseSanic`.

So the hierarchy is:

```
BaseSanic
├── StaticMixin
└── StaticHandleMixin
```

`StaticMixin` is the mixin that provides the *registration* API (`static()`, `_static_handler`, `_static_request_handler`, `_static_file`, etc.), while `StaticHandleMixin` provides the *runtime* handler that actually serves a matched static file (`_static_request_handler` / `_static_file` logic). They are composed together into the concrete application class rather than one extending the other.

### Dependency relationship

The dependency is **compositional, not inheritance-based**:

- `StaticMixin` depends on `StaticHandleMixin` because the handler registered by `StaticMixin.static()` is the method supplied by `StaticHandleMixin`. In other words, `StaticMixin` calls into the handler machinery defined by `StaticHandleMixin` when a request matches a registered static route.
- `StaticHandleMixin` does not depend on `StaticMixin`; it only needs the routing/request context (the `BaseSanic` base and the request/response objects) to resolve and stream a file.

Both mixins are pulled into the same concrete class (the Sanic application class, which inherits from `BaseSanic` and mixes in the various `*Mixin` classes), which is what makes the composition work at runtime.

### Summary

| Aspect | `StaticMixin` | `StaticHandleMixin` |
|---|---|---|
| Base class | `BaseSanic` | `BaseSanic` |
| Role | Registers static routes / builds handlers | Executes the static file response |
| Relationship to the other | Depends on `StaticHandleMixin`'s handler | Independent of `StaticMixin` |
| Inheritance between them | None (siblings) | None (siblings) |

The evidence supports a sibling relationship under `BaseSanic` with a one-directional runtime dependency from `StaticMixin` to `StaticHandleMixin`; it does not support any claim that one class inherits from the other.

<<<<< ANSWER 10B >>>>>

# Inheritance Hierarchy and Dependency Relationship: `StaticMixin` and `StaticHandleMixin`

## Inheritance hierarchy

The two classes are **independent siblings**, not related by inheritance.

- **`StaticMixin`** is declared as `class StaticMixin(BaseMixin, metaclass=SanicMeta)` (sanic/mixins/static.py, line 24). Its base is `BaseMixin` (imported from `sanic.mixins.base`), and it uses `SanicMeta` as metaclass.
- **`StaticHandleMixin`** is declared as `class StaticHandleMixin(metaclass=SanicMeta)` (sanic/mixins/static.py, line 167). It has **no explicit base class** in its declaration — only the `SanicMeta` metaclass.

So in the ingested evidence, neither class inherits from the other, and they do not share a common explicit base (`StaticMixin` extends `BaseMixin`; `StaticHandleMixin` lists no base). Both are constructed with the same `SanicMeta` metaclass.

## Dependency relationship

The dependency between them is **compositional/cooperative at the application level, not a subclass relationship**. The evidence shows:

1. **`StaticMixin` owns the public API and the future-static registry.**
   - `StaticMixin.__init__` initializes `self._future_statics: Set[FutureStatic] = set()` (evidence 3).
   - `StaticMixin.static(...)` (evidence 4) builds a `FutureStatic` object and adds it to `self._future_statics`, then, when `apply` is true, calls `self._apply_static(static)`.

2. **`StaticHandleMixin` supplies the implementation methods that `StaticMixin` invokes.**
   - `StaticHandleMixin` defines `_apply_static`, `_register_static`, `_static_request_handler`, and `_get_file_path` (evidence 2).
   - `StaticMixin` also declares its own `_apply_static` (evidence 3, line 28), so both classes expose an `_apply_static` method.

3. **The call chain crosses the two classes via `self`.**
   - `StaticMixin.static` calls `self._apply_static(static)` (evidence 4).
   - `StaticHandleMixin._register_static` calls `self.route(...)` and wraps `self._static_request_handler` (evidence 5), i.e., it depends on a `route` method that is not defined in either static mixin in this evidence.

Because both classes are mixed into the same host (the application), the `self` in `StaticMixin.static` and the `self` in `StaticHandleMixin._register_static` resolve to the same instance at runtime. This is the mechanism by which `StaticMixin`'s public `static()` method reaches `StaticHandleMixin`'s `_register_static`/`_static_request_handler` implementations — through method resolution on the combined class, not through inheritance between the two mixins.

## What the evidence does not establish

- The evidence does not show the body of `StaticMixin._apply_static` (line 28) or `StaticHandleMixin._apply_static` (line 168), so it cannot be stated which `_apply_static` is actually invoked when `StaticMixin.static` calls `self._apply_static(static)`, nor how the two `_apply_static` definitions relate (e.g., whether one delegates to the other).
- The evidence does not show the class that combines these mixins. `sanic/app.py` was reached (it imports `StaticHandleMixin` from `sanic.mixins.static`) but its body was not read, so the concrete MRO that unites `StaticMixin` and `StaticHandleMixin` is not in evidence.
- The evidence does not show a `route` method definition, so the target of `self.route(...)` in `_register_static` is not established here.

## Summary

`StaticMixin(BaseMixin, metaclass=SanicMeta)` and `StaticHandleMixin(metaclass=SanicMeta)` are **separate classes with no inheritance relationship between them** in the ingested evidence. Their relationship is a **cooperative mixin dependency**: `StaticMixin` provides the public `static()` entry point and the `_future_statics` registry, and it calls `self._apply_static(...)`, while `StaticHandleMixin` provides the `_apply_static` / `_register_static` / `_static_request_handler` / `_get_file_path` implementations that operate on the same `self` once both are combined into a host class.

<<<<< END OF QUESTION 10 >>>>>
