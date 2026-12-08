"""Measure streaming chat-completion performance without third-party dependencies."""
import argparse
import json
import math
import os
import statistics
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit


def events(lines):
    """Decode SSE data frames; support multi-line data and comments."""
    data = []
    for raw in lines:
        line = raw.decode("utf-8").rstrip("\r\n")
        if not line:
            if data:
                yield "\n".join(data)
                data.clear()
        elif line.startswith("data:"):
            data.append(line[5:].removeprefix(" "))
    if data:
        yield "\n".join(data)


def measure(lines, started, clock=time.perf_counter):
    first = None
    usage = {}
    chunks = 0
    done = False
    finish_reason = None
    for event in events(lines):
        if event == "[DONE]":
            done = True
            break
        item = json.loads(event)
        if item.get("error"):
            raise ValueError("Server returned a streaming error")
        if isinstance(item.get("usage"), dict):
            usage.update(item["usage"])
        for choice in item.get("choices", []):
            if choice.get("index", 0) != 0:
                continue
            finish_reason = choice.get("finish_reason") or finish_reason
            delta = choice.get("delta") or {}
            if delta.get("content"):
                if first is None:
                    first = clock()
                chunks += 1
    elapsed = clock() - started
    if not done and finish_reason is None:
        raise ValueError("Stream ended without a completion marker")
    if first is None:
        raise ValueError("No visible text in completion")
    tokens = usage.get("completion_tokens")
    if type(tokens) is not int or tokens < 0:
        tokens = None
    prompt_tokens = usage.get("prompt_tokens")
    if type(prompt_tokens) is not int or prompt_tokens < 0:
        prompt_tokens = None
    return {
        "ttft_seconds": first - started,
        "elapsed_seconds": elapsed,
        "completion_tokens": tokens,
        "prompt_tokens": prompt_tokens,
        "effective_tokens_per_second": tokens / elapsed if tokens is not None and elapsed > 0 else None,
        "text_chunks": chunks,
        "finish_reason": finish_reason,
    }


def run(url, model, prompt, max_tokens, timeout, request_usage):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0, "stream": True}
    if request_usage:
        body["stream_options"] = {"include_usage": True}
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    key = os.environ.get("AIBENCH_API_KEY")
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    started = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return measure(response, started)


def percentile(values, p):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * p) - 1)]


def summarize(results):
    good = [r for r in results if "error" not in r]
    metrics = {}
    for key in ("ttft_seconds", "elapsed_seconds", "effective_tokens_per_second"):
        values = [r[key] for r in good if r[key] is not None]
        metrics[key] = {"samples": len(values),
                        "median": statistics.median(values) if values else None,
                        "p95": percentile(values, 0.95)}
    return {"successful": len(good), "failed": len(results) - len(good), "metrics": metrics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--model", required=True)
    parser.add_argument("--prompt", default="Explain the difference between RAM and storage in 150 words.")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--no-usage", action="store_true", help="Omit stream_options for incompatible servers")
    args = parser.parse_args()
    url = urlsplit(args.url)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password or url.query or url.fragment:
        parser.error("Provide an HTTP(S) endpoint without credentials, query or fragment")
    if os.environ.get("AIBENCH_API_KEY") and url.scheme == "http" and url.hostname not in ("localhost", "127.0.0.1", "::1"):
        parser.error("Use HTTPS for authenticated remote endpoints")
    if args.runs < 1 or args.warmup < 0 or args.max_tokens < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("Invalid run count, warmup count, token limit or timeout")
    results = []
    warmup_failures = 0
    for index in range(args.warmup + args.runs):
        try:
            result = run(args.url, args.model, args.prompt, args.max_tokens,
                         args.timeout, not args.no_usage)
        except urllib.error.HTTPError as exc:
            result = {"error": "HTTP " + str(exc.code)}
            exc.close()
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            result = {"error": type(exc).__name__}
        if index < args.warmup:
            warmup_failures += int("error" in result)
        else:
            results.append(result)
    summary = summarize(results)
    print(json.dumps({"schema_version": 1, "model": args.model,
                      "settings": {"runs": args.runs, "warmup": args.warmup,
                                   "max_tokens": args.max_tokens, "temperature": 0},
                      "warmup_failures": warmup_failures, "results": results,
                      "summary": summary}, indent=2))
    return int(summary["failed"] > 0 or warmup_failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
