import contextlib
import io
import unittest

from chat_xmpp.loadtest import report, summarize


def block(direction: str, **overrides: int) -> dict[str, str | int | float | None]:
    return {
        "direction": direction,
        "clients": 50,
        "expected": 500,
        "logins_ok": 50,
        "logins_failed": 0,
        "sent": 500,
        "delivered": 500,
        "lost": 0,
        "p50": 10,
        "p95": 20,
        "p99": 30,
        "max": 40,
        **overrides,
    }


def run_report(*blocks: dict[str, str | int | float | None]) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = report(list(blocks))
    return code, out.getvalue()


class SummarizeTest(unittest.TestCase):
    def test_nearest_rank_percentiles(self) -> None:
        latencies = [i / 100 for i in range(1, 101)]

        result = summarize(latencies, 100)

        self.assertEqual(
            result,
            {"delivered": 100, "lost": 0, "p50": 500, "p95": 950, "p99": 990, "max": 1000},
        )

    def test_a_message_later_than_thirty_seconds_is_lost_and_left_out_of_the_percentiles(
        self,
    ) -> None:
        result = summarize([0.1] * 9 + [31.0], 10)

        self.assertEqual((result["delivered"], result["lost"]), (9, 1))
        self.assertEqual(result["max"], 100)

    def test_messages_never_received_are_lost(self) -> None:
        result = summarize([0.1] * 8, 10)

        self.assertEqual((result["delivered"], result["lost"]), (8, 2))

    def test_no_delivery_gives_no_latency(self) -> None:
        result = summarize([], 10)

        self.assertEqual(
            result,
            {"delivered": 0, "lost": 10, "p50": None, "p95": None, "p99": None, "max": None},
        )


class ReportTest(unittest.TestCase):
    def test_a_clean_run_passes(self) -> None:
        code, printed = run_report(block("A to B"), block("B to A"))

        self.assertEqual(code, 0)
        self.assertIn("RESULT: PASS", printed)
        self.assertIn("A to B", printed)
        self.assertIn("B to A", printed)

    def test_a_lost_message_fails(self) -> None:
        code, printed = run_report(block("A to B"), block("B to A", lost=1, delivered=499))

        self.assertEqual(code, 1)
        self.assertIn("RESULT: FAIL", printed)

    def test_a_failed_login_fails_even_with_nothing_lost(self) -> None:
        code, printed = run_report(
            block("A to B", logins_failed=1, logins_ok=49), block("B to A")
        )

        self.assertEqual(code, 1)
        self.assertIn("RESULT: FAIL", printed)

    def test_a_direction_that_sent_nothing_fails(self) -> None:
        code, printed = run_report(
            block("A to B"), block("B to A", sent=0, delivered=0, p50=None, p95=None)
        )

        self.assertEqual(code, 1)
        self.assertIn("RESULT: FAIL", printed)
        self.assertIn("n/a", printed)

    def test_a_short_send_fails_even_with_nothing_lost(self) -> None:
        code, printed = run_report(block("A to B", sent=490, delivered=490), block("B to A"))

        self.assertEqual(code, 1)
        self.assertIn("RESULT: FAIL", printed)


if __name__ == "__main__":
    unittest.main()
