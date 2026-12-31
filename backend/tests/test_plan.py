from django.test import SimpleTestCase

from scripts.next_step import PLAN, next_step, read_steps


def plan(*rows):
    return '\n'.join(f'| {number} | Title | {needs} | {status} |' for number, needs, status in rows)


class PlanTests(SimpleTestCase):
    def test_project_plan_is_valid(self):
        if not PLAN.exists():
            self.skipTest('documentation is not part of this copy')
        read_steps(PLAN.read_text(encoding='utf-8'))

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
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                read_steps(plan(*rows))
