"""Views for projects, cohort imports and allocation runs."""

import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from allocations.allocation_service import run_allocation
from allocations.allocator.result import Status
from allocations.csv_export import spreadsheet_cell
from allocations.forms import AllocationForm, CohortUploadForm, ProjectForm
from allocations.models import Project, SavedPolicy, Student
from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.compare import describe_rule
from allocations.policies.gender import GenderPolicy
from allocations.policies.team_size import TeamSizePolicy


def _accessible_projects(user):
    if user.is_student:
        return Project.objects.none()
    projects = Project.objects.all()
    if not user.is_superuser:
        projects = projects.filter(owner=user)
    return projects


def _get_project(user, project_id):
    return get_object_or_404(_accessible_projects(user), id=project_id)


def _build_policies(options):
    """Turn the allocation form's options into policies, with gender ranked above attainment."""
    policies = [TeamSizePolicy(min_size=options['min_team_size'], max_size=options['max_team_size'])]
    if options['check_gender']:
        policies.append(GenderPolicy(priority=1))
    if options['check_attainment']:
        policies.append(AttainmentPolicy(max_spread=options['max_spread'], priority=2))
    return policies


def _saved_policies(user):
    """Saved policies the user can run with, skipping any that have no versions yet."""
    return SavedPolicy.visible_to(user).filter(versions__isnull=False).distinct()


def _chosen_policies(options):
    """Return the policies to run and the saved version they came from, or None if the form's options were used."""
    saved_policy = options.get('saved_policy')
    if saved_policy is None:
        return _build_policies(options), None
    version = saved_policy.latest_version()
    return version.build_policies(), version


def _cohort_rows(allocation_run):
    """The run's saved cohort, with gender and ethnicity codes shown as their labels."""
    genders = dict(Student._meta.get_field('gender').choices)
    ethnicities = dict(Student._meta.get_field('ethnicity').choices)
    return [
        {
            **student,
            'gender': genders.get(student['gender'], 'Not provided'),
            'ethnicity': ethnicities.get(student['ethnicity'], 'Not provided'),
        }
        for student in allocation_run.cohort
    ]


@login_required
def project_list(request):
    """List projects available to the signed-in staff user."""
    projects = _accessible_projects(request.user).prefetch_related('students')
    return render(request, 'project_list.html', {'projects': projects})


def _add_missing_marks_warning(request, missing_marks):
    """Warn that some registered students were imported without a c-score."""
    if not missing_marks:
        return
    students = ', '.join(
        f'{entry["first_name"]} {entry["last_name"]} ({entry["email"]})' for entry in missing_marks
    )
    messages.warning(
        request,
        f'{len(missing_marks)} registered student(s) had no row in the marks file and were imported '
        f'without a c-score, so the attainment rule cannot be used until they have one: {students}.',
    )


def _add_unmatched_marks_warning(request, unmatched_marks):
    """Warn that some marks rows matched no registered student and were not imported."""
    if not unmatched_marks:
        return
    excluded = ', '.join(
        f'{entry["name"]} ({entry["email"]})' for entry in unmatched_marks
    )
    messages.warning(
        request,
        f'{len(unmatched_marks)} marks file row(s) did not match a registered student '
        f'and were not imported: {excluded}.',
    )


@login_required
def project_create(request):
    """Create a project and import its initial cohort."""
    if request.user.is_student:
        raise PermissionDenied
    if request.method == 'POST':
        form = ProjectForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                project = Project.objects.create(
                    owner=request.user,
                    name=form.cleaned_data['name'],
                )
                Student.objects.bulk_create([
                    Student(project=project, **student_data)
                    for student_data in form.cleaned_data['students']
                ])
            messages.success(request, 'Project created and cohort imported.')
            _add_missing_marks_warning(request, form.cleaned_data.get('missing_marks'))
            _add_unmatched_marks_warning(request, form.cleaned_data.get('unmatched_marks'))
            return redirect('project_detail', project_id=project.id)
    else:
        form = ProjectForm()
    return render(request, 'project_form.html', {'form': form})


