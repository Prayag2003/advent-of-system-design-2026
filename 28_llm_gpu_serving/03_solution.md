# Day 28 · LLM GPU serving worked answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md)

## Q1. What happens when 32 requests share a GPU?

**B. Each request slows a little, while total throughput rises by more than 20× in the stated scenario.**

In this example, the GPU spends most of a solo step reading 16 GB of model weights. A batch uses that read for 32 requests and produces up to 32 tokens per step. Each request uses its own KV history. For example, if each user gets 50 tokens/s, the GPU produces 1,600 tokens/s. That is about 26.7× the solo rate of 60 tokens/s.

- A assumes each request needs its own full weight read.
- C overlooks the extra arithmetic in a larger step.
- D treats time spent waiting for memory as proof that the arithmetic units are fully occupied.

The speedup depends on the workload. A large enough batch can make computation or KV cache reads the bottleneck.

## Q2. Put a request's life in order

**Queue → prefill → first token → decode and stream → release cache references.**

1. The request waits for space in a batch.
2. Prefill processes Maya’s question about the trophy and suitcase. Each layer saves keys and values for the prompt tokens.
3. The final prefill computation supplies the first prediction, such as “The”. The server streams it immediately.
4. Decode uses the previous token and saved history to predict the next token, such as “ trophy”. The server streams each new token as it becomes available.
5. At completion the request releases its private cache blocks and its references to shared blocks.

The exercise groups generation under decode. In ordinary decoder-only inference, the first prediction can come directly from prefill. [Follow the example](01_README.md#6-follow-one-request-through-the-gpu)

## Q3. How many requests fit in the KV cache?

**78 requests** using decimal units and independent, full-length caches.

- 6,000 tokens × 128 KB/token = **768 MB** per request.
- 60 GB = **60,000 MB**.
- 60,000 ÷ 768 = **78.125**. Round down because the 79th request would require 60,672 MB.

The 6,000 tokens already include the answer. The 8 billion 16-bit weights use 16 GB of the 80 GB GPU. The exercise leaves about 4 GB for other work and 60 GB for the KV cache. Block rounding and shared prefixes can change the actual count.

## Q4. How many GPUs does peak output keep busy?

**6 GPUs** at the stated throughput.

- 60 requests/s × 200 output tokens/request = **12,000 output tokens/s**.
- 12,000 ÷ 2,000 output tokens/s per GPU = **6 GPUs**.

This is the output capacity estimate. It assumes the measured rate holds at this prompt length. Six leave no margin for bursts or a failed replica. A seventh ready GPU would cover one lost GPU at the same rate.

With 5,800 input tokens per request, the same peak also brings **348,000 input tokens/s** before cache reuse. Check that the output rate holds under that prefill workload.

## Q5. Match each measure to its job

| Measure | What it tells you |
| --- | --- |
| Time to first token | How long the user waits for the answer to begin, including queueing and prefill. |
| Tokens/s per user | How quickly the answer appears once streaming starts. |
| Tokens/s per GPU | Total output across the batch, useful for estimating fleet capacity. |
| KV cache in use | How much room remains for new requests and growing answers. |

A larger batch can improve total throughput while slowing each individual stream. For a choppy answer, also measure **inter-token latency**, the gap between successive streamed outputs. Averages can hide occasional long stalls. [Metric definitions](https://docs.vllm.ai/en/latest/design/metrics/)

## Q6. Which signal should trigger scaling?

**B. Watch waiting requests and time to first token.** Look for sustained queue growth and rising wait times. A new server takes about 5 minutes to load, so plan ahead for known peaks.

- A misses GPU pressure when the CPU mostly dispatches work.
- C can stay high because the engine reserved memory for the KV cache.
- D ignores prompt and answer lengths. The same request rate can represent very different workloads.

Check queue time separately from prefill time. A long prompt can raise TTFT even on an idle server. If the fleet falls behind by one request per second for five minutes, 300 requests accumulate before a new GPU is ready.

## Q7. What can requests reuse?

**A. Reuse the KV cache for the shared 3,000-token system prompt.** With the same model and identical prefix tokens, the earlier tokens have the same attention history. The user's question starts after that shared prefix.

The shared prefix occupies **3,000 × 128 KB = 384 MB**. When the cache is warm, vLLM can skip recomputing the matching full blocks. Maya and Ravi still need their own question and answer tokens. If the first difference falls inside a block, the preceding complete blocks can still match.

- B requires an identical full prompt and compatible generation settings.
- C misses the fact that later question tokens cannot change the earlier prefix.
- D would carry another user's question into the new request.

[Prefix caching in vLLM](https://docs.vllm.ai/en/latest/design/prefix_caching/) · [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)

