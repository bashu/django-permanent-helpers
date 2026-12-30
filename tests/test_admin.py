from http import HTTPStatus

from django.contrib import admin
from django.contrib.admin import helpers
from django.contrib.admin.actions import delete_selected
from django.contrib.admin.models import CHANGE
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.messages import get_messages
from django.urls import reverse

import pytest
from pytest_django.asserts import assertContains
from pytest_django.asserts import assertRedirects
from pytest_django.asserts import assertTemplateUsed

from django_permanent_helpers.admin import PermanentModelAdmin
from django_permanent_helpers.admin import restore_selected

from .admin import MyPermanentModelAdmin
from .models import MyPermanentModel
from .models import RegularModel

CHANGELIST_URL = "admin:tests_mypermanentmodel_changelist"


class TestPermanentModelAdmin:
    @pytest.fixture(autouse=True)
    def setup(self, rf, admin_user):
        self.factory = rf
        self.active = MyPermanentModel.objects.create(name="active")
        self.deleted = MyPermanentModel.objects.create(name="deleted")
        self.deleted.delete()
        self.regular = RegularModel.objects.create(name="regular")
        self.model_admin = MyPermanentModelAdmin(MyPermanentModel, admin.site)
        self.user = admin_user

    def get_request(self):
        request = self.factory.get("/")
        request.user = self.user
        return request

    def test_all_objects(self):
        request = self.get_request()
        assert set(self.model_admin.get_queryset(request)) == {
            self.active,
            self.deleted,
        }

    def test_default_manager(self):
        request = self.get_request()
        assert list(
            PermanentModelAdmin(RegularModel, admin.site).get_queryset(request),
        ) == [self.regular]

    def test_ordering(self):
        request = self.get_request()

        class OrderedAdmin(MyPermanentModelAdmin):
            ordering = ("-name",)

        model_admin = OrderedAdmin(MyPermanentModel, admin.site)
        assert list(model_admin.get_queryset(request)) == [self.deleted, self.active]

    def test_autocomplete_excludes_deleted(self, client):
        client.force_login(self.user)
        response = client.get(
            reverse("admin:autocomplete"),
            {
                "app_label": "tests",
                "model_name": "removabledepended",
                "field_name": "dependence",
            },
        )
        assert [item["id"] for item in response.json()["results"]] == [
            str(self.active.pk),
        ]

    def test_changelist_search_includes_deleted(self, client):
        client.force_login(self.user)
        response = client.get(reverse(CHANGELIST_URL), {"q": "deleted"})
        assert list(response.context["cl"].result_list) == [self.deleted]


class TestDeleteSelected:
    @pytest.fixture(autouse=True)
    def setup(self, rf, admin_user):
        self.factory = rf
        self.model_admin = MyPermanentModelAdmin(MyPermanentModel, admin.site)
        self.user = admin_user

    def get_request(self):
        request = self.factory.get("/")
        request.user = self.user
        return request

    def test_delete_selected(self):
        request = self.get_request()
        actions = self.model_admin.get_actions(request)
        func, _, description = actions["delete_selected"]
        assert func is delete_selected
        assert description == "Soft delete selected %(verbose_name_plural)s"


class TestRestoreSelected:
    @pytest.fixture(autouse=True)
    def setup(self, rf, admin_user, client):
        self.factory = rf
        self.permanent = MyPermanentModel.objects.create(name="obj")
        self.permanent.delete()
        self.model_admin = MyPermanentModelAdmin(MyPermanentModel, admin.site)
        self.user = admin_user
        self.client = client
        self.client.force_login(self.user)

    def test_confirmation(self):
        response = self.client.post(
            reverse(CHANGELIST_URL),
            {
                "action": "restore_selected",
                helpers.ACTION_CHECKBOX_NAME: [str(self.permanent.pk)],
            },
        )
        assert response.status_code == HTTPStatus.OK
        assertTemplateUsed(
            response,
            "django_permanent_helpers/restore_selected_confirmation.html",
        )
        assertContains(response, f'value="{self.permanent.pk}"')

    def test_permission(self):
        user = get_user_model().objects.create_user(
            username="staff",
            password="pw",  # noqa: S106
            is_staff=True,
        )
        content_type = ContentType.objects.get_for_model(MyPermanentModel)
        user.user_permissions.add(
            Permission.objects.get(
                content_type=content_type,
                codename="view_mypermanentmodel",
            ),
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse(CHANGELIST_URL),
            {
                "action": "restore_selected",
                helpers.ACTION_CHECKBOX_NAME: [str(self.permanent.pk)],
            },
        )
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_restore_selected(self):
        assert not MyPermanentModel.objects.filter(pk=self.permanent.pk).exists()

        response = self.client.post(
            reverse(CHANGELIST_URL),
            {
                "action": "restore_selected",
                helpers.ACTION_CHECKBOX_NAME: [str(self.permanent.pk)],
                "post": "yes",
            },
        )
        assertRedirects(response, reverse(CHANGELIST_URL))

        restored = MyPermanentModel.all_objects.get(pk=self.permanent.pk)
        assert restored.removed is None

        log_entry = LogEntry.objects.get(
            object_id=str(self.permanent.pk),
            content_type=ContentType.objects.get_for_model(MyPermanentModel),
        )
        assert log_entry.action_flag == CHANGE
        assert log_entry.user_id == self.user.pk

        messages = [str(m) for m in get_messages(response.wsgi_request)]
        assert any("Successfully restored" in m for m in messages)

    def test_empty_queryset_is_noop(self):
        request = self.factory.post("/", {"post": "yes"})
        request.user = self.user
        result = restore_selected(
            self.model_admin,
            request,
            MyPermanentModel.objects.none(),
        )
        assert result is None
        assert LogEntry.objects.count() == 0
