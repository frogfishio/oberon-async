# Async

Use `Async.Structured` for nested scopes and external operations that can
outlive the task waiting for them. The original `Async` interface below
remains available. Each module has its own handles and status constants.

`@oberon/async` supplies a cooperative runtime over `@oberon/reactor`.
A caller-owned `Async.Runtime` is one cancellation scope. Programs advance
each task by one explicit step, using integer contexts as continuation
labels. There is no hidden executor, blocking wait, heap or OS dependency.

Pass a live runtime by VAR. Never copy it. Async.Identity returns zero before
the first successful Open, then a positive process-local token. It survives
Shutdown and reopening the same runtime so adapters can clean up collected
operations. Future IDs are unique across runtimes and are never reused.
The token identifies the owner, it does not prove that a future is pending.

## Getting started

Install [Oberon](https://oberonlang.org) with Gritpack and add the package:

```sh
curl -fsSL https://get.gritpack.org/install/gritpack | sh
export PATH="$HOME/.frogfish/gritpack/bin:$PATH"
gritpack install oberon
oberon new demo
cd demo
gritpack add @oberon/async '=0.1.0'
gritpack add @oberon/stdlib '=1.0.0'
```

## Driving a scope

This heap-free client is also available as `examples/src/Main.ob`:

```oberon
MODULE Main;
IMPORT IO, Console := IO.Console, A := Async;
VAR rt: A.Runtime; step: A.Step; result: A.Result; task, future: INTEGER;
PROCEDURE main(): INTEGER;
BEGIN
  ASSERT(A.Open(rt, 4) = A.Ok);
  ASSERT(A.Spawn(rt, 10, task) = A.Ok);
  ASSERT(A.Next(rt, 0, step) = A.Ok);
  ASSERT(A.Start(rt, future) = A.Ok);
  ASSERT(A.Await(rt, task, future, 11) = A.Ok);
  ASSERT(A.Resolve(rt, future, A.Succeeded, 42) = A.Ok);
  ASSERT(A.Next(rt, 1, step) = A.Ok);
  ASSERT((step.id = task) & (step.context = 11) & (step.value = 42));
  ASSERT(A.Complete(rt, task, A.Succeeded, step.value) = A.Ok);
  ASSERT(A.Take(rt, task, result) = A.Ok);
  ASSERT(result.value = 42);
  ASSERT(A.Shutdown(rt) = A.Ok);
  ASSERT(Console.PrintLine("result 42") = IO.Ok)
RETURN 0 END main;
END Main.
```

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

## Running the tests

```sh
git clone https://github.com/frogfishio/oberon-async
cd oberon-async
gritpack sync
oberon run --member tests
```

The example prints `result 42`. It uses the standard library console and the optimized profile. The library and the separate behavior fixture support heap-free builds.

## License

MIT, copyright Alexander R. Croft, published by Frogfish LLC; see [LICENSE](LICENSE).

## External operations with Async.Structured

The repository client in `tests/external/src/Main.ob` implements a two-byte source,
including a detach that can fail. Import `A := Async.Structured`. Keep one
`A.Context` in place per cooperative driver and pass it by VAR. Never copy a
live context. Copies of handles refer to the same obligation. An old handle
returns Stale after retirement, reuse or a new session. Keep the Producer
private to the adapter. Give the task the Event and a typed result handle.

1. Set Limits and call Open for the root. Count the root in scopes and
   depth. Allow at least one binding and operation. Scopes, bindings and
   the sum of tasks and operations each fit Reactor.MaxCapacity (128).
   Limits control admission. The heap-free context always contains the full
   tables. Full means the selected budget ran out. Exhausted means fresh
   identities ran out. The issuer is process-local and single-threaded.
2. Bind each adapter once. Fork a scope and reserve adapter-owned payload
   and cleanup space. Reserve a unique route within the binding. On refusal
   undo the adapter reservation. Async leaves output handles unchanged.
   Before yielding, either Rollback if nothing escaped or Commit once
   external work exists. After that point even setup failure requires
   cleanup and settlement.
3. Call Check with absolute monotonic nanoseconds immediately before an
   effect. Only Ok allows it. Never is the absent deadline. Cancellation
   already visible at the deadline wins the tie. The first selected stop
   sticks. RequestStop targets one operation. CancelScope covers descendants
   immediately. Drain NextStop for each binding with a work budget. Each
   delivered stop names the exact Producer. The adapter owns any retries.
4. Confirm detach or reap before Settle. Keep committed bytes and cleanup
   diagnostics independently of the outcome. If detach is uncertain, keep
   the operation live and retry cleanup. Settle uses the latest time from
   Check or Next, releases membership and wakes the observer once.
5. Observe reads terminal metadata. Check the destination before consuming
   anything. Retire at typed collection or discard, then release payload
   storage. A short destination allows retry. Busy protects a pending
   operation or a wake awaiting dispatch. A join can precede collection.

When the adapter is ready to consume the payload, use
`TakeResult(ctx, producer, event, result)` to read and retire a receipt in
one operation. Pass the pair returned by the same Reserve. A mismatched
or expired pair returns Stale. An unsettled operation returns Pending.
A terminal receipt with a queued observer returns Busy until dispatch.
Only Ok writes the result and releases the cell. A second take is stale.
Use Observe separately when you need to check sizing or decide whether
to consume. Retire remains available for explicit discard.

For operations with **no per-operation cleanup**, use `CommitLocal` instead
of `Commit`. A persistent connection that owns its socket registration is
one example. Never use this for pending host removal, a child to reap or
any operation that can still write a payload after stopping.

Use `CommitTo(ctx, producer, target, generation)` for a local operation
whose adapter owns a stable record extending `Endpoint`. Supply a non-NIL
target and positive generation. Keep it alive until retirement, including
renewals. Async copies the reference and generation without dereferencing
or freeing it. A local settlement returns both fields. Plain CommitLocal
returns NIL and zero. Only inspect a borrowed target while the binding
and owner are live. Check its type, generation, route and producer.
Discard the borrowed reference after handling the receipt.

`SettleStops(ctx, binding, limit, items, count)` settles a FIFO prefix of
already selected local stops. Supply an array of `Settlement` and a limit
from zero through its length. Invalid limits and stale bindings preserve
the outputs. On Ok only the first count entries are valid. A zero count
can mean an empty queue or a cleanup barrier. Use NextStop for that
barrier. Match each route to its producer with `Matches` before updating
adapter state. The original stop cause wins with reason zero. Waiters
still hold their claims until dispatch. Collect each result normally.
This call advances neither time nor tasks. Charge each settlement to
your turn budget and return to dispatch between batches.

### Renew a local timeout

`RenewTimeout(ctx, scope, deadline, producer, event, result)` consumes
a settled local timeout and starts a fresh operation in the same scope
and binding on the same route. Pass the matching producer and event by
VAR. On Ok the result is the old timeout, including its reason. Both
handles now identify the new live operation. Copies of the old pair
are stale. The route is a lookup key and grants no authority.

Only use this when the adapter can continue without a fallible external
step. The scope must still admit children. The effective deadline is the
earlier of the replacement and inherited deadlines, checked against the
last scheduler time. Never clears only the operation deadline. An already
due replacement returns TimedOut without consuming the receipt. An invalid
deadline or a terminal result other than a local timeout returns Invalid.
A live or reserved operation returns Pending, a queued observer Busy,
a closed scope Closed, and a mismatched pair or scope Stale. Timer and
identity admission failures also preserve both handles and the result.
You can retry or collect normally. Renewal spends one completion credit
in the caller's budget and never pumps timers or dispatches a task.

Spawn queues a first label. Next services up to the given number of maintenance
units and dispatches at most one task. Use the Step only on Ok. End that step
with Await or Finish. A refused transition leaves the step running. Await
supports one observer per event, including JoinEvent. A wait timeout detaches
only that observer. Inspect reports immediate work, the next deadline and
outstanding counts. On Pending service stop queues and continue driving.
Empty means idle, even when waiting on an external source.

Seal ends direct admission. Shutdown requests cancellation from the root.
Continue driving Next and the adapters until Joined. Collect task results
with TakeTask, retire adapter results, Unbind and ReleaseScope from the
leaves up. Close returns Busy while obligations remain and Closed on a
second close. No cleanup step needs another heap allocation.

### Exclusive dispatch

A driver uses `Attach` to reserve a binding and claim dispatch. A second
attachment or ordinary `Next` returns `Busy`. Check `Attached` before
touching external sources. `Drive` with dispatch disabled still advances
timers, cancellation and joins. Finish or suspend a running task before
driving again. `Unbind` releases the claim after all associated operations
have retired.

### Larger operation budgets

Use `P := Async.Paged` and `A := Async.Structured` for many simultaneous
external operations. Call `P.Open(ctx, limits, root)` and `P.Close(ctx)`
around the same structured API. Choose the maximum concurrent operation
count in advance. The first 128 operation cells are inline. Allocate one
additional page for each started block of 128 combined operations and
tasks above 128. Each page includes 128 operation cells and a Reactor
loop for timers. Open reserves the pages before admission. A failed allocation returns
`A.NoSpace` and releases partial storage. Close releases the pages only
after shutdown, complete retirement and unbinding. The paged client
covers allocation refusal, route collisions, deadline capacity and reuse.

Scopes and bindings each retain their 128-entry ceiling. The paged
profile admits up to 127 task slots. Each task and operation can have an
armed deadline simultaneously. Task timers use the inline loop. Operation
timers use the remaining inline slots and then the page loops. Inspect
reports the total in `armed`. Cached subtree minima give constant-time
earliest deadline inspection. Updates visit at most a logarithmic number
of pages and search at most 128 local tickets.

When consecutive timers on one page share a deadline, the context keeps
that page's local minimum separately. Its children stay in the tree.
Every timer turn still compares the inline, tree and separate candidates
by deadline and ticket. Consuming another timer from the run updates only
the local ticket until the deadline changes. If another page wins twice in
a row and still has timers at that deadline, it takes the separate position.
The previous page rejoins the tree. Cancellation and rescheduling
use the same maintenance path. Each promotion costs one budget unit.

Expiration clears the timer and publishes the winning stop together.
Timer pages include the task slots. Operation pages do not. Reuse the
timer page only if both positions share it. The page boundary test
cancels the operation that crosses a page while its neighbors expire.
Settlement keeps FIFO order and stops at external cleanup.

Use `A.Reschedule(ctx, producer, deadline, now)` on a live operation.
The earlier of the requested and inherited deadlines wins. `A.Never`
removes the operation's own deadline. An already selected stop or elapsed
deadline cannot be undone. Moving a timer preserves its place in admission
order for ties across pages. Disarming and arming again gets a new ticket.

Each context indexes its first 128 external pages directly. Higher pages
use 16-way links embedded in pages already supplied by the allocator.
Each extra level consumes four bits of the remaining page number, so a
64-bit index takes at most 13 additional steps. The directory needs no
separate allocations. The deadline tree remains independent. Every lookup
reads the current cell and checks its identity. The directory client
crosses two overflow levels and reuses the last slot after cancellation.
Free operation slots are linked.
Route uniqueness checks only the chain for the selected bucket. Adversarial
collisions can still take linear time. Page storage remains reserved until
close. Use the inline profile for heap-free builds.

`A.OpenPaged` and `A.ClosePaged` are low-level storage hooks. Use the
paired P procedures in applications. A custom allocator must provide fresh,
zero-initialized, exclusively owned pages or NIL. Its matching release
procedure must free exactly the supplied page. Neither callback may reenter
the context or retain aliases.

In `Async.Structured`, `Scope` and `Binding` are handles for a cancellation scope and an adapter binding. `Stop` identifies a stopped route, its cause and producer. `Target` points to an adapter-owned endpoint, and `State` reports driver activity and outstanding work. `Storage` is the page allocation or release callback type. `Unknown` is an outcome value for an operation whose result is unknown.
