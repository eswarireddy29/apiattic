# SDK overhead

How much does observing a response cost the request that produced it?

## Method

Four configurations — no SDK, and the SDK at sample rates 1.0, 0.1 and 0.0 —
are served by four FastAPI apps in one process. Each round issues one request
to each, in rotating order, and each configuration is compared against the
baseline request **from the same round**. 800 rounds, 150 discarded as warmup.

The SDK is installed with a stub transport and `start=False`, so no flusher
thread runs and no network call happens. What is measured is the work done
inside the request: consuming the response body, extracting field paths and
recording them in the buffer.

### Why pairing

The first version of this benchmark measured each configuration in its own
block and produced unusable numbers. The baseline came out at 6.1 ms in one
run and 2.9 ms in the next, for identical code, and a configuration doing
strictly less work (sample rate 0.0) appeared *slower* than one doing more.
The machine drifted more between blocks than the middleware costs. Pairing
makes drift hit every arm of a round equally.

## Results

Median paired difference against the same round's baseline, two separate runs.

| payload | sample 1.0 | sample 0.1 | sample 0.0 |
|---|---|---|---|
| 488 B, 1 item — run A | +0.458 ms | +0.443 ms | +0.454 ms |
| 488 B, 1 item — run B | +0.605 ms | +0.588 ms | +0.599 ms |
| 5,780 B, 50 items — run A | +0.747 ms | +0.792 ms | +0.801 ms |
| 5,780 B, 50 items — run B | +0.680 ms | +0.752 ms | +0.813 ms |

Interquartile spread of the per-round differences was roughly +0.3 to +1.1 ms
throughout.

## What this shows

**Sampling does not reduce request latency.** At every payload size the three
sample rates agree to within about 0.1 ms, which is at or below what this
setup can resolve. Recording nothing costs what recording everything costs.
The overhead is the body round-trip; extraction and buffering are small beside
it. Sampling still earns its place — it reduces rows stored and bytes sent —
but not here.

**Cost grows with payload, weakly.** Twelve times the bytes costs about 1.5
times the overhead, not twelve times.

**Roughly half a millisecond to about one millisecond** of added work per
request on this machine, at these payload sizes.

## What this does not show

Requests run in-process, so the absolute figures are not real-world latency
and the percentage overhead is meaningless: against a 3 ms in-process request
0.6 ms looks like 20%, and against a 50 ms deployed request the same 0.6 ms is
about 1%. The portable number is the millisecond, not the ratio.

Also excluded: the background flush to the collector, serialisation of the
batch, and anything about behaviour under concurrency. Measured on one Windows
laptop running other software, which is why the two runs differ by around 0.15
ms and why only one significant figure is defensible.

## If this needed to be faster

The target would be the body round-trip, not the sample rate. Observing
without buffering the whole response — hashing field paths as the stream
passes, or deciding not to observe before the body is read — is where the
time is. Lowering the sample rate would not help, and the data above is why.
