# Limits

A runtime holds 65536 tasks and futures together (`MaxCapacity`), as many as a loop of @oberon/reactor holds events. One thread cannot do much for more
than that. A server that needs more also needs more processor cores, so it runs several processes, and each has a runtime of its own. The number can grow
later without a change to your program. `Open` sets your own limit, and says `Invalid` for a number above this one.

At the limit, `Spawn` and `Start` say `Full`, or `Untaken` if some of the tasks have ended and only wait for `Take`. Nothing is changed.

A runtime needs no heap, so its space is part of the variable: 112 bytes for each task, 7.3 MB in all. The system gives memory only for the places that
were used, so a runtime that you open for 100 tasks uses about 11 KB. That is true at module level. Declared in a procedure, all of it is taken from the
heap and cleared at every call; with `--heap none` Oberon refuses to build a procedure whose variables exceed 1 MB.

## first-time
- Value: 1000000000000000000 (`FirstTime`)
- Why: a time, a delay and a context are all an `INTEGER`. Times start so high that a delay or a context in the place of a time is noticed. In
  nanoseconds, 260 years are left above it.
- At the limit: `Next` and `Sleep` say `Invalid` for a time below it.

## numbers-of-tasks
- Value: 4294967296, 9223372036854775807
- Why: tasks and futures have numbers from the first one on, so a context, which is a small number, is noticed in the place of a future. The other is
  the largest `INTEGER`. A number never comes again, so an old one cannot mean a new task. To name its place too, a number can skip as many as the
  runtime has places. Even then a runtime with 65536 places gets to the end only after 140 million million tasks.
- At the limit: `Spawn` and `Start` say `Full`, and nothing is changed.
