# @oberon/async

Lets one thread look after many things that wait: for a time, or for an answer. Tasks take turns, a future is a result that comes later, and
both can be cancelled. It needs no heap. The clock and the network come from [@oberon/async-io](https://github.com/frogfishio/oberon-async-io).

```oberon
(* Two tasks in one thread: one waits for an answer, the other sleeps for a second and then gives it.
   A context says where a task goes on when its turn comes. *)
MODULE Main;
IMPORT Async, AsyncIO, Console := IO.Console;

CONST Ask = 1; Answered = 2; Think = 3; Answer = 4;

VAR tasks: Async.Runtime; poller: AsyncIO.Poller; question: INTEGER;

PROCEDURE Say(line: STRING);
BEGIN ASSERT(Console.PrintLine(line) = 0)
END Say;

(* Do one step, and say how the task goes on. *)
PROCEDURE Do(step: Async.Step);
BEGIN
  CASE step.context OF
    Ask: Say("what is the answer?"); ASSERT(Async.Await(tasks, step, question, Answered) = Async.Ok)
  | Answered: Say("it is " + STR(CHR(48 + step.value))); ASSERT(Async.Complete(tasks, step, Async.Succeeded, 0) = Async.Ok)
  | Think: Say("let me think"); ASSERT(AsyncIO.Sleep(poller, tasks, step, 1000, Answer) = Async.Ok)
  | Answer:
    ASSERT(Async.Resolve(tasks, question, Async.Succeeded, 7) = Async.Ok);
    ASSERT(Async.Complete(tasks, step, Async.Succeeded, 0) = Async.Ok)
  END
END Do;

PROCEDURE main(): INTEGER;
VAR step: Async.Step; asker, thinker: INTEGER;
BEGIN
  ASSERT(Async.Open(tasks, 8) = Async.Ok); ASSERT(AsyncIO.Open(poller) = Async.Ok);
  ASSERT(Async.Start(tasks, question) = Async.Ok);
  ASSERT(Async.Spawn(tasks, Ask, asker) = Async.Ok);
  ASSERT(Async.Spawn(tasks, Think, thinker) = Async.Ok);
  WHILE AsyncIO.Next(poller, tasks, AsyncIO.Forever, step) = Async.Ok DO Do(step) END;
  ASSERT(Async.Status(tasks, asker) = Async.Succeeded)
RETURN 0
END main;
END Main.
```

It prints `what is the answer?`, `let me think` and, a second later, `it is 7`.

## Getting started

Gritpack shows you the [Oberon](https://oberonlang.org) compiler licence and asks you to accept it.

New here? Add both packages, as below: async-io brings the clock and the network, and its programs use async for the tasks. async alone is for programs
with a clock of their own, such as a simulation.

```sh
curl -fsSL https://get.gritpack.org/install/gritpack | sh
export PATH="$HOME/.frogfish/gritpack/bin:$PATH"
gritpack install oberon
oberon new turns
cd turns
gritpack add @oberon/async 1.0.0
gritpack add @oberon/async-io 1.0.0
gritpack add @oberon/stdlib 1.0.0
```

Put the program above in `src/main.ob` and start it with `oberon run`. It needs Oberon 1.2.0 or later. It was tested on Linux x86-64 and
on a Mac with Apple silicon.

## How a task goes on

Oberon has no `await`, so a task is not a procedure that stops in the middle. It is a number of yours, the context, that says what to do
next. `Next` gives you a step: a task and its context. Do that piece of work, then say how the task goes on, once, and give it that step:

| Call | The task goes on |
|---|---|
| `Yield(tasks, step, context)` | after the others had their turn |
| `AsyncIO.Sleep(poller, tasks, step, milliseconds, context)` | after a time |
| `Sleep(tasks, step, deadline, context)` | at a time |
| `Await(tasks, step, future, context)` | when the future has its result, which the next step brings along |
| `Complete(tasks, step, outcome, value)` | not any more; `Take` gives its result |

- A deadline is a time, not a delay. Tasks that are ready and tasks whose time has come take turns. Among the latter the earlier deadline goes
  first, so a task that sleeps again and again until a time that is over holds up the other sleepers.
- A future is for one task. `Start` makes it, `Resolve` gives its result, before or after the `Await`.
- `Cancel` ends a task or a future. A task that waits for a cancelled future goes on, with the outcome `Cancelled`. If you cancel a task, the
  future it waits for is cancelled too.
- A finished task or a cancelled future keeps its place until `Take` collects the result. So take the results
  that you do not need, too.
- At the end: `Shutdown` cancels what is not finished, and `Drain` gives the results that are left, one at a time, until `Closed`.
- For authors of libraries: `Suspend` lets a task rest until your library calls `Resume` for it. `Reserve` gives the steps to your library, which
  gets them with `NextReserved`.
- Some mistakes would be silent, so there is a status for them. If you forget to say how a task goes on, the next `Next` says `Forgotten`, and
  `step.id` and `step.context` say which task it was. A copy of a step that you kept is `Invalid` as soon as the task has gone
  on. So is a delay or a context in the place of a deadline, and so is `Async.Next` in a program that uses `AsyncIO.Next`, because it would not
  look at the network.
- A runtime is for one thread. To use all cores, start several processes;
  [async-io](https://github.com/frogfishio/oberon-async-io) has an example.

## What the calls return

| Status | Means |
|---|---|
| `Ok` | Done. With any other status, nothing was changed, except that `Next` moves the time on, and that `Forgotten` fills `step`. |
| `Empty` | Nothing can go on now. From `Take`: it has not ended yet. |
| `Forgotten` | From `Next`: the task of the step before was not told how to go on. |
| `Full` | All places are used, by tasks and futures that have not ended. |
| `Untaken` | All places are used, and some of them only wait for `Take`. |
| `Invalid` | The runtime was never opened. There is no such task or future any more. The step is not the one that the task does now. The future has its result already, or another task waits for it. An outcome is not `Succeeded`, `Failed` or `Cancelled`. A time is before `FirstTime`, or goes back. A capacity is outside 1 to 65536. `Open`: the runtime is open, or not drained yet. `Next`: `AsyncIO` gives the steps. |
| `Closed` | The runtime was shut down. From `Drain`: and all results were taken. |

## Without async-io

This library alone neither waits nor reads a clock. You give the time to `Async.Next`. When it says `Empty`, wait until `NextDeadline`, or until
something else happens. Times are nanoseconds, they never go back, and they start at `Async.FirstTime`: with the clock of the system, use
`Async.FirstTime + Host.Monotonic()`. The [README of reactor](https://github.com/frogfishio/oberon-reactor#waiting) shows how to wait with
`Host.Events`. This way is good for tests, which need not wait, and for programs that have a loop of their own:

```oberon
(* Async alone, without a clock and without sockets: the program says what time it is. *)
MODULE Main;
IMPORT Async, Console := IO.Console;

CONST Tick = 1; Tock = 2; Second = 1000000000;

VAR tasks: Async.Runtime;

PROCEDURE main(): INTEGER;
VAR step: Async.Step; result: Async.Result; clock, now: INTEGER;
BEGIN
  ASSERT(Async.Open(tasks, 1) = Async.Ok); ASSERT(Async.Spawn(tasks, Tick, clock) = Async.Ok);
  now := Async.FirstTime;
  WHILE now >= Async.FirstTime DO
    IF Async.Next(tasks, now, step) = Async.Ok THEN
      IF step.context = Tick THEN
        ASSERT(Console.PrintLine("tick") = 0); ASSERT(Async.Sleep(tasks, step, now + Second, Tock) = Async.Ok)
      ELSE
        ASSERT(Console.PrintLine("tock") = 0); ASSERT(Async.Complete(tasks, step, Async.Succeeded, 0) = Async.Ok)
      END
    ELSE
      (* Nothing to do now. A real program would wait here; this one moves its clock. At the end this gives -1. *)
      ASSERT(Async.NextDeadline(tasks, now) = Async.Ok)
    END
  END;
  ASSERT(Async.Take(tasks, clock, result) = Async.Ok)
RETURN 0
END main;
END Main.
```

## Speed and size

Nanoseconds for a step, on an Apple M1, optimized. The computer had much else to do, so the smaller number says more:

| Tasks, all of them busy | `Next` and `Yield` | `Next` and `Sleep` |
|---|---|---|
| 1 | 89 to 160 | 115 to 223 |
| 128 | 122 to 160 | 382 to 559 |
| 4096 | 120 to 189 | 569 to 2644 |
| 65536 | 91 to 590 | 636 to 1431 |

`oberon run --member benchmarks -O` prints this table for your computer.

A runtime holds up to 65536 tasks and futures. Declare it at module level, as above: then it takes memory only for as many as you open it
with, 112 bytes each. In a procedure Oberon would take 7.3 MB from the heap at every call. See [LIMITS.md](LIMITS.md).

## Running the tests

```sh
git clone https://github.com/frogfishio/oberon-async.git
cd oberon-async
gritpack sync
oberon run --member tests
oberon run --member tests/model
```

Exit status 0 means that every test passed. A failure names the line that failed. `tests/model` makes random calls, right and wrong ones, and
compares every answer with a simple model. `tests/exhausted` needs a changed library, in which the last number comes soon; it says which.

## Licence

MIT, see [LICENSE](LICENSE).
