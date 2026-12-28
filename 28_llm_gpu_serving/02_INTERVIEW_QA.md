# Day 28 · LLM serving interview practice

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. What does inference mean?

A trained model uses its fixed weights to make a prediction. Maya's question becomes a sequence of tokens. The model uses the context so far to predict the next token, then repeats that step until the answer is complete.

## 2. How can attention connect “it” to the trophy?

The query at “it” is compared with keys for earlier tokens. The model converts match scores into weights and mixes the corresponding values. Several attention heads and layers can combine clues about the object and its size. The example illustrates the mechanism, and actual scores depend on the model.

## 3. Why can prefill run in parallel while decode usually runs one step at a time?

During prefill the input tokens are already available. The model can process many positions together while masking future positions. During ordinary decode the next token depends on the previous prediction, so each answer advances one step at a time.

## 4. When does Maya receive her first token?

The last prompt position can supply the first prediction at the end of prefill. The server streams it as soon as it is ready. Subsequent decode steps use that token and the saved context to generate the rest.

## 5. What exactly does the KV cache save?

It stores keys and values for past token positions at each attention layer. The next query can use them without rebuilding the earlier history. The cache grows with the prompt and generated answer. The GPU still needs to read the relevant cached entries.

## 6. What lives in VRAM?

Model weights, KV cache blocks and temporary working data. The weights are shared across requests on the server. Each conversation needs its own history unless a prefix can be reused. Longer conversations leave fewer free blocks for other users.

## 7. Why can a GPU spend more time moving data than doing arithmetic?

Tensor cores accelerate matrix operations, but the data has to reach them. A small decode batch may spend much of a step reading weights and KV data from VRAM. Look at memory bandwidth and compute utilization together before deciding which resource limits the workload.

## 8. What does vLLM do?

It schedules requests into GPU batches, tracks their progress and manages KV cache blocks. When Ravi finishes, it can bring Lea into the next batch while Maya keeps streaming.

## 9. How does PagedAttention handle scattered memory?

A block table maps logical pages to physical GPU blocks. Maya's first four pages could live in blocks 4, 1, 6 and 2. The engine follows that mapping in token order and can use a new free block as the answer grows.

## 10. When does prefix caching help?

If two requests start with identical tokens, the engine can reuse eligible cached blocks for that prefix. Changing the opening instructions can invalidate later matches. The model still processes the new question and generates the answer.

## 11. How do you diagnose a slow first token?

Measure **TTFT** and break it down into queue time, prefill time and other overhead. A growing queue suggests admission pressure. A short queue with slow prefill points toward prompt length, prefix cache misses or slow prompt processing.

## 12. What if the answer starts promptly but then stutters?

Check **inter-token latency** and look at the slowest gaps. A long prefill can delay active decode steps. Try chunked prefill and compare the new token gaps with TTFT. Also check whether a proxy or client is buffering output.

## 13. How do tokens per second and latency differ?

Tokens/s per user describes the speed of one stream. Tokens/s per GPU counts output across the whole batch. A larger batch can raise the second number while reducing the first. Measure both when tuning the scheduler.

## 14. What should trigger autoscaling?

Track sustained queue growth and rising TTFT, especially at the 95th percentile. Check whether queueing or prefill is causing the delay. With a five-minute startup, warm a spare before a known surge.

## 15. How can GPU memory appear full when only a few users are active?

The engine may reserve a KV cache pool at startup. Check how many blocks are occupied and how many requests are waiting before assuming the GPU has run out of capacity.

## 16. How do you handle a disconnect?

Remove the request from the queue or cancel its active decode. Release private cache blocks and drop its references to shared blocks. Other users can continue using the same prefix.

## 17. What if the server with a matching prefix is overloaded?

Compare its likely queue delay with the prefill work the cache hit would save. A less busy server can get the first token to the user earlier even with a cold cache.

## 18. Can six GPUs meet the peak?

Six cover the stated output demand exactly. Benchmark the actual mix of prompt and answer lengths before choosing a production fleet. Include bursts and a replica failure in the test. [Worked estimate](03_solution.md#q4-how-many-gpus-does-peak-output-keep-busy)
