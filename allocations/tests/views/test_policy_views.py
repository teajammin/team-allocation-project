from django.test import TestCase
from django.urls import reverse

from allocations.models import SavedPolicy
from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.registry import policies_to_list
from allocations.policies.team_size import TeamSizePolicy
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
        policy = SavedPolicy.objects.get(name='SEG default')
        self.assertRedirects(response, reverse('policy_detail', args=[policy.id]))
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


class PolicyDetailTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.other = create_user('janedoe', 'Jane', 'Doe')
        self.client.force_login(self.user)
        self.policy = SavedPolicy.objects.create(owner=self.user, name='SEG default')
        self.policy.save_new_version(policies_to_list([
            TeamSizePolicy(min_size=4, max_size=5),
            AttainmentPolicy(max_spread=15, priority=2),
        ]), self.user, 'first try')
        self.policy.save_new_version(policies_to_list([
            TeamSizePolicy(min_size=4, max_size=5),
            AttainmentPolicy(max_spread=10, priority=2),
        ]), self.user)

    def get(self, policy):
        return self.client.get(reverse('policy_detail', args=[policy.id]))

    def test_shows_every_version_newest_first(self):
        response = self.get(self.policy)
        self.assertEqual([item['version'].number for item in response.context['versions']], [2, 1])

    def test_shows_rules_and_note(self):
        response = self.get(self.policy)
        self.assertContains(response, 'Prior attainment (soft, priority 2): max_spread 15')
        self.assertContains(response, 'first try')

    def test_other_users_private_policy_is_hidden(self):
        private = SavedPolicy.objects.create(owner=self.other, name='Private')
        self.assertEqual(self.get(private).status_code, 404)

    def test_other_users_shared_policy_is_shown(self):
        shared = SavedPolicy.objects.create(owner=self.other, name='Shared', is_shared=True)
        self.assertEqual(self.get(shared).status_code, 200)


class PolicyEditTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.client.force_login(self.user)
        self.policy = SavedPolicy.objects.create(owner=self.user, name='SEG default')
        self.policy.save_new_version(policies_to_list([
            TeamSizePolicy(min_size=4, max_size=5),
            AttainmentPolicy(max_spread=15, priority=2),
        ]), self.user)
        self.url = reverse('policy_edit', args=[self.policy.id])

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

    def test_form_is_filled_from_latest_version(self):
        response = self.client.get(self.url)
        initial = response.context['form'].initial
        self.assertTrue(initial['use_attainment'])
        self.assertEqual(initial['max_spread'], 15)
        self.assertEqual(initial['attainment_priority'], 2)

    def test_changes_are_saved_as_a_new_version(self):
        response = self.client.post(self.url, self.form_data(max_spread=10, note='tighter'))
        self.assertRedirects(response, reverse('policy_detail', args=[self.policy.id]))
        latest = self.policy.latest_version()
        self.assertEqual(latest.number, 2)
        self.assertEqual(latest.rules[1]['settings'], {'max_spread': 10})
        self.assertEqual(latest.note, 'tighter')

    def test_old_version_is_kept(self):
        self.client.post(self.url, self.form_data(max_spread=10))
        first = self.policy.versions.get(number=1)
        self.assertEqual(first.rules[1]['settings'], {'max_spread': 15})

    def test_no_new_version_when_rules_are_the_same(self):
        self.client.post(self.url, self.form_data(name='Renamed'))
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.name, 'Renamed')
        self.assertEqual(self.policy.versions.count(), 1)

    def test_only_the_owner_can_edit(self):
        other = create_user('janedoe', 'Jane', 'Doe')
        self.policy.is_shared = True
        self.policy.save()
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.url).status_code, 404)


class PolicyCompareTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.client.force_login(self.user)
        self.policy = SavedPolicy.objects.create(owner=self.user, name='SEG default')
        for spread in [15, 10, 5]:
            self.policy.save_new_version(policies_to_list([
                TeamSizePolicy(min_size=4, max_size=5),
                AttainmentPolicy(max_spread=spread, priority=2),
            ]), self.user)
        self.url = reverse('policy_compare', args=[self.policy.id])

    def test_defaults_to_the_two_newest_versions(self):
        response = self.client.get(self.url)
        self.assertEqual(response.context['old'].number, 2)
        self.assertEqual(response.context['new'].number, 3)
        self.assertContains(response, 'Prior attainment: max_spread 10 to 5')

    def test_chosen_versions_are_compared(self):
        response = self.client.get(self.url, {'old': 1, 'new': 3})
        self.assertContains(response, 'Prior attainment: max_spread 15 to 5')

    def test_same_version_shows_no_changes(self):
        response = self.client.get(self.url, {'old': 2, 'new': 2})
        self.assertEqual(response.context['changes'], [])
        self.assertContains(response, 'No differences')

    def test_unknown_version_falls_back_to_default(self):
        response = self.client.get(self.url, {'old': 'abc', 'new': 99})
        self.assertEqual(response.context['old'].number, 2)
        self.assertEqual(response.context['new'].number, 3)

    def test_single_version_redirects_to_detail(self):
        single = SavedPolicy.objects.create(owner=self.user, name='Single')
        single.save_new_version(policies_to_list([TeamSizePolicy(min_size=4, max_size=5)]), self.user)
        response = self.client.get(reverse('policy_compare', args=[single.id]))
        self.assertRedirects(response, reverse('policy_detail', args=[single.id]))
