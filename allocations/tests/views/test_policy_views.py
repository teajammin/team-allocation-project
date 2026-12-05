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
