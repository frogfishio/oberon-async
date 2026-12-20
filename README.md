# Async

`@oberon/async` supplies a cooperative runtime over `@oberon/reactor`.
A caller-owned `Async.Runtime` is one cancellation scope. Programs advance
each task by one explicit step, using integer contexts as continuation
labels. There is no hidden executor, blocking wait, heap or OS dependency.

Pass a live runtime by VAR. Never copy it. Async.Identity returns zero before
the first successful Open, then a positive process-local token. It survives
Shutdown and reopening the same runtime so adapters can clean up collected
operations. Future IDs are unique across runtimes and are never reused.
The token identifies the owner, it does not prove that a future is pending.

## Driving a scope

```oberon
ASSERT(A.Open(rt, 8) = A.Ok);
ASSERT(A.Spawn(rt, 10, child) = A.Ok);
ASSERT(A.Next(rt, 0, step) = A.Ok);
ASSERT(A.Start(rt, future) = A.Ok);
ASSERT(A.Await(rt, step.id, future, 11) = A.Ok);
ASSERT(A.Resolve(rt, future, A.Succeeded, 42) = A.Ok);
ASSERT(A.Next(rt, 1, step) = A.Ok);
ASSERT(A.Complete(rt, step.id, step.outcome, step.value) = A.Ok);
ASSERT(A.Take(rt, child, result) = A.Ok);
ASSERT(A.Shutdown(rt) = A.Ok)
```

Here A aliases Async. Declare step as A.Step and result as A.Result.
All operations take the runtime by VAR first and return an INTEGER. Only
Ok commits new output arguments. Keep output arguments disjoint. Full
indicates capacity or exhausted identity space. Empty means nothing
available yet. Closed means admission stopped or draining finished.
Invalid means invalid arguments, clock regression or a wrong transition.

## Operations

- `Open(rt, capacity)` starts with 1 to 128 combined task and future
  slots in fixed storage. Reopening needs a shut down and drained scope.
  IDs are positive and never reused on the single-threaded target. Keep
  one authoritative runtime. Record assignment copies all state and would
  fork pending work, so never copy a live runtime or share it across threads.
- `Spawn(rt, context, VAR task)` posts a runnable task.
  `Next(rt, now, VAR step)` consumes at most one reactor event and moves
  the task to Running. Supply nondecreasing nanoseconds starting at zero.
  Step.id and context identify the work. Step.future, outcome and value are
  zero unless a future was delivered. Keep per-task turns bounded in the
  caller. Scan costs are bounded by capacity.
- `Yield(rt, task, context)` queues a running task at the tail.
  `Sleep(rt, task, deadline, context)` queues a timer at an absolute
  nonnegative nanosecond deadline. `Complete(rt, task, outcome, value)`
  finishes a running task. Terminal outcomes are Succeeded, Failed and
  Cancelled. The integer value belongs to the application.
- `Start(rt, VAR future)` reserves a Pending future.
  `Resolve(rt, future, outcome, value)` settles it once.
  `Await(rt, task, future, context)` binds one running task to one future.
  Completion before or after Await posts a continuation. Its next dispatch
  consumes the future, including its payload. A second waiter is rejected.
- `Cancel(rt, id)` cancels an unfinished task or future. Cancelling a
  future wakes its waiter. Cancelling a task withdraws its queued event,
  cancels any pending owned future and detaches that future for collection.
  A completion that arrived before task cancellation retains its outcome
  and payload. Cancellation never closes caller-owned OS resources.
- `Status(rt, id)` returns Pending, Runnable, Running, Waiting, Sleeping,
  a terminal outcome or Invalid for an unknown identity. `Active(rt)`
  counts slots, including terminal results pending collection.
- `Take(rt, id, VAR result)` collects an unattached terminal result once,
  freeing its slot. Result contains id, outcome and value. Pending work
  returns Empty, an attached or stale future returns Invalid.
- `Shutdown(rt)` stops admission, cancels all unfinished work and preserves
  every terminal result. It is idempotent. `Drain(rt, VAR result)` removes
  one remaining result per call until Closed. This includes detached
  futures. No result is silently discarded. Drain order is unspecified.
  The initial interface has a single scope per runtime and one future per
  wait. Multi-input waits and nested cancellation groups remain separate.

## Native checks

Run `python3 tests/check.py` with a sibling
`oberon-reactor` checkout. The public client runs unoptimized, optimized
and heap-free. It exercises FIFO yields, sleeping, early and late results,
clock regression, double delivery, stale identities, cross-runtime misuse,
suspended cancellation, shutdown races and exactly-once draining.
