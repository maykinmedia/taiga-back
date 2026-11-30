from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class WorkItemsAppConfig(AppConfig):
    name = "taiga.projects.workitems"
    verbose_name = _("Work items")
