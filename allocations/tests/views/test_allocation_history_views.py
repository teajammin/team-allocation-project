from django.test import TestCase
from django.urls import reverse

from allocations.models import Project, SavedPolicy, Student
from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.registry import policies_to_list
from allocations.policies.team_size import TeamSizePolicy
from allocations.tests.helpers import create_user


class AllocationHistoryViewTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.client.force_login(self.user)
        self.project = Project.objects.create(owner=self.user, name='SEG')
        for number in range(8):
            Student.objects.create(
                project=self.project, first_name=f'Student{number}', last_name='Example',
                email=f'student{number}@example.org', gender='1', c_score=number * 10,
            )
        self.policy = SavedPolicy.objects.create(owner=self.user, name='SEG default')
        self.policy.save_new_version(policies_to_list([
            TeamSizePolicy(min_size=4, max_size=4),
            AttainmentPolicy(max_spread=15, priority=2),
        ]), self.user)
        self.client.post(reverse('allocation_create', args=[self.project.id]), {
            'saved_policy': self.policy.id, 'min_team_size': 2, 'max_team_size': 2,
        })
        self.run = self.project.allocation_runs.get()
        self.run_url = reverse('allocation_run_detail', args=[self.project.id, self.run.id])

    def test_run_page_shows_the_policy_and_cohort_used(self):
        response = self.client.get(self.run_url)
        self.assertContains(response, 'SEG default v1')
        self.assertContains(response, 'Prior attainment (soft, priority 2): max_spread 15')
        self.assertContains(response, '8 students, as they were when this run was made')
        self.assertContains(response, '<td>Woman</td>', count=8, html=True)

    def test_run_page_still_explains_the_run_after_the_cohort_and_policy_change(self):
        self.project.students.all().delete()
        self.policy.save_new_version(policies_to_list([TeamSizePolicy(min_size=2, max_size=3)]), self.user)
        response = self.client.get(self.run_url)
        self.assertContains(response, 'max_spread 15')
        self.assertContains(response, 'student7@example.org')

    def test_run_page_says_when_the_saved_policy_was_deleted(self):
        self.policy.delete()
        response = self.client.get(self.run_url)
        self.assertContains(response, 'SEG default v1 (this saved policy has since been deleted)')
        self.assertContains(response, 'max_spread 15')

    def test_project_page_summarises_each_run(self):
        response = self.client.get(reverse('project_detail', args=[self.project.id]))
        self.assertContains(response, 'SEG default v1, 8 students')
