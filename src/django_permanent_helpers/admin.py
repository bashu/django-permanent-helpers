from django.contrib import admin
from django.contrib import messages
from django.contrib.admin import helpers
from django.contrib.admin.actions import delete_selected
from django.contrib.admin.models import CHANGE
from django.contrib.admin.models import LogEntry
from django.contrib.admin.utils import model_ngettext
from django.core.exceptions import PermissionDenied
from django.db.models.query_utils import Q
from django.template.response import TemplateResponse
from django.utils.translation import gettext_lazy as _

from django_permanent import settings as permanent_settings
from django_permanent.models import PermanentModel


@admin.action(
    permissions=["delete"],
    description=_("Restore selected %(verbose_name_plural)s"),
)
def restore_selected(modeladmin, request, queryset):
    opts = modeladmin.model._meta  # noqa: SLF001
    app_label = opts.app_label

    # Check that the user has delete permission for the actual model
    if not modeladmin.has_delete_permission(request):
        raise PermissionDenied

    assert hasattr(queryset, "restore")  # nosec B101

    # The changelist also shows active objects, there is nothing to restore in them
    queryset = queryset.exclude(
        **{permanent_settings.FIELD: permanent_settings.FIELD_DEFAULT},
    )

    if request.POST.get("post") or not queryset:
        n = queryset.count()
        if n:
            for obj in queryset:
                obj_display = str(obj)
                modeladmin.log_restore(request, obj, obj_display)
            for o in queryset:
                o.restore()
            modeladmin.message_user(
                request,
                _("Successfully restored %(count)d %(items)s.")
                % {"count": n, "items": model_ngettext(modeladmin.opts, n)},
                messages.SUCCESS,
            )
        # Return None to display the change list page again.
        return None

    objects_name = model_ngettext(queryset)

    context = {
        **modeladmin.admin_site.each_context(request),
        "title": _("Are you sure?"),
        "objects_name": str(objects_name),
        "queryset": queryset,
        "opts": opts,
        "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
        "media": modeladmin.media,
    }

    request.current_app = modeladmin.admin_site.name

    # Display the confirmation page
    return TemplateResponse(
        request,
        modeladmin.restore_selected_confirmation_template
        or [
            f"admin/{app_label}/{opts.model_name}/restore_selected_confirmation.html",
            f"admin/{app_label}/restore_selected_confirmation.html",
            "admin/restore_selected_confirmation.html",
        ],
        context,
    )


class PermanentModelAdmin(admin.ModelAdmin):
    restore_selected_confirmation_template = (
        "django_permanent_helpers/restore_selected_confirmation.html"
    )
    actions = [restore_selected]

    def get_actions(self, request):
        actions = super().get_actions(request)
        if "delete_selected" in actions and issubclass(self.model, PermanentModel):
            actions["delete_selected"] = (
                delete_selected,
                "delete_selected",
                _("Soft delete selected %(verbose_name_plural)s"),
            )
        return actions

    def log_restore(self, request, obj, object_repr):
        """
        Log that an object will be restored.
        The default implementation creates an admin LogEntry object.
        """
        LogEntry.objects.log_actions(
            user_id=request.user.pk,
            queryset=[obj],
            action_flag=CHANGE,
            single_object=True,
        )

    def get_queryset(self, request):
        try:
            qs = self.model.all_objects.all()
        except Exception:  # noqa: BLE001
            qs = self.model._default_manager.all()  # noqa: SLF001

        ordering = self.get_ordering(request) or ()
        if ordering:
            qs = qs.order_by(*ordering)
        return qs

    def get_search_results(self, request, queryset, search_term):
        # Related fields validate the choice against the default manager,
        # so autocomplete must not offer objects hidden by it.
        match = request.resolver_match
        if match and match.url_name == "autocomplete":
            queryset = queryset.filter(
                pk__in=self.model._default_manager.all(),  # noqa: SLF001
            )
        return super().get_search_results(request, queryset, search_term)


class PermanentModelListFilter(admin.SimpleListFilter):
    title = _("deleted")
    parameter_name = "deleted"

    def lookups(self, request, model_admin):
        return (
            (1, _("Yes")),
            (0, _("No")),
        )

    def queryset(self, request, queryset):
        if self.value() in ("0", "1"):
            return queryset.filter(
                ~Q(**{f"{permanent_settings.FIELD}__isnull": self.value() == "1"}),
            ).distinct()
        return queryset
