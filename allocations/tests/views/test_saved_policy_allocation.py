from django.test import TestCase
from django.urls import reverse

from allocations.models import AllocationRun, Project, SavedPolicy, Student
from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.registry import policies_to_list
from allocations.policies.team_size import TeamSizePolicy
from allocations.tests.helpers import create_user


class AllocateWithSavedPolicyTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.client.force_login(self.user)
        self.project = Project.objects.create(owner=self.user, name='SEG')
        for number in range(8):
            Student.objects.create(
                project=self.project, first_name=f'Student{number}', last_name='Example',
                email=f'student{number}@example.org', c_score=number * 10,
            )
        self.policy = SavedPolicy.objects.create(owner=self.user, name='SEG default')
        self.policy.save_new_version(policies_to_list([TeamSizePolicy(min_size=4, max_size=5)]), self.user)
        self.policy.save_new_version(policies_to_list([
            TeamSizePolicy(min_size=4, max_size=4),
            AttainmentPolicy(max_spread=15, priority=2),
        ]), self.user)
        self.url = reverse('allocation_create', args=[self.project.id])

    def form_data(self, **changes):
        data = {'min_team_size': 2, 'max_team_size': 2}
        data.update(changes)
        return data

    def test_dropdown_lists_saved_policies(self):
        response = self.client.get(reverse('project_detail', args=[self.project.id]))
        self.assertContains(response, 'Use a saved policy')
        self.assertContains(response, 'SEG default')

    def test_saved_policy_rules_are_used(self):
        self.client.post(self.url, self.form_data(saved_policy=self.policy.id))
        run = AllocationRun.objects.get()
        self.assertEqual(run.min_team_size, 4)
        self.assertEqual(run.max_team_size, 4)
        self.assertEqual(run.policy_version, self.policy.latest_version())
        self.assertEqual(run.policies, self.policy.latest_version().rules)
        self.assertEqual(len(run.teams), 2)

    def test_form_options_are_used_when_no_policy_is_picked(self):
        self.client.post(self.url, self.form_data())
        run = AllocationRun.objects.get()
        self.assertEqual(run.max_team_size, 2)
        self.assertIsNone(run.policy_version)
        self.assertEqual(run.policies[0]['settings'], {'min_size': 2, 'max_size': 2})

    def test_other_users_private_policy_cannot_be_used(self):
        private = SavedPolicy.objects.create(owner=create_user('janedoe', 'Jane', 'Doe'), name='Private')
        private.save_new_version(policies_to_list([TeamSizePolicy(min_size=4, max_size=4)]), private.owner)
        response = self.client.post(self.url, self.form_data(saved_policy=private.id))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AllocationRun.objects.exists())
