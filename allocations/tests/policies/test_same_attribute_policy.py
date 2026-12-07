from types import SimpleNamespace

from django.test import SimpleTestCase

from allocations.policies.same_attribute import SameAttributePolicy


def make_team(name, *values):
    students = [SimpleNamespace(extra={"programme": v}) for v in values]
    return SimpleNamespace(name=name, students=students)


class SameAttributePolicyTests(SimpleTestCase):
    def setUp(self):
        self.policy = SameAttributePolicy(column="programme", priority=4)

    def check(self, *values):
        return self.policy.evaluate([make_team("Team 1", *values)])

    def test_all_same_passes(self):
        self.assertEqual(self.check("CS", "CS", "CS"), [])

    def test_different_values_fail(self):
        violations = self.check("CS", "CS", "Maths")
        self.assertEqual(len(violations), 1)
        self.assertIn("CS, Maths", violations[0].message)

    def test_blank_and_missing_ignored(self):
        self.assertEqual(self.check("CS", "", None, "CS"), [])

    def test_severity_counts_extra_values(self):
        violations = self.check("CS", "Maths", "Physics")
        self.assertEqual(violations[0].severity, 2)

    def test_student_without_extra_data(self):
        team = SimpleNamespace(
            name="Team 1",
            students=[SimpleNamespace(extra=None)],
        )
        self.assertEqual(self.policy.evaluate([team]), [])

    def test_self_reported_codes_and_csv_labels_are_equivalent(self):
        for column, label in [('schedule', 'Yes'), ('ambition', 'Exceed workload')]:
            team = SimpleNamespace(name='Team 1', students=[
                SimpleNamespace(extra={column: value})
                for value in ['1', f'1: {label}', ' 1 : ' + label, '0', '0: Not disclosed', '', None]
            ])
            policy = SameAttributePolicy(column)
            self.assertEqual(policy.evaluate([team]), [])
            team.students.append(SimpleNamespace(extra={column: '2'}))
            self.assertEqual(len(policy.evaluate([team])), 1)

    def test_arbitrary_columns_are_not_interpreted_as_category_codes(self):
        self.assertEqual(len(self.check('1: Computing', '1: Maths')), 1)
        self.assertEqual(len(self.check('0', 'CS')), 1)

    def test_unknown_self_reported_values_are_not_silently_ignored(self):
        team = SimpleNamespace(name='Team 1', students=[
            SimpleNamespace(extra={'schedule': value}) for value in ['1', '9: Unknown']
        ])
        self.assertEqual(len(SameAttributePolicy('schedule').evaluate([team])), 1)
