from django.test import SimpleTestCase

from scripts.next_step import LOG, TASKS, details, next_step, read_log, read_steps, with_summary


def plan(*rows):
    return '\n'.join(f'| {number} | Title | {needs} | {status} |' for number, needs, status in rows)


class PlanTests(SimpleTestCase):
    def test_project_plan_is_valid(self):
        if not TASKS.exists():
            self.skipTest('documentation is not part of this copy')
        text = TASKS.read_text(encoding='utf-8')
        self.assertEqual(text, with_summary(text), 'run "make progress"')
        for number in read_steps(text):
            details(number)
        read_log(LOG.read_text(encoding='utf-8'))

    def test_next_step_waits_for_what_it_needs(self):
        steps = read_steps(plan(('1.1', '-', 'done'), ('1.2', '1.3', 'todo'), ('1.3', '1.1', 'todo')))
        self.assertEqual(next_step(steps), '1.3')

    def test_step_in_progress_comes_first(self):
        steps = read_steps(plan(('1.1', '-', 'todo'), ('1.2', '-', 'doing')))
        self.assertEqual(next_step(steps), '1.2')

    def test_mistakes_are_refused(self):
        for rows in (
            [('1.1', '-', 'finished')],
            [('1.1', '9.9', 'todo')],
            [('1.1', '-', 'todo'), ('1.2', '1.1', 'done')],
            [('1.1', '-', 'todo'), ('1.1', '-', 'todo')],
            [('1.1', '-', 'doing'), ('1.2', '-', 'doing')],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                read_steps(plan(*rows))

    def test_summary_follows_the_table(self):
        text = (
            '<!-- progress:start -->\nold\n<!-- progress:end -->\n## Phase 1: Base\n'
            + plan(('1.1', '-', 'done'), ('1.2', '1.1', 'todo'))
            + '\n'
        )
        updated = with_summary(text)
        self.assertIn('**Next: 1.2 Title**', updated)
        self.assertIn('| 1. Base | 1 of 2 |', updated)
        self.assertNotIn('old', updated)
        self.assertEqual(updated, with_summary(updated))

    def test_log_stays_short(self):
        entry = '## 2026-01-01 | 1.1 | AI | finished\n- Done: x\n\n'
        self.assertEqual(len(read_log(entry * 10)), 10)
        for text in ('', entry * 11, entry + 'word ' * 200):
            with self.subTest(length=len(text)), self.assertRaises(ValueError):
                read_log(text)
