"""Account-bound invitations and private student registration forms."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from allocations.registration_forms import RegistrationInviteForm, RegistrationProjectForm, StudentRegistrationForm
from allocations.models import Project, RegistrationInvitation, Student
from allocations.views.allocation_views import _get_project


@login_required
def registration_project_create(request):
    """Create an empty project without requiring or changing the CSV upload form."""
    if request.user.is_student:
        raise PermissionDenied
    form = RegistrationProjectForm(
        request.POST if request.method == 'POST' else None, request.FILES or None,
    )
    if request.method == 'POST' and form.is_valid():
        project = Project.objects.create(owner=request.user, name=form.cleaned_data['name'])
        messages.success(request, 'Project created. Grant students access to register.')
        return redirect('registration_invite', project_id=project.pk)
    return render(request, 'registration_project_form.html', {'form': form})


@login_required
def registration_invite(request, project_id):
    project = _get_project(request.user, project_id)
    form = RegistrationInviteForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        account = form.student_user
        email = account.email.strip().casefold()
        with transaction.atomic():
            Project.objects.select_for_update().get(pk=project.pk)
            conflict = project.registration_invitations.filter(email=email).exclude(user=account).exists()
            if conflict:
                form.add_error('username', 'This email is already assigned to another student account.')
            elif project.students.filter(email__iexact=email).count() > 1:
                form.add_error('username', 'Resolve duplicate cohort emails before inviting this account.')
            else:
                RegistrationInvitation.objects.get_or_create(
                    project=project, user=account, defaults={'email': email},
                )
                messages.success(request, 'The student can now register from their dashboard.')
                return redirect('registration_invite', project_id=project.pk)
    return render(request, 'registration_invite.html', {
        'project': project, 'form': form,
        'invitations': project.registration_invitations.select_related('user').order_by('id'),
    })


@login_required
@require_POST
def registration_revoke(request, project_id, invitation_id):
    project = _get_project(request.user, project_id)
    with transaction.atomic():
        Project.objects.select_for_update().get(pk=project.pk)
        invitation = get_object_or_404(project.registration_invitations, pk=invitation_id)
        invitation.delete()
    messages.success(request, 'Registration access revoked. Existing cohort data is retained.')
    return redirect('registration_invite', project_id=project.pk)


@login_required
def student_registration(request, invitation_id):
    if not request.user.is_student:
        raise PermissionDenied
    # Keep invitation checks and cohort writes under the same project lock as imports/revocations.
    with transaction.atomic():
        invitation = get_object_or_404(RegistrationInvitation, pk=invitation_id, user=request.user)
        project = Project.objects.select_for_update().get(pk=invitation.project_id)
        invitation = get_object_or_404(RegistrationInvitation, pk=invitation_id, user=request.user)
        matches = project.students.filter(email__iexact=invitation.email)
        if matches.count() > 1:
            messages.error(request, 'Please ask your project owner to resolve duplicate registration records.')
            return redirect('dashboard')
        student = matches.first() or Student(
            project=project, email=invitation.email,
            first_name=request.user.first_name, last_name=request.user.last_name,
        )
        form = StudentRegistrationForm(
            request.POST if request.method == 'POST' else None, instance=student,
        )
        if request.method == 'POST' and form.is_valid():
            form.save()
            invitation.submitted_at = timezone.now()
            invitation.save(update_fields=['submitted_at'])
            messages.success(request, 'Your registration has been saved.')
            return redirect('dashboard')
        return render(request, 'student_registration.html', {
            'project': project, 'form': form, 'registration_email': invitation.email,
        })
