from django.test import TestCase
from django.urls import reverse

from allocations.models import Project, Student
from allocations.tests.cohort_helpers import csv_upload, reg_upload, marks_upload
from allocations.tests.helpers import create_user


class TwoFileUploadViewTests(TestCase):
    def setUp(self):
        self.owner = create_user('owner')
        self.client.force_login(self.owner)
        self.project = Project.objects.create(owner=self.owner, name='Existing project')
        self.old = Student.objects.create(
            project=self.project, first_name='Old', last_name='Student', email='old@example.org',
        )
        self.url = reverse('cohort_upload', args=[self.project.pk])

    def files(self):
        return {
            'registrations_file': reg_upload([
                {'first_name': 'Alice', 'last_name': 'Student', 'email': 'alice@example.org'},
                {'first_name': 'Missing', 'last_name': 'Marks', 'email': 'missing@example.org'},
            ]),
            'marks_file': marks_upload([
                {'name': 'Alice Student', 'email': 'alice@example.org', 'c-score': '0'},
                {'name': 'Unregistered', 'email': 'outsider@example.org', 'c-score': '50'},
            ]),
        }

    def test_create_with_two_files_displays_mismatch_report(self):
        response = self.client.post(reverse('project_create'), dict(self.files(), name='New project'))
        self.assertContains(response, 'Import complete')
        self.assertContains(response, 'missing@example.org')
        self.assertContains(response, 'outsider@example.org')
        project = Project.objects.get(name='New project')
        self.assertEqual(project.students.count(), 2)
        self.assertEqual(project.students.get(email='alice@example.org').c_score, 0)

    def test_replace_with_two_files_and_report(self):
        response = self.client.post(self.url, self.files())
        self.assertContains(response, 'Registered students without marks')
        self.assertFalse(Student.objects.filter(pk=self.old.pk).exists())
        self.assertEqual(self.project.students.count(), 2)

    def test_invalid_marks_preserve_original_cohort(self):
        files = self.files()
        files['marks_file'] = csv_upload('name,email,c-score\nAlice,alice@example.org,101\n')
        response = self.client.post(self.url, files)
        self.assertContains(response, 'Marks:')
        self.assertEqual(list(self.project.students.all()), [self.old])

    def test_partial_or_mixed_upload_is_rejected(self):
        for files in [
            {'registrations_file': self.files()['registrations_file']},
            dict(self.files(), cohort_file=csv_upload('first_name,last_name,email\nA,B,a@example.org\n')),
        ]:
            response = self.client.post(self.url, files)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(list(self.project.students.all()), [self.old])

    def test_another_user_cannot_upload_or_read_report(self):
        self.client.force_login(create_user('otherowner'))
        self.assertEqual(self.client.post(self.url, self.files()).status_code, 404)
        self.assertEqual(list(self.project.students.all()), [self.old])

    def test_owner_can_start_empty_for_registration(self):
        response = self.client.post(reverse('project_create'), {'name': 'Self registration', 'start_empty': 'on'})
        project = Project.objects.get(name='Self registration')
        self.assertRedirects(response, reverse('project_detail', args=[project.pk]))
        self.assertFalse(project.students.exists())

    def test_start_empty_cannot_silently_discard_uploaded_files(self):
        response = self.client.post(reverse('project_create'), dict(self.files(), name='Invalid', start_empty='on'))
        self.assertContains(response, 'leave all CSV uploads blank')
        self.assertFalse(Project.objects.filter(name='Invalid').exists())
