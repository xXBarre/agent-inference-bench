import unittest

from bench import events, measure, percentile, summarize


def sse(*frames):
    return [line for frame in frames for line in (b"data: " + frame + b"\n", b"\n")]


class BenchmarkTests(unittest.TestCase):
    def test_sse_multiline(self):
        self.assertEqual(list(events([b": comment\n", b"data: one\n", b"data: two\n", b"\n"])), ["one\ntwo"])

    def test_usage_and_ttft(self):
        lines = sse(b'{"choices":[{"delta":{"role":"assistant"}}]}',
                    b'{"choices":[{"delta":{"content":"hello"}}]}',
                    b'{"choices":[{"delta":{"content":" world"},"finish_reason":"stop"}]}',
                    b'{"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":4}}',
                    b"[DONE]")
        times = iter([1.0, 3.0])
        r = measure(lines, 0, lambda: next(times))
        self.assertEqual(r["ttft_seconds"], 1)
        self.assertEqual(r["elapsed_seconds"], 3)
        self.assertEqual(r["completion_tokens"], 4)
        self.assertEqual(r["prompt_tokens"], 10)
        self.assertAlmostEqual(r["effective_tokens_per_second"], 4 / 3)
        self.assertEqual(r["text_chunks"], 2)

    def test_missing_usage(self):
        r = measure(sse(b'{"choices":[{"delta":{"content":"hi"}}]}', b"[DONE]"),
                    0, lambda: 1)
        self.assertIsNone(r["completion_tokens"])
        self.assertIsNone(r["effective_tokens_per_second"])

    def test_truncated_stream(self):
        with self.assertRaises(ValueError):
            measure(sse(b'{"choices":[{"delta":{"content":"hi"}}]}'), 0, lambda: 1)

    def test_empty_completion(self):
        with self.assertRaises(ValueError):
            measure(sse(b"[DONE]"), 0, lambda: 1)

    def test_server_error(self):
        with self.assertRaises(ValueError):
            measure(sse(b'{"error":{"message":"failure"}}'), 0, lambda: 1)

    def test_percentile(self):
        self.assertEqual(percentile([3, 1, 2], .95), 3)
        self.assertIsNone(percentile([], .95))

    def test_summary_excludes_failures_and_missing_usage(self):
        r = summarize([{"error": "timeout"}, {"ttft_seconds": 1, "elapsed_seconds": 2,
                       "effective_tokens_per_second": None}])
        self.assertEqual(r["failed"], 1)
        self.assertEqual(r["successful"], 1)
        self.assertIsNone(r["metrics"]["effective_tokens_per_second"]["median"])


if __name__ == "__main__":
    unittest.main()
