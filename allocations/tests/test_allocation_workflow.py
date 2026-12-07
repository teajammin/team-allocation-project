import csv
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from allocations.models import AllocationRun, Project, Student
from allocations.tests.helpers import create_user


def registrations_csv(count=8):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['first_name', 'last_name', 'email', 'gender', 'ethnicity', 'course'])
    for number in range(count):
        writer.writerow([
            f'Student{number}',
            'Example',
            f'student{number}@example.org',
            str(number % 2 + 1),
            str(number % 3 + 1),
            'Computing',
        ])
    return output.getvalue().encode()


def marks_csv(count=8, extra_students=None, skip_emails=None):
    skip_emails = {email.casefold() for email in (skip_emails or ())}
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['name', 'email', 'c-score'])
    for number in range(count):
        email = f'student{number}@example.org'
        if email.casefold() in skip_emails:
            continue
        writer.writerow([
            f'Student{number} Example',
            email.upper() if number == 0 else email,
            number * 10,
        ])
    for name, email, score in (extra_students or ()):
        writer.writerow([name, email, score])
    return output.getvalue().encode()


def cohort_csv(count=8):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['first_name', 'last_name', 'email', 'gender', 'ethnicity', 'c-score', 'course'])
    for number in range(count):
        writer.writerow([
            f'Student{number}',
            'Example',
            f'student{number}@example.org',
            str(number % 2 + 1),
            str(number % 3 + 1),
            number * 10,
            'Computing',
        ])
    return output.getvalue().encode()


class AllocationWorkflowTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.client.force_login(self.user)
        self.project = Project.objects.create(owner=self.user, name='Software Engineering')

    def upload(self, content, filename='cohort.csv'):
        return SimpleUploadedFile(filename, content, content_type='text/csv')

    def test_project_creation_imports_two_file_cohort(self):
        response = self.client.post(reverse('project_create'), {
            'name': 'Two-file project',
            'registrations_file': self.upload(registrations_csv(), 'registrations.csv'),
            'marks_file': self.upload(marks_csv(), 'marks.csv'),
        })

        project = Project.objects.get(name='Two-file project')
        self.assertRedirects(response, reverse('project_detail', args=[project.id]))
        self.assertEqual(project.students.count(), 8)
        student = project.students.get(email='student0@example.org')
        self.assertEqual(student.c_score, 0)
        self.assertEqual(student.extra, {'course': 'Computing'})
        last_student = project.students.get(email='student7@example.org')
        self.assertEqual(last_student.c_score, 70)

    def test_project_creation_keeps_registered_students_missing_from_marks_and_warns(self):
        response = self.client.post(reverse('project_create'), {
            'name': 'Missing marks project',
            'registrations_file': self.upload(registrations_csv(4), 'registrations.csv'),
            'marks_file': self.upload(
                marks_csv(
                    4,
                    extra_students=[('Extra Student', 'extra@example.org', 55)],
                    skip_emails=['student2@example.org'],
                ),
                'marks.csv',
            ),
        }, follow=True)

        project = Project.objects.get(name='Missing marks project')
        self.assertEqual(project.students.count(), 4)
        self.assertIsNone(project.students.get(email='student2@example.org').c_score)
        self.assertEqual(project.students.get(email='student3@example.org').c_score, 30)
        self.assertFalse(project.students.filter(email='extra@example.org').exists())
        self.assertContains(response, '1 registered student(s) had no row in the marks file')
        self.assertContains(response, 'Student2 Example (student2@example.org)')
        self.assertContains(response, 'Extra Student (extra@example.org)')

    def test_project_creation_ignores_unmatched_marks_and_warns_user(self):
        response = self.client.post(reverse('project_create'), {
            'name': 'Unmatched marks project',
            'registrations_file': self.upload(registrations_csv(4), 'registrations.csv'),
            'marks_file': self.upload(
                marks_csv(4, extra_students=[('Dropped Student', 'dropped@example.org', 42)]),
                'marks.csv',
            ),
        }, follow=True)

        project = Project.objects.get(name='Unmatched marks project')
        self.assertRedirects(response, reverse('project_detail', args=[project.id]))
        self.assertEqual(project.students.count(), 4)
        self.assertFalse(project.students.filter(email='dropped@example.org').exists())
        self.assertContains(response, 'dropped@example.org')

    def test_project_creation_validates_marks_file_errors(self):
        bad_marks = (
            b'name,email,c-score\n'
            b'Student0 Example,student0@example.org,150\n'
            b',not-an-email,\n'
        )
        response = self.client.post(reverse('project_create'), {
            'name': 'Bad marks project',
            'registrations_file': self.upload(registrations_csv(2), 'registrations.csv'),
            'marks_file': self.upload(bad_marks, 'marks.csv'),
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Project.objects.filter(name='Bad marks project').exists())
        self.assertContains(response, 'c-score must be from 0 to 100.')
        self.assertContains(response, 'name is required.')
        self.assertContains(response, 'email is not valid.')
        self.assertContains(response, 'c-score is required.')

    def test_project_creation_requires_both_two_file_uploads(self):
        response = self.client.post(reverse('project_create'), {
            'name': 'Missing one file',
            'registrations_file': self.upload(registrations_csv(2), 'registrations.csv'),
        })

        self.assertEqual(response.status_code, 200)
        self.assertIn('marks_file', response.context['form'].errors)
        self.assertNotIn('cohort_file', response.context['form'].errors)
        self.assertFalse(Project.objects.filter(name='Missing one file').exists())

    def test_project_creation_rejects_mixing_single_and_two_file_uploads(self):
        response = self.client.post(reverse('project_create'), {
            'name': 'Mixed uploads',
            'cohort_file': self.upload(cohort_csv(2)),
            'registrations_file': self.upload(registrations_csv(2), 'registrations.csv'),
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'not both')
        self.assertFalse(Project.objects.filter(name='Mixed uploads').exists())

    def test_cohort_replacement_accepts_two_file_upload(self):
        Student.objects.create(
            project=self.project,
            first_name='Existing',
            last_name='Student',
            email='existing@example.org',
        )
        response = self.client.post(reverse('cohort_upload', args=[self.project.id]), {
            'registrations_file': self.upload(registrations_csv(3), 'registrations.csv'),
            'marks_file': self.upload(marks_csv(3), 'marks.csv'),
        })

        self.assertRedirects(response, reverse('project_detail', args=[self.project.id]))
        self.assertEqual(
            list(self.project.students.order_by('email').values_list('email', 'c_score')),
            [
                ('student0@example.org', 0),
                ('student1@example.org', 10),
                ('student2@example.org', 20),
            ],
        )

    def test_cohort_replacement_keeps_students_missing_from_marks_without_a_score(self):
        response = self.client.post(reverse('cohort_upload', args=[self.project.id]), {
            'registrations_file': self.upload(registrations_csv(2), 'registrations.csv'),
            'marks_file': self.upload(marks_csv(2, skip_emails=['student1@example.org']), 'marks.csv'),
        }, follow=True)

        self.assertRedirects(response, reverse('project_detail', args=[self.project.id]))
        scores = dict(self.project.students.values_list('email', 'c_score'))
        self.assertEqual(scores, {'student0@example.org': 0, 'student1@example.org': None})
        self.assertContains(response, 'Student1 Example (student1@example.org)')

    def test_attainment_rule_is_blocked_until_missing_marks_are_added(self):
        self.client.post(reverse('cohort_upload', args=[self.project.id]), {
            'registrations_file': self.upload(registrations_csv(4), 'registrations.csv'),
            'marks_file': self.upload(marks_csv(4, skip_emails=['student3@example.org']), 'marks.csv'),
        })
        response = self.client.post(reverse('allocation_create', args=[self.project.id]), {
            'min_team_size': 2, 'max_team_size': 2, 'check_attainment': 'on', 'max_spread': 15,
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.project.allocation_runs.exists())

    def test_export_escapes_formula_cells_without_changing_saved_snapshot(self):
        cells = [
            ('=1+1', "'=1+1"), ('+1+1', "'+1+1"), ('-1+1', "'-1+1"), ('@SUM(1)', "'@SUM(1)"),
            ('  =1+1', "'  =1+1"), ('\tExample', "'\tExample"), ('\rExample', "'\rExample"),
            ('\nExample', "'\nExample"), ('Alice', 'Alice'), ('O\'Brien, Jane', 'O\'Brien, Jane'),
        ]
        run = AllocationRun.objects.create(
            project=self.project, status='success', message='Saved', min_team_size=1, max_team_size=1,
            teams=[{
                'name': original,
                'students': [{'first_name': original, 'last_name': original, 'email': original}],
            } for original, _ in cells],
        )
        response = self.client.get(reverse('allocation_export', args=[self.project.pk, run.pk]))
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(io.StringIO(response.content.decode(), newline='')))
        self.assertEqual(rows[0], ['first_name', 'last_name', 'email', 'team'])
        self.assertEqual(rows[1:], [[escaped] * 4 for _, escaped in cells])
        run.refresh_from_db()
        self.assertEqual([team['name'] for team in run.teams], [original for original, _ in cells])

    def test_project_creation_imports_valid_cohort(self):
        response = self.client.post(reverse('project_create'), {
            'name': 'New project',
            'cohort_file': self.upload(cohort_csv()),
        })

        project = Project.objects.get(name='New project')
        self.assertRedirects(response, reverse('project_detail', args=[project.id]))
        self.assertEqual(project.students.count(), 8)
        student = project.students.get(email='student0@example.org')
        self.assertEqual(student.c_score, 0)
        self.assertEqual(student.extra, {'course': 'Computing'})

    def test_project_import_accepts_assignment_labeled_categories(self):
        sample_rows = (
            b'first_name,last_name,email,gender,ethnicity,c-score\n'
            b'Rahul,Khan,rahul@example.org,2: Man,"1: Asian, or Asian British",57\n'
            b'Rami,Fahmy,rami@example.org,2: Man,5 : Other ethnic group (e.g. Arab),63\n'
            b'Victoria,Thomas,victoria@example.org,1: Woman,4: White,66\n'
            b'Zoya,Banerjee,zoya@example.org,1: Woman,"3 : Mixed, or multiple ethic groups",46\n'
        )

        response = self.client.post(reverse('project_create'), {
            'name': 'Sample format project',
            'cohort_file': self.upload(sample_rows),
        })

        project = Project.objects.get(name='Sample format project')
        self.assertRedirects(response, reverse('project_detail', args=[project.id]))
        self.assertEqual(
            list(project.students.order_by('email').values_list('gender', flat=True)),
            ['2', '2', '1', '1'],
        )
        self.assertEqual(
            list(project.students.order_by('email').values_list('ethnicity', flat=True)),
            ['1', '5', '4', '3'],
        )

    def test_invalid_cohort_is_not_imported(self):
        invalid_csv = (
            b'first_name,last_name,email,gender,ethnicity,c-score\n'
            b'Alice,Example,alice@example.org,9,1,25\n'
        )
        response = self.client.post(reverse('project_create'), {
            'name': 'Invalid project',
            'cohort_file': self.upload(invalid_csv),
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'gender must be one of')
        self.assertFalse(Project.objects.filter(name='Invalid project').exists())

    def test_duplicate_email_addresses_are_rejected_case_insensitively(self):
        duplicate_csv = (
            b'first_name,last_name,email\n'
            b'Alice,Example,alice@example.org\n'
            b'Alice,Example,ALICE@example.org\n'
        )
        response = self.client.post(reverse('project_create'), {
            'name': 'Duplicate cohort',
            'cohort_file': self.upload(duplicate_csv),
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'email is duplicated')
        self.assertFalse(Project.objects.filter(name='Duplicate cohort').exists())

    def test_cohort_replacement_is_atomic_on_invalid_upload(self):
        Student.objects.create(
            project=self.project,
            first_name='Existing',
            last_name='Student',
            email='existing@example.org',
        )
        response = self.client.post(
            reverse('cohort_upload', args=[self.project.id]),
            {'cohort_file': self.upload(b'first_name,last_name\nMissing,Email\n')},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Missing required columns')
        self.assertEqual(list(self.project.students.values_list('email', flat=True)), [
            'existing@example.org',
        ])

    def test_allocation_run_displays_teams_and_exports_required_columns(self):
        for number in range(8):
            Student.objects.create(
                project=self.project,
                first_name=f'Student{number}',
                last_name='Example',
                email=f'student{number}@example.org',
                gender=str(number % 2 + 1),
                c_score=number * 10,
            )

        response = self.client.post(reverse('allocation_create', args=[self.project.id]), {
            'min_team_size': 4,
            'max_team_size': 4,
            'check_gender': 'on',
            'check_attainment': 'on',
            'max_spread': 20,
        })

        allocation_run = AllocationRun.objects.get(project=self.project)
        self.assertRedirects(
            response,
            reverse('allocation_run_detail', args=[self.project.id, allocation_run.id]),
        )
        self.assertEqual(allocation_run.status, 'success')
        self.assertEqual(len(allocation_run.teams), 2)
        self.assertTrue(allocation_run.violations)

        detail = self.client.get(response.url)
        self.assertContains(detail, 'Unmet preferences')

        export = self.client.get(reverse(
            'allocation_export',
            args=[self.project.id, allocation_run.id],
        ))
        rows = list(csv.reader(io.StringIO(export.content.decode())))
        self.assertEqual(rows[0], ['first_name', 'last_name', 'email', 'team'])
        self.assertEqual(len(rows), 9)

    def test_infeasible_result_is_saved_but_not_exported(self):
        for number in range(7):
            Student.objects.create(
                project=self.project,
                first_name=f'Student{number}',
                last_name='Example',
                email=f'student{number}@example.org',
            )

        self.client.post(reverse('allocation_create', args=[self.project.id]), {
            'min_team_size': 4,
            'max_team_size': 5,
        })
        allocation_run = AllocationRun.objects.get(project=self.project)
        self.assertEqual(allocation_run.status, 'infeasible')
        self.assertEqual(allocation_run.teams, [])
        export = self.client.get(reverse(
            'allocation_export',
            args=[self.project.id, allocation_run.id],
        ))
        self.assertRedirects(
            export,
            reverse('allocation_run_detail', args=[self.project.id, allocation_run.id]),
        )

    def test_attainment_check_requires_a_score_for_every_student(self):
        Student.objects.create(
            project=self.project,
            first_name='Student',
            last_name='Example',
            email='student@example.org',
        )

        response = self.client.post(reverse('allocation_create', args=[self.project.id]), {
            'min_team_size': 1,
            'max_team_size': 1,
            'check_attainment': 'on',
            'max_spread': 20,
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'requires a c-score for every student')
        self.assertFalse(AllocationRun.objects.filter(project=self.project).exists())

    def test_allocation_form_defaults_max_spread_to_15(self):
        response = self.client.get(reverse('project_detail', args=[self.project.id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['allocation_form'].fields['max_spread'].initial, 15)

    def test_users_cannot_access_another_users_project(self):
        other_user = create_user('anotheruser')
        other_project = Project.objects.create(owner=other_user, name='Private project')

        response = self.client.get(reverse('project_detail', args=[other_project.id]))

        self.assertEqual(response.status_code, 404)
