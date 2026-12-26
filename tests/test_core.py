import importlib.util
import tempfile
import unittest
from datetime import date
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "Danya_Hub_Lite.py"
SPEC = importlib.util.spec_from_file_location("danya_hub_lite", SOURCE)
APP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(APP)


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = APP.Store(Path(self.temp.name) / "test.db")

    def tearDown(self):
        self.temp.cleanup()

    def test_tasks_persist_and_toggle(self):
        self.store.add_task("Проверить задачи")
        task = self.store.tasks()[0]
        self.assertEqual(task["task"], "Проверить задачи")
        self.store.set_task_done(task["id"], True)
        self.assertEqual(self.store.tasks()[0]["done"], 1)

    def test_notes_create_update_delete(self):
        self.store.save_note(None, "Заметка", "Текст")
        note = self.store.notes()[0]
        self.assertEqual(note["body"], "Текст")
        self.store.save_note(note["id"], "Новое имя", "Обновлено")
        self.assertEqual(self.store.notes()[0]["title"], "Новое имя")
        self.store.delete_note(note["id"])
        self.assertEqual(len(self.store.notes()), 0)

    def test_calendar_events(self):
        day = date(2026, 12, 26)
        self.store.add_event(day, "12:30", "Событие", "")
        self.assertEqual(self.store.events_for(day)[0]["title"], "Событие")

    def test_calculator(self):
        self.assertEqual(APP.safe_calculate("2*(3+4)"), 14)
        self.assertEqual(APP.safe_calculate("2**3"), 8)

    def test_calculator_rejects_python_execution(self):
        for expression in ("__import__('os').system('x')", "open('x')", "2**99"):
            with self.assertRaises(Exception):
                APP.safe_calculate(expression)


if __name__ == "__main__":
    unittest.main()
