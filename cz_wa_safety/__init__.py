# -*- coding: utf-8 -*-
from . import models
from . import controllers


def uninstall_hook(env):
    """Detach the log listener; the routes go back to the vendor's code on the next restart."""
    from .models import collector
    collector.uninstall()
