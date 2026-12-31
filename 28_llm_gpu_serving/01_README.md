# Day 28 · How GPUs run LLMs

[Watch the 4:30 walkthrough](media/deep-dive/Day28-Inference-Deep-Dive-v2.mp4) · [9:16 cover](media/Day28-LLM-Inference-Cover-9x16-v3.png) · [Interview practice](02_INTERVIEW_QA.md) · [Seven worked answers](03_solution.md)

[Token-by-token walkthrough](#6-follow-one-request-through-the-gpu) · [vLLM and batching](#7-how-vllm-shares-one-gpu) · [Latency and throughput](#8-diagnose-a-slow-answer)

## 1. Problem

Maya sends a question to an AI assistant. The screen stays blank for three seconds. Then the answer appears almost all at once.

> The trophy doesn't fit in the suitcase because it's too big. What is too big?

The assistant replies **“The trophy is too big.”** How did it connect “it” to the trophy? What happened during those three seconds? And how can the same GPU serve Ravi while Maya's answer is still arriving?

The first delay includes waiting for a server and processing the prompt. The pace after that depends on how quickly the server generates and delivers each new token. Measuring those two intervals separately helps you find the bottleneck.

## 2. Requirements

### Functional requirements

- Accept a prompt, route it to a GPU server and queue it when the server has no room.
- Let multiple users share one model while keeping each request's conversation history separate.
- Stream each answer as it is generated. On completion or cancellation, release the request's cache references.
- Reuse an identical prompt prefix when the model configuration and access rules permit it.

### Non-functional goals

- Keep **time to first token** low and the gaps between streamed tokens short. The three-second wait above is an example, and the exercise sets no latency target.
- Handle a peak of **60 requests/s** with about **200 output tokens** per answer.
- Respect the **60 GB** KV cache budget per GPU and bound the queue during the **5-minute** server startup.

## 3. Back of the envelope

**Given:** An 8-billion-parameter model uses 16-bit weights on an 80 GB GPU. A full request contains 6,000 tokens across prompt and answer. Each token uses 128 KB of KV cache. The GPU generates 2,000 output tokens/s across a batch.

The exercise gives two capacity estimates. **78 requests** fit in one GPU's cache at full length without sharing. **6 GPUs** cover peak output at the stated rate. A production benchmark must also measure prompt processing, bursts and first-token latency. [Memory calculation](03_solution.md#q3-how-many-requests-fit-in-the-kv-cache) · [Fleet calculation](03_solution.md#q4-how-many-gpus-does-peak-output-keep-busy)

## 4. High-level design

```mermaid
flowchart LR
    U["Maya and Ravi"] -->|Prompts| R["Router and bounded queue"]
    R -->|Admit requests| A["GPU server A · vLLM"]
    R -->|Admit requests| B["GPU server B · vLLM"]
    A -->|Token stream| R
    B -->|Token stream| R
    R -->|Stream by request ID| U
    R -->|Queue depth and age| S["Autoscaler"]
    A -->|Latency and cache usage| S
    B -->|Latency and cache usage| S
    S -->|Start and warm replicas| F["GPU fleet"]
    F -->|Ready servers| R
```

The **router** chooses a ready server. It can favor a server that already holds a reusable prefix if that saves time overall. The **vLLM engine** on each server decides which requests run in the next GPU step and manages their cache blocks. The **autoscaler** watches waiting work and latency across the fleet.

### Inside one GPU server

```mermaid
flowchart TD
    P["Prompt"] --> T["Tokenizer"]
    T --> S["vLLM scheduler"]
    S --> F["Prefill · process prompt positions"]
    F -->|Save keys and values| K[("KV cache in VRAM")]
    F -->|First token| O["Stream to client"]
    F -->|First token| D["Decode · predict next token"]
    K -->|Read history| D
    D -->|Append new keys and values| K
    D -->|Next token| O
    D -->|Continue until stop| D
    W[("Model weights in VRAM")] --> F
    W --> D
```

This diagram follows ordinary autoregressive generation in a decoder-only transformer. It shows the logical steps. A serving engine can split a long prefill across batches and group several output tokens into one network update. [vLLM scheduling](https://docs.vllm.ai/en/latest/configuration/optimization/) · [vLLM metrics](https://docs.vllm.ai/en/latest/design/metrics/)

## 5. API and data model

Maya's app sends a request ID, model, prompt and output limit. The short example uses a 16-token limit.

```json
{
  "request_id": "r28",
  "model": "assistant-8b",
  "prompt": "The trophy doesn't fit in the suitcase because it's too big. What is too big?",
  "max_output_tokens": 16,
  "stream": true
}
```

An illustrative stream might look like this. The tokenizer determines the actual token boundaries.

```jsonl
{"request_id":"r28","index":0,"text":"The"}
{"request_id":"r28","index":1,"text":" trophy"}
{"request_id":"r28","index":2,"text":" is"}
{"request_id":"r28","index":3,"text":" too"}
{"request_id":"r28","index":4,"text":" big."}
```

| Owner | State for request `r28` |
| --- | --- |
| Router | Arrival time, queue position, assigned server and stream status |
| vLLM scheduler | Prompt length, generated count, output limit and next work item |
| Cache manager | Logical block order, physical block IDs and references to shared blocks |

The request moves through **queued → prefill → streaming → finished**. A disconnect cancels queued or running work. If a worker fails after output has started, signal an interrupted stream so a retry cannot silently append a second answer to the first.

## 6. Follow one request through the GPU

### Inference turns a prompt into predictions

**Inference** is using a trained model to make a prediction. The model's learned parameters, called **weights**, stay fixed while Maya asks her question. The changing part is the context for her request.

The tokenizer splits the input into **tokens**, which can be whole words, word fragments or punctuation. The model represents each token as a vector, a list of numbers it can process. Each layer updates those vectors using the surrounding context available to that position.

### Prefill processes the prompt

Once a GPU has room, it processes Maya's input. This stage is **prefill**. The input tokens are already known, so the GPU can process many positions in parallel. A causal attention mask prevents each position from reading future positions.

For a short illustration, the token “trophy” can use “The” and “trophy”. The later token “it” can also use earlier references to the trophy and suitcase. The last prompt position can use the whole question. Its output supplies scores for the first answer token. [Transformer attention](https://arxiv.org/abs/1706.03762)

### Attention connects “it” to earlier words

Think of one attention head as a way for a token to look up information from the tokens it can see.

| Part | Role in Maya's example |
| --- | --- |
| **Query (Q)** | The representation at “it” asks what information would help here. |
| **Key (K)** | Each visible token supplies a key. Comparing the query with a key gives a match score. |
| **Value (V)** | Each token contributes information. A higher attention weight gives that value more influence in the result. |

The head converts scores into weights and combines the values using those weights. Several heads can pick up different clues. For example, one might connect the pronoun to an object while another picks up the size relationship. These are illustrative roles. The model combines many heads and layers to predict the next token. [Attention Is All You Need](https://arxiv.org/abs/1706.03762)

### Decode generates the answer

The end of prefill can produce **“The”**. The server sends it immediately. The model then uses that token to predict **“ trophy”**, and repeats the process until the answer ends.

| Step | Context available to the model | Example output |
| --- | --- | --- |
| End of prefill | Maya's prompt | The |
| First decode step | Prompt + The | trophy |
| Next decode step | Prompt + The trophy | is |
| Later steps | Prompt + The trophy is … | too big. |

The GPU can process different requests together. Within one ordinary answer, each new prediction depends on the preceding output. That's why the first token and the gaps between later tokens need separate measurements.

### The KV cache saves repeated work

During prefill, each attention layer saves the **keys and values** it computed for the prompt. On the next step, the model computes a new query and compares it with saved keys. It uses the corresponding values to build the result and stores the new position's keys and values for later steps.

![Prefill saves a key and a value for each prompt token in each attention layer.](assets/prefill-cache.jpg)

**Prefill** builds the cache from the prompt.

![Decode reads the saved prompt entries in green and appends new entries in yellow.](assets/decode-cache.jpg)

**Decode** reuses the green entries and adds the yellow ones as the answer grows.

This avoids rebuilding earlier keys and values on every step. The GPU still reads the relevant history, so long conversations cost memory and bandwidth. When Maya finishes, the engine releases her private blocks. Blocks shared with another request can stay in use. [KV cache explained](https://huggingface.co/docs/transformers/en/cache_explanation)

## 7. How vLLM shares one GPU

### GPU internals and VRAM

**VRAM** is the GPU's local memory. It holds the model weights, active KV caches and temporary working data. A longer prompt or answer can occupy more cache blocks and leave fewer free for new requests.

Inside the GPU, groups of processors work in parallel. On NVIDIA GPUs, tensor cores accelerate matrix operations. Small on-chip memories keep frequently used data close to those processors. During decode, fetching weights and KV data from VRAM can take longer than the arithmetic. [NVIDIA GPU architecture](https://docs.nvidia.com/deeplearning/performance/dl-performance-gpu-background/index.html)

### Batching and continuous batching

Maya and Ravi both need their next token. A **batch** lets the GPU use the same model weights for both calculations. Each request has its own context and gets its own prediction. This can raise total output even if each user's stream slows slightly.

| Scheduling step | Slot 1 | Slot 2 | Waiting |
| --- | --- | --- | --- |
| Before Ravi finishes | Maya decodes | Ravi decodes | Lea |
| Ravi completes | Maya decodes | Ravi finishes | Lea |
| Next opportunity | Maya decodes | Lea starts prefill | Empty |

With **continuous batching**, Lea can join while Maya is still streaming. A static batch may keep Ravi's slot empty until Maya finishes.

![Ravi finishes while Maya continues generating and another request waits to enter the batch.](assets/continuous-batching.jpg)

A long prompt can still interrupt several streams. **Chunked prefill** splits that prompt into smaller pieces so the scheduler can mix prompt work with decode steps. Smaller chunks can help keep token gaps short. Larger chunks can get a waiting prompt through prefill sooner. [vLLM optimization guide](https://docs.vllm.ai/en/latest/configuration/optimization/)

### PagedAttention keeps scattered blocks usable

vLLM manages KV memory in blocks. Imagine a book whose pages are on different shelves. A table tells the engine where each page lives.

| Logical page in Maya's sequence | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| Physical cache block on the GPU | 4 | 1 | 6 | 2 |

**PagedAttention** uses the block table to access the history in logical order. The engine can add another free block as the answer grows without finding a single contiguous region for the entire conversation. [PagedAttention paper](https://arxiv.org/abs/2309.06180)

### Prefix caching shares the start of a prompt

Suppose Maya and Ravi both start with the same system instructions. Maya asks “What's too big?” and Ravi asks “Why won't it fit?” Their questions differ, but the shared opening has the same earlier context.

A warm cache lets vLLM reuse matching **full blocks** from that prefix. It still processes each new question and generates each answer independently. A changed token breaks the match for its block and subsequent blocks. The router should weigh the time saved against the wait for a busy server that holds the prefix. [vLLM prefix caching](https://docs.vllm.ai/en/latest/design/prefix_caching/) · [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)

## 8. Diagnose a slow answer

| Metric | What it measures | What to check |
| --- | --- | --- |
| **Time to first token (TTFT)** | Time from sending the request to receiving the first token | Queue time, prefill time and network overhead |
| **Inter-token latency (ITL)** | Gap between successive streamed outputs | Decode step time, competing prefills and client buffering |
| **Time per output token (TPOT)** | Average time per generated token after the first | Sustained generation speed across a request |
| **Tokens/s per user** | How quickly one answer flows | Batch size and context length |
| **Tokens/s per GPU** | Aggregate output across all users on that GPU | Throughput under the actual workload |
| **KV cache usage** | Fraction of the cache pool occupied | Remaining blocks, waiting requests and preemptions |
| **Prefix cache hit rate** | How often eligible prefix work can be reused | Prompt consistency, cache eviction and routing |

If the client receives several tokens at once, a gap between streamed updates can differ from the average time per token. Track **p95** as well as the median. A p95 TTFT of three seconds means 95% of measured requests start within three seconds. [vLLM metrics](https://docs.vllm.ai/en/latest/design/metrics/)

### Three ways the same assistant can feel slow

- **Maya waits, then the answer flows.** If the queue is growing across replicas, add capacity. If the queue is short but prefill is slow, inspect input length and prefix reuse.
- **Maya gets the first token quickly, then the stream stutters.** Check inter-token latency during long prefills. Try smaller prefill chunks and measure both TTFT and ITL again.
- **GPU memory looks full, but few users are active.** The server may have reserved a pool for KV blocks at startup. Check occupied blocks and queue depth before scaling.

A new GPU server needs about five minutes to load its weights. Keep a warm spare before predictable peaks. When the queue reaches its limit, return a retryable overload response. [Serving language models](https://www.devmaxx.dev/articles/serving-llms) · [AWS P5 instances](https://aws.amazon.com/ec2/instance-types/p5/)

## Study path

[Day 27 live chat](../27_live_chat/01_README.md) uses batching to group messages into network frames. Day 28 uses batching to share model work across requests. Compare the two when explaining why batching changes throughput.

[Expanded video project and chapter timings](video-projects/gpu-deep-dive/README.md) · [Short Reel with sizing quizzes](media/Day28-LLM-GPU-Serving.mp4) · [Short Reel project](video-projects/gpu-reel/README.md)
