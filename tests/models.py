# ruff: noqa: DJ001
from django.db import models
from django.db.models import Model

from django_permanent.models import PermanentModel


class BaseTestModel(Model):
    class Meta:
        abstract = True

    def __str__(self):
        return str(self.pk)


class MyPermanentModel(PermanentModel, BaseTestModel):
    name = models.CharField(max_length=255, blank=True, null=True)


class RegularModel(BaseTestModel):
    name = models.CharField(max_length=255, blank=True, null=True)


class RemovableRegularDepended(PermanentModel, BaseTestModel):
    dependence = models.ForeignKey(
        RegularModel,
        on_delete=models.SET_NULL,
        null=True,
    )


class RemovableDepended(BaseTestModel):
    dependence = models.ForeignKey(MyPermanentModel, on_delete=models.CASCADE)
