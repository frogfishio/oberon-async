# Async · one owner for every completion

Phase 4 · @oberon/async depends on @oberon/reactor. Keep host I/O and clock sampling outside this package. The public surface in `src/Async.ob` already supports futures, cooperative tasks, Sleep, Await, cancellation, result collection and draining. All tasks and unresolved or uncollected futures share 128 slots. A future currently has one waiter.

## Current client

```oberon
IMPORT A := Async;
VAR rt: A.Runtime; s: A.Step; f, t: INTEGER; r: A.Result;
BEGIN
  ASSERT(A.Open(rt, 4) = A.Ok);
  ASSERT(A.Spawn(rt, 0, t) = A.Ok);
  ASSERT(A.Next(rt, 0, s) = A.Ok);
  ASSERT(A.Start(rt, f) = A.Ok);
  ASSERT(A.Await(rt, t, f, 1) = A.Ok);
  ASSERT(A.Resolve(rt, f, A.Succeeded, 42) = A.Ok);
  ASSERT(A.Next(rt, 1, s) = A.Ok);
  ASSERT((s.future = f) & (s.value = 42));
  ASSERT(A.Complete(rt, t, A.Succeeded, s.value) = A.Ok);
  ASSERT(A.Take(rt, t, r) = A.Ok)
```

## Next API in Async

```oberon
PROCEDURE Owner*(VAR rt: Runtime): INTEGER;
PROCEDURE NextDeadline*(VAR rt: Runtime): INTEGER;
PROCEDURE AwaitUntil*(VAR rt: Runtime; task, future, deadline, context: INTEGER): INTEGER;
```

- [ ] Issue a unique owner ID per Open and invalidate it on final drain. Check owner before adapters touch a registration or job. Expose the reactor deadline, −1 when absent. Specify absolute monotonic nanoseconds for the server profile. A ready task requires zero wait regardless of timer state.
- [ ] Add TimedOut and a single completion claim. Schedule the deadline before changing either slot. On failure preserve Running and the unclaimed future. Cancel the losing ticket before enqueueing a completion. First accepted transition wins, including same-tick events. On timeout publish the original future ID so its transport owner can detach without a second delivery.
- [ ] Add a concrete Scope with fixed child IDs, attach-before-launch, cancellation propagation and Join. Add bounded INTEGER channels with FIFO waiter queues. Resolve directly to a waiting receiver or commit the payload to the ring exactly once. Add wait-any and wait-all only after defining ownership of losing results.

Keep one live Runtime by VAR. A resumed task consumes its awaited result in Next. An unclaimed terminal result needs Take. Full means collect or drain before retry. Empty means no runnable step. Invalid covers stale or incompatible IDs. Closed rejects new admissions.

## Acceptance

- [ ] Extend `tests/check.py` in heap-free and optimized profiles. At tick 41 resolve an operation due at 42. At 42 return one success and no timer. Reverse the ordering and observe only TimedOut. Repeat with cancellation.
- [ ] With two slots, admit a task and future then refuse a third with unchanged output. Cancel the suspended task, drain once per ID and reject late resolution after reopen.
- [ ] Suspend two producers on a full channel. Cancel the first, free one slot and observe only the second payload. Joining a scope waits until every child has become collectible.

## Residiuum · P11

- [ ] Budget shared future and task slots before admission. Reject excess calls without partially starting children. Own one terminal result per request. Test cancellation during queueing, active transport and renewal, then drain and prove Active returns zero. Keep operation identity and uncertain write outcome in the driver.

See the [dependency gates](../oberon-ecosystem/specifications/RESIDIUUM.md).

Pattern disposition: Reuses checked identity for stale task and future IDs; task scheduling and completion ownership are library-specific.

## Paged external operations

- [x] Admit 10,000 simultaneous socket watches on one structured context and driver. Keep inline clients heap-free.
- [x] Scale concurrent deadlines beyond the shared Reactor timer limit. Exercise 10,000 independent expiries, cancellation, rescheduling and timer storms alongside TCP readiness. Preserve reservation failure atomicity.
- [ ] Measure elapsed deadline lateness on a reserved host. Separate eligibility, cancellation delivery and receipt collection.