@login_required
def project_detail(request, project_id):
    """Show cohort contents and allocation actions for one project."""
    project = _get_project(request.user, project_id)
    students = list(project.students.all())
    return render(request, 'project_detail.html', {
        'project': project,
        'students': students,
        'upload_form': CohortUploadForm(),
        'allocation_form': AllocationForm(students=students, saved_policies=_saved_policies(request.user)),
        'runs': project.allocation_runs.all(),
    })


@login_required
def cohort_upload(request, project_id):
    """Replace a project's cohort only after the uploaded CSV validates."""
    project = _get_project(request.user, project_id)
    if request.method != 'POST':
        return redirect('project_detail', project_id=project.id)

    form = CohortUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(request, 'project_detail.html', {
            'project': project,
            'students': list(project.students.all()),
            'upload_form': form,
            'allocation_form': AllocationForm(
                students=project.students.all(), saved_policies=_saved_policies(request.user),
            ),
            'runs': project.allocation_runs.all(),
        })

    with transaction.atomic():
        # Serialize replacement with student submissions and invitation revocation.
        Project.objects.select_for_update().get(pk=project.pk)
        project.students.all().delete()
        Student.objects.bulk_create([
            Student(project=project, **student_data)
            for student_data in form.cleaned_data['students']
        ])
    messages.success(request, 'The project cohort has been replaced.')
    _add_missing_marks_warning(request, form.cleaned_data.get('missing_marks'))
    _add_unmatched_marks_warning(request, form.cleaned_data.get('unmatched_marks'))
    return redirect('project_detail', project_id=project.id)


@login_required
def allocation_create(request, project_id):
    """Allocate the project's cohort with the chosen policies and show the saved run."""
    project = _get_project(request.user, project_id)
    students = list(project.students.all())
    if request.method != 'POST':
        return redirect('project_detail', project_id=project.id)

    form = AllocationForm(request.POST, students=students, saved_policies=_saved_policies(request.user))
    if not form.is_valid():
        return render(request, 'project_detail.html', {
            'project': project,
            'students': students,
            'upload_form': CohortUploadForm(),
            'allocation_form': form,
            'runs': project.allocation_runs.all(),
        })

    policies, policy_version = _chosen_policies(form.cleaned_data)
    allocation_run = run_allocation(project, policies, policy_version)
    return redirect('allocation_run_detail', project_id=project.id, run_id=allocation_run.id)


@login_required
def allocation_run_detail(request, project_id, run_id):
    """Inspect one saved allocation, the rules and cohort it used, and its unmet policy findings."""
    project = _get_project(request.user, project_id)
    allocation_run = get_object_or_404(project.allocation_runs, id=run_id)
    return render(request, 'allocation_run_detail.html', {
        'project': project,
        'allocation_run': allocation_run,
        'rules': [describe_rule(rule) for rule in allocation_run.policies],
        'cohort': _cohort_rows(allocation_run),
    })


@login_required
def allocation_export(request, project_id, run_id):
    """Export a successful allocation in the prescribed four-column format."""
    project = _get_project(request.user, project_id)
    allocation_run = get_object_or_404(project.allocation_runs, id=run_id)
    if allocation_run.status != Status.SUCCESS.value:
        messages.error(request, 'Only successful allocation runs can be exported.')
        return redirect(
            'allocation_run_detail',
            project_id=project.id,
            run_id=allocation_run.id,
        )

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = (
        f'attachment; filename="allocation-{allocation_run.id}.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(['first_name', 'last_name', 'email', 'team'])
    for team in allocation_run.teams:
        for student in team['students']:
            writer.writerow([
                spreadsheet_cell(student['first_name']),
                spreadsheet_cell(student['last_name']),
                spreadsheet_cell(student['email']),
                spreadsheet_cell(team['name']),
            ])
    return response
