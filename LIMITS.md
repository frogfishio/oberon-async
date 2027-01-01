# Limits

## fixed-capacity
- Value: 128
- Why: The current heap-free profile reserves fixed inline arrays. This is an implementation choice, not a standard requirement; caller-sized or growing storage remains an open architecture issue.
- At the limit: Admission beyond the configured capacity returns Full; capacities above 128 are rejected.

## integer-identity
- Value: 9223372036854775807
- Why: The signed 64-bit INTEGER representation cannot issue a larger positive identity without overflow.
- At the limit: New identities are refused rather than reused or wrapped.

## directory-direct
- Value: 128
- Why: The current page directory keeps its first 128 entries directly. This layout is an implementation choice, not an external requirement.
- At the limit: Higher pages use the overflow directory.

## directory-branches
- Value: 16
- Why: Each overflow directory level consumes four bits of a page index. This radix is an implementation choice.
- At the limit: Additional index bits use another level.

## operation-credit
- Value: 2
- Why: The OpenPaged arithmetic reserves two slot ranges in the signed INTEGER identity space before admitting operation credit.
- At the limit: An operation budget exceeding the checked range is Invalid.

## maintenance-lanes
- Value: 3
- Why: The scheduler cycles through propagation, joins and timers; the page tree also uses 3 as the final one-based child index of its root.
- At the limit: A pass through three idle lanes ends the maintenance scan.
