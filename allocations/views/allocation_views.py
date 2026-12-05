"""Views for projects, cohort imports and allocation runs."""

import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from allocations.cohort import replace_cohort
from allocations.allocation_service import run_allocation
from allocations.allocator.result import Status
from allocations.forms import AllocationForm, CohortUploadForm, ProjectForm
from allocations.models import Project, Student
from allocations.policies.attainment import AttainmentPolicy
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


@login_required
def project_list(request):
    """List projects available to the signed-in staff user."""
    projects = _accessible_projects(request.user).prefetch_related('students')
    return render(request, 'project_list.html', {'projects': projects})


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
            return _import_response(request, project, form)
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
        'allocation_form': AllocationForm(students=students),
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
            'allocation_form': AllocationForm(students=project.students.all()),
            'runs': project.allocation_runs.all(),
        })

    replace_cohort(project, form.cleaned_data['students'])
    messages.success(request, 'The project cohort has been replaced.')
    return _import_response(request, project, form)


def _import_response(request, project, form):
    report = form.cleaned_data.get('import_report')
    if report is not None:
        return render(request, 'cohort_import_report.html', {'project': project, 'report': report})
    return redirect('project_detail', project_id=project.id)


@login_required
def allocation_create(request, project_id):
    """Allocate the project's cohort with the chosen policies and show the saved run."""
    project = _get_project(request.user, project_id)
    students = list(project.students.all())
    if request.method != 'POST':
        return redirect('project_detail', project_id=project.id)

    form = AllocationForm(request.POST, students=students)
    if not form.is_valid():
        return render(request, 'project_detail.html', {
            'project': project,
            'students': students,
            'upload_form': CohortUploadForm(),
            'allocation_form': form,
            'runs': project.allocation_runs.all(),
        })

    allocation_run = run_allocation(project, _build_policies(form.cleaned_data), dict(form.cleaned_data))
    return redirect('allocation_run_detail', project_id=project.id, run_id=allocation_run.id)


@login_required
def allocation_run_detail(request, project_id, run_id):
    """Inspect one saved allocation and its unmet policy findings."""
    project = _get_project(request.user, project_id)
    allocation_run = get_object_or_404(project.allocation_runs, id=run_id)
    return render(request, 'allocation_run_detail.html', {
        'project': project,
        'allocation_run': allocation_run,
    })


def _safe_csv_cell(value):
    """Keep spreadsheet formula prefixes as text, including after whitespace."""
    text = str(value)
    if text.lstrip().startswith(('=', '+', '-', '@')) or text.startswith(('\t', '\r', '\n')):
        return "'" + text
    return text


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
            writer.writerow(_safe_csv_cell(value) for value in [
                student['first_name'],
                student['last_name'],
                student['email'],
                team['name'],
            ])
    return response
