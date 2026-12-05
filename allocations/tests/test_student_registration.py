from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from allocations.models import AllocationRun, Project, RegistrationInvitation, Student
from allocations.tests.helpers import create_user


class StudentRegistrationTests(TestCase):
    def setUp(self):
        self.owner = create_user('owner')
        self.account = create_user('learner')
        self.account.is_student = True
        self.account.save()
        self.other = create_user('other')
        self.other.is_student = True
        self.other.save()
        self.project = Project.objects.create(owner=self.owner, name='Private project')
        self.invitation = RegistrationInvitation.objects.create(
            project=self.project, user=self.account, email=self.account.email,
        )
        self.url = reverse('student_registration', args=[self.invitation.pk])
        self.invite_url = reverse('registration_invite', args=[self.project.pk])
        self.client.force_login(self.account)
        self.data = {
            'first_name': 'Alice', 'last_name': 'Learner', 'gender': '1', 'ethnicity': '4',
            'schedule': '1', 'ambition': '2',
        }

    def test_requires_login_and_account_bound_invitation(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 404)
        self.assertFalse(Student.objects.exists())

    def test_registration_creates_one_student_and_can_be_updated(self):
        for name in ['Alice', 'Updated']:
            response = self.client.post(self.url, dict(self.data, first_name=name))
            self.assertRedirects(response, reverse('dashboard'))
        student = self.project.students.get()
        self.assertEqual(student.first_name, 'Updated')
        self.assertEqual(student.email, self.account.email)
        self.assertEqual(student.extra, {'schedule': '1', 'ambition': '2'})
        self.assertIsNone(student.c_score)
        self.invitation.refresh_from_db()
        self.assertIsNotNone(self.invitation.submitted_at)

    def test_form_shows_only_self_reported_fields(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Grades are provided by staff')
        self.assertNotContains(response, 'name="c_score"')
        self.assertNotContains(response, 'name="email"')

    def test_forged_fields_cannot_change_identity_marks_or_staff_attributes(self):
        student = Student.objects.create(
            project=self.project, email=self.account.email.upper(), first_name='Old', last_name='Name',
            c_score=85, extra={'course': 'Computing', 'schedule': '2'},
        )
        self.client.post(self.url, dict(
            self.data, c_score='100', email=self.other.email, project='999', user=self.other.pk,
            is_superuser='on', is_student='', extra='{}',
        ))
        student.refresh_from_db()
        self.account.refresh_from_db()
        self.assertEqual(student.c_score, 85)
        self.assertEqual(student.email, self.account.email.upper())
        self.assertEqual(student.extra['course'], 'Computing')
        self.assertEqual(student.extra['schedule'], '1')
        self.assertEqual(self.project.students.count(), 1)
        self.assertFalse(self.account.is_superuser)
        self.assertTrue(self.account.is_student)

    def test_changing_profile_email_does_not_claim_another_record(self):
        old_email = self.invitation.email
        self.account.email = 'changed@example.org'
        self.account.save()
        self.client.post(self.url, self.data)
        self.assertEqual(self.project.students.get().email, old_email)

    def test_invalid_input_never_writes_student_or_submission_time(self):
        for invalid in [{'gender': '9'}, {'first_name': ''}, {'schedule': '9'}, {'ambition': '9'}]:
            response = self.client.post(self.url, dict(self.data, **invalid))
            self.assertEqual(response.status_code, 200)
            self.assertFalse(Student.objects.exists())
        self.invitation.refresh_from_db()
        self.assertIsNone(self.invitation.submitted_at)

    def test_optional_attributes_can_be_cleared(self):
        self.client.post(self.url, self.data)
        self.client.post(self.url, {'first_name': 'Alice', 'last_name': 'Learner'})
        student = self.project.students.get()
        self.assertIsNone(student.gender)
        self.assertIsNone(student.ethnicity)
        self.assertEqual(student.extra, {})

    def test_student_cannot_access_staff_endpoints_even_if_project_owner(self):
        self.project.owner = self.account
        self.project.save()
        run = AllocationRun.objects.create(
            project=self.project, status='success', message='Saved', min_team_size=1, max_team_size=1,
        )
        endpoints = [
            ('project_detail', [self.project.pk]), ('cohort_upload', [self.project.pk]),
            ('allocation_create', [self.project.pk]), ('registration_invite', [self.project.pk]),
            ('allocation_run_detail', [self.project.pk, run.pk]),
            ('allocation_export', [self.project.pk, run.pk]),
        ]
        for name, args in endpoints:
            for method in (self.client.get, self.client.post):
                self.assertEqual(method(reverse(name, args=args)).status_code, 404)
        self.assertEqual(self.client.post(reverse('project_create')).status_code, 403)
        self.assertNotContains(self.client.get(reverse('project_list')), self.project.name)
        self.assertEqual(self.client.get(reverse('user_list')).status_code, 403)

    def test_dashboard_does_not_disclose_other_students_invitations(self):
        private = Project.objects.create(owner=self.owner, name='Other private cohort')
        RegistrationInvitation.objects.create(project=private, user=self.other, email=self.other.email)
        response = self.client.get(reverse('dashboard'))
        self.assertContains(response, self.project.name)
        self.assertNotContains(response, private.name)
        self.assertNotContains(response, self.other.email)

    def test_only_owner_can_grant_and_revoke_access(self):
        self.client.force_login(create_user('otherowner'))
        self.assertEqual(self.client.post(self.invite_url, {'username': self.other.username}).status_code, 404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.invite_url, {'username': self.other.username}).status_code, 302)
        self.client.post(self.invite_url, {'username': self.other.username})
        self.assertEqual(self.project.registration_invitations.count(), 2)
        url = reverse('registration_revoke', args=[self.project.pk, self.invitation.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.client.force_login(self.account)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 404)

    def test_invitation_rejects_non_student_accounts(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.invite_url, {'username': self.owner.username})
        self.assertContains(response, 'Enter an active student account')
        self.assertEqual(self.project.registration_invitations.count(), 1)

    def test_import_preserves_invitation_and_staff_score_on_resubmission(self):
        self.client.post(self.url, self.data)
        self.client.force_login(self.owner)
        response = self.client.post(reverse('cohort_upload', args=[self.project.pk]), {
            'cohort_file': SimpleUploadedFile('cohort.csv', (
                'first_name,last_name,email,c-score,course\n'
                f'Imported,Learner,{self.account.email},75,Maths\n'
            ).encode()),
        })
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.account)
        self.client.post(self.url, self.data)
        student = self.project.students.get()
        self.assertEqual(student.c_score, 75)
        self.assertEqual(student.extra['course'], 'Maths')
        self.assertTrue(RegistrationInvitation.objects.filter(pk=self.invitation.pk).exists())

    def test_post_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.account)
        self.assertEqual(client.post(self.url, self.data).status_code, 403)

    def test_profile_cannot_remove_student_restrictions(self):
        self.client.post(reverse('profile'), {
            'username': self.account.username, 'first_name': 'Name', 'last_name': 'Surname',
            'email': self.account.email, 'is_student': '', 'is_superuser': 'on',
        })
        self.account.refresh_from_db()
        self.assertTrue(self.account.is_student)
        self.assertFalse(self.account.is_superuser)

    def test_student_can_log_in_and_find_registration(self):
        self.client.logout()
        response = self.client.post(reverse('log_in'), {
            'username': self.account.username, 'password': 'Allocation123',
        }, follow=True)
        self.assertContains(response, 'My registrations')
        self.assertContains(response, self.url)

    def test_revocation_keeps_submitted_cohort_data(self):
        self.client.post(self.url, self.data)
        self.client.force_login(self.owner)
        self.client.post(reverse('registration_revoke', args=[self.project.pk, self.invitation.pk]))
        self.assertEqual(self.project.students.count(), 1)

    def test_owner_can_start_empty_for_registration(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('project_create'), {'name': 'Self registration', 'start_empty': 'on'})
        project = Project.objects.get(name='Self registration')
        self.assertRedirects(response, reverse('project_detail', args=[project.pk]))
        self.assertFalse(project.students.exists())

    def test_start_empty_cannot_silently_discard_uploaded_files(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('project_create'), {
            'name': 'Invalid', 'start_empty': 'on',
            'cohort_file': SimpleUploadedFile('cohort.csv', b'first_name,last_name,email\nA,B,a@example.org\n'),
        })
        self.assertContains(response, 'leave the cohort CSV upload blank')
        self.assertFalse(Project.objects.filter(name='Invalid').exists())
