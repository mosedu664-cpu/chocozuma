# -*- coding: utf-8 -*-
from . import test_matcher
from . import test_waiting
try:  # needs the ORM; the two files above also run with plain python
    from . import test_quick_reply
except ImportError:  # pragma: no cover
    pass
