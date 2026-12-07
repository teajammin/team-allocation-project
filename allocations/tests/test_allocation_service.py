from types import SimpleNamespace

from django.test import TestCase, override_settings

from allocations.allocation_service import run_allocation
from allocations.allocator.team import Team
from allocations.models import FORM_POLICY_LABEL, Project, SavedPolicy, Student
from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.base import get_violations
from allocations.policies.gender import MAN, WOMAN, GenderPolicy
from allocations.policies.registry import policies_from_list, policies_to_list
from allocations.policies.team_size import TeamSizePolicy
from allocations.tests.helpers import create_user

LONE_GENDERS = [WOMAN, MAN, MAN, MAN, WOMAN, WOMAN, WOMAN, MAN]
EMAILS = [f'student{number}@example.org' for number in range(len(LONE_GENDERS))]


def teams_from_snapshot(run):
    """Rebuild a run's saved teams as Team objects the policies can evaluate."""
    return [
        Team(team['name'], [SimpleNamespace(**student) for student in team['students']])
        for team in run.teams
    ]


class CohortTestCase(TestCase):
    """Sets up a project with eight students, four of each gender."""

    def setUp(self):
        self.user = create_user()
        self.project = Project.objects.create(owner=self.user, name='SEG')
        for number, gender in enumerate(LONE_GENDERS):
            Student.objects.create(
                project=self.project, first_name=f'Student{number}', last_name='Example',
                email=EMAILS[number], gender=gender, c_score=number,
            )


class RunAllocationTestCase(CohortTestCase):

    def run_with(self, *policies, policy_version=None):
        return run_allocation(self.project, [TeamSizePolicy(min_size=4, max_size=4), *policies], policy_version)

    def test_gender_policy_shapes_the_saved_teams(self):
        run = self.run_with(GenderPolicy(priority=1))
        self.assertEqual(run.status, 'success')
        self.assertEqual(run.violations, [])
        emails = [student['email'] for team in run.teams for student in team['students']]
        self.assertCountEqual(emails, EMAILS)

    def test_saved_run_keeps_student_data_after_the_cohort_changes(self):
        run = self.run_with(GenderPolicy(priority=1))
        self.project.students.all().delete()
        run.refresh_from_db()
        genders = [student['gender'] for team in run.teams for student in team['students']]
        self.assertCountEqual(genders, LONE_GENDERS)
        self.assertCountEqual([student['email'] for student in run.cohort], EMAILS)

    @override_settings(ALLOCATION_TIME_LIMIT=0)
    def test_timed_out_run_saves_the_broken_hard_conditions_and_the_cohort(self):
        run = self.run_with(GenderPolicy(is_hard=True))
        self.assertEqual(run.status, 'timed_out')
        self.assertEqual(run.teams, [])
        self.assertTrue(all(violation['is_hard'] for violation in run.violations))
        self.assertCountEqual([student['email'] for student in run.cohort], EMAILS)

    def test_form_run_saves_its_rules_and_form_label(self):
        policies = [TeamSizePolicy(min_size=4, max_size=4), GenderPolicy(priority=1)]
        run = run_allocation(self.project, policies)
        self.assertEqual(run.policies, policies_to_list(policies))
        self.assertEqual((run.min_team_size, run.max_team_size), (4, 4))
        self.assertIsNone(run.policy_version)
        self.assertEqual(run.policy_label, FORM_POLICY_LABEL)

    def test_saved_rules_rebuild_the_violations_the_run_reported(self):
        run = self.run_with(AttainmentPolicy(max_spread=0, priority=2))
        run.refresh_from_db()
        rebuilt = get_violations(teams_from_snapshot(run), policies_from_list(run.policies))
        self.assertTrue(run.violations)
        self.assertCountEqual([violation.message for violation in rebuilt],
                              [violation['message'] for violation in run.violations])


class SavedPolicyHistoryTestCase(CohortTestCase):

    def setUp(self):
        super().setUp()
        self.policy = SavedPolicy.objects.create(owner=self.user, name='SEG default')
        self.first = self.policy.save_new_version(
            policies_to_list([TeamSizePolicy(min_size=4, max_size=4), GenderPolicy(priority=1)]), self.user,
        )
        self.run = run_allocation(self.project, self.first.build_policies(), self.first)

    def test_run_records_the_version_it_used(self):
        self.assertEqual(self.run.policy_version, self.first)
        self.assertEqual(self.run.policy_label, 'SEG default v1')
        self.assertEqual(self.run.policies, self.first.rules)

    def test_new_version_does_not_change_an_earlier_run(self):
        self.policy.save_new_version(policies_to_list([TeamSizePolicy(min_size=2, max_size=3)]), self.user)
        self.run.refresh_from_db()
        self.assertEqual(self.run.policy_version, self.first)
        self.assertEqual(self.run.policies, self.first.rules)

    def test_deleting_the_saved_policy_keeps_the_run_and_its_rules(self):
        rules = self.first.rules
        self.policy.delete()
        self.run.refresh_from_db()
        self.assertIsNone(self.run.policy_version)
        self.assertTrue(self.run.saved_policy_deleted)
        self.assertEqual(self.run.policy_label, 'SEG default v1')
        self.assertEqual(self.run.policies, rules)
