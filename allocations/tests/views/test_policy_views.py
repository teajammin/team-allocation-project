from django.test import TestCase
from django.urls import reverse

from allocations.models import SavedPolicy
from allocations.tests.helpers import create_user


class PolicyListTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.other = create_user('janedoe', 'Jane', 'Doe')
        self.url = reverse('policy_list')

    def test_redirects_when_logged_out(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_shows_own_and_shared_policies(self):
        SavedPolicy.objects.create(owner=self.user, name='Mine')
        SavedPolicy.objects.create(owner=self.other, name='Shared one', is_shared=True)
        SavedPolicy.objects.create(owner=self.other, name='Private one')
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(response, 'Mine')
        self.assertContains(response, 'Shared one')
        self.assertNotContains(response, 'Private one')

    def test_students_are_blocked(self):
        self.user.is_student = True
        self.user.save()
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)


class PolicyCreateTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.client.force_login(self.user)
        self.url = reverse('policy_create')

    def form_data(self, **changes):
        data = {
            'name': 'SEG default',
            'min_team_size': 4,
            'max_team_size': 5,
            'use_attainment': 'on',
            'attainment_priority': 2,
            'max_spread': 15,
        }
        data.update(changes)
        return data

    def test_form_is_shown(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Prior attainment')

    def test_valid_form_saves_version_one(self):
        response = self.client.post(self.url, self.form_data())
        self.assertRedirects(response, reverse('policy_list'))
        policy = SavedPolicy.objects.get(name='SEG default')
        version = policy.latest_version()
        self.assertEqual(version.number, 1)
        self.assertEqual([rule['type'] for rule in version.rules], ['team_size', 'attainment'])
        self.assertEqual(version.rules[1]['settings'], {'max_spread': 15})
        self.assertEqual(version.rules[1]['priority'], 2)

    def test_hard_rule_is_saved_as_hard(self):
        self.client.post(self.url, self.form_data(use_gender='on', gender_is_hard='on'))
        rules = SavedPolicy.objects.get().latest_version().rules
        self.assertTrue(rules[1]['is_hard'])

    def test_unticked_rules_are_left_out(self):
        self.client.post(self.url, self.form_data(use_attainment=''))
        rules = SavedPolicy.objects.get().latest_version().rules
        self.assertEqual([rule['type'] for rule in rules], ['team_size'])

    def test_min_bigger_than_max_is_rejected(self):
        response = self.client.post(self.url, self.form_data(min_team_size=6))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SavedPolicy.objects.exists())

    def test_same_attribute_needs_a_column(self):
        response = self.client.post(self.url, self.form_data(use_same_attribute='on'))
        self.assertContains(response, 'Enter the column')
        self.assertFalse(SavedPolicy.objects.exists())
