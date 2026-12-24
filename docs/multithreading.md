# Multithreading

Four threads take strict turns on one execute stage. Each gets one instruction every four clocks, whether the others are busy, waiting or idle.

| Clock | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Executes | T0 | T1 | T2 | T3 | T0 | T1 |

At 60 MHz that is 15 million instructions per second for each thread.

## Why strict turns

| Choice | Benefit | Cost |
|---|---|---|
| Fixed rotation | A thread's timing never depends on the others | An idle thread's slots are wasted |
| One shared pipeline | One decoder and one SRAM serve four protocols | A thread can act only once every four clocks |
| Four stages, four threads | No hazards, no stalls, no forwarding | One thread alone is no faster |

For protocol emulation, predictable timing is worth more than peak speed.

## What is shared, and what is not

| Private to each thread | Shared by all |
|---|---|
| PC, T, X, OSR, ISR | Instruction memory |
| 4 thread pins | The 16-bit clock count |
| Send and receive queue | 4 flags, set with `RAISE` |
| 8 edge events | Delay table and random generator |

Two threads cannot drive the same pin: each owns four thread pins, and a pad follows one thread pin.

## Working together

`RAISE n` sets flag *n* for all threads at once. Each thread has its own copy, seen as events 8 to 11, so one thread can use up the flag without hiding it from the rest.

## Limits

- A program cannot make two separate pin changes in one thread less than four clocks apart. This rules out 10BASE-T.
- A thread that is busy reacts later. The constant reaction time holds only when it is already waiting in `WEV`.
- Random delays share one generator, so use them in one thread at a time.

## Evidence

| Claim | Test | Result |
|---|---|---|
| Threads do not disturb each other | `isolation` | 16 random program sets, 1,900 clocks each, identical |
| Reaction is constant while waiting | `reaction_time` | 13 clocks in all 96 samples |
| Pad to pad reaction | `h10` | 14 clocks |
| A busy thread reacts later | `reaction_limits` | Up to 47 clocks in the case tested |
| Four protocols at once | `four_protocols`, `h2` | All bytes correct, with I²C clock stretching |

These are simulation results. Isolation is not formally proved.
