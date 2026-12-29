"""A slow municipal page is tried again; other problems are not."""
import unittest
from unittest.mock import patch

import scrape_registers as registers


class RetryTests(unittest.TestCase):
    def run_with(self, results):
        left = list(results)

        def read():
            result = left.pop(0)
            if isinstance(result, Exception):
                raise result
            return result
        with patch.object(registers.time, "sleep") as sleep:
            try:
                return registers.patient_read(read, "x"), len(left), sleep.call_count
            except Exception as error:
                return type(error), len(left), sleep.call_count

    def test_retry(self):
        slow = registers.TimeoutException()
        self.assertEqual(self.run_with([slow, "ok"]), ("ok", 0, 1))
        self.assertEqual(self.run_with([slow, slow, slow, "ok"]), (registers.TimeoutException, 1, 2))
        self.assertEqual(self.run_with([RuntimeError("changed"), "ok"]), (RuntimeError, 1, 0))

    def test_robot_check_is_a_refusal(self):
        with self.assertRaises(RuntimeError):
            registers.stop_at_robot_check("Столична община — проверка за сигурност.", "")
        with self.assertRaises(RuntimeError):
            registers.stop_at_robot_check("", "За да потвърдите, че не сте робот - моля въведете кода")
        registers.stop_at_robot_check("Градско планиране и развитие", "Разрешения за строеж")


if __name__ == "__main__":
    unittest.main()
