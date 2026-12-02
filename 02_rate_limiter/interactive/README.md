# Day 2 interactive rate limiting guide

Open [the guide](index.html) in a modern browser. Its sizing example uses 10 million requests per day, about 116 requests/s on average, and a planned peak of 1,200 requests/s. The [Day 2 design notes](../01_README.md) also cover the original challenge workload. The architecture traces an HTTP request through the gateway and origin, with a separate branch for the Redis quota check.

Choose token bucket, leaky bucket, fixed window, or sliding window log. Play the whole example or step through it. Open the first Fixed Window disadvantage to see how six requests can pass across a reset.

The guide runs entirely in the browser with no build step or external assets.
