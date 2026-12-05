from django.test import TestCase, override_settings

from allocations.allocation_service import run_allocation
from allocations.models import Project, Student
from allocations.policies.gender import MAN, WOMAN, GenderPolicy
from allocations.policies.team_size import TeamSizePolicy
from allocations.tests.helpers import create_user

LONE_GENDERS = [WOMAN, MAN, MAN, MAN, WOMAN, WOMAN, WOMAN, MAN]
TEAMS_OF_FOUR = {'min_team_size': 4, 'max_team_size': 4}


class RunAllocationTestCase(TestCase):

    def setUp(self):
        self.project = Project.objects.create(owner=create_user(), name='SEG')
        for number, gender in enumerate(LONE_GENDERS):
            Student.objects.create(
                project=self.project, first_name=f'Student{number}', last_name='Example',
                email=f'student{number}@example.org', gender=gender, c_score=number,
            )

    def run_with(self, gender_policy):
        policies = [TeamSizePolicy(min_size=4, max_size=4), gender_policy]
        return run_allocation(self.project, policies, TEAMS_OF_FOUR)

    def test_gender_policy_shapes_the_saved_teams(self):
        run = self.run_with(GenderPolicy(priority=1))
        self.assertEqual(run.status, 'success')
        self.assertEqual(run.violations, [])
        emails = [student['email'] for team in run.teams for student in team['students']]
        self.assertCountEqual(emails, [f'student{number}@example.org' for number in range(8)])

    def test_saved_run_keeps_student_data_after_the_cohort_changes(self):
        run = self.run_with(GenderPolicy(priority=1))
        self.project.students.all().delete()
        run.refresh_from_db()
        genders = [student['gender'] for team in run.teams for student in team['students']]
        self.assertCountEqual(genders, LONE_GENDERS)

    @override_settings(ALLOCATION_TIME_LIMIT=0)
    def test_timed_out_run_saves_the_broken_hard_conditions(self):
        run = self.run_with(GenderPolicy(is_hard=True))
        self.assertEqual(run.status, 'timed_out')
        self.assertEqual(run.teams, [])
        self.assertTrue(all(violation['is_hard'] for violation in run.violations))
