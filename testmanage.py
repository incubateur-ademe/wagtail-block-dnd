#!/usr/bin/env python
"""Django's manage.py for the test project, e.g. `./testmanage.py runserver` to try the admin."""

import os
import sys

from django.core.management import execute_from_command_line


def main():
    os.environ["DJANGO_SETTINGS_MODULE"] = "wagtail_block_dnd.test.settings"
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
