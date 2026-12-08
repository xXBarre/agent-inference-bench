# Agent Inference Bench

A small, dependency-free benchmark for streaming LLM chat completion APIs. It measures client-observed latency and throughput without assuming that text chunks are tokens.

## Quick start

Requires Python 3.10+ and a running server exposing an OpenAI-compatible streaming chat completions endpoint.

```sh
git clone https://github.com/xXBarre/agent-inference-bench.git
cd agent-inference-bench
python3 bench.py --model YOUR_MODEL_ID --url http://127.0.0.1:8080/v1/chat/completions --runs 10 > results.json
```

Set the endpoint and model ID to match your server. For authenticated endpoints, set the environment variable AIBENCH_API_KEY (never commit credentials). For servers that reject stream_options, use --no-usage; token throughput will be null unless the server supplies token counts anyway.

## Metrics

| Field | Definition |
| --- | --- |
| TTFT | Time from request start to first nonempty visible text delta |
| Elapsed | Time from request start to stream completion |
| Effective tokens/s | Server-reported completion tokens divided by elapsed time |
| Prompt/completion tokens | Usage supplied by the server, or null when unavailable |
| Text chunks | Number of nonempty text deltas, not token count |
| Success/failure | Valid text completions versus failed requests |
| Median/p95 | Per-metric summaries over available successful measurements |

Warmup requests are excluded from summaries and their failures are counted separately. Runs are sequential with identical prompts, temperature zero and a fixed output limit. A nonzero exit status indicates at least one failure. Raw output is JSON and does not include credentials, prompt text or generated text.

## Reproducibility

Use the same model, quantization, context size, prompt, token limit and concurrency when comparing engines. Record engine version, OS, CPU/GPU, memory, cache policy and whether the model was already loaded. Repeated prompts can benefit from prefix caching. Server-reported token counts may differ across implementations, especially with reasoning models. TTFT measures visible text rather than hidden reasoning; effective throughput includes prefill and network latency, so it is not pure decode speed. Timeout is a socket timeout, not a hard end-to-end deadline.

The benchmark does not yet measure server memory, power, answer quality or concurrent requests. No performance numbers are claimed until actual hardware tests are collected.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Useful contributions include reproducible server compatibility reports, test fixtures and clearly documented fixes. License: MIT.
