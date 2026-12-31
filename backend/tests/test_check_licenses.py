from email.message import Message
from types import SimpleNamespace

from django.test import SimpleTestCase

from scripts.check_licenses import license_of, problem


def package(name='example', **fields):
    metadata = Message()
    for field, values in fields.items():
        for value in values if isinstance(values, list) else [values]:
            metadata[field.replace('_', '-')] = value
    return SimpleNamespace(name=name, metadata=metadata)


class LicenseTests(SimpleTestCase):
    def test_accepted(self):
        for fields in (
            {'License_Expression': 'MIT'},
            {'License_Expression': 'GPL-3.0-only OR MIT'},
            {'License_Expression': 'MIT AND (Apache-2.0 OR GPL-2.0-only)'},
            {'License': 'BSD-3-Clause'},
            {'Classifier': ['Framework :: Django', 'License :: OSI Approved :: BSD License']},
        ):
            with self.subTest(fields=fields):
                self.assertIsNone(problem(package(**fields)))

    def test_refused(self):
        for fields in (
            {},
            {'License': 'see the website'},
            {'License_Expression': 'GPL-3.0-only'},
            {'License_Expression': 'MIT AND GPL-3.0-only'},
            {'License_Expression': 'LGPL-3.0-only'},
            {'License_Expression': '(MIT'},
            {'License_Expression': 'MIT WITH extra-terms'},
            {'Classifier': 'License :: Other/Proprietary License'},
        ):
            with self.subTest(fields=fields):
                self.assertIn('example', problem(package(**fields)))

    def test_review_covers_only_the_reviewed_license(self):
        self.assertIsNone(problem(package('psycopg', License_Expression='LGPL-3.0-only')))
        self.assertIsNotNone(problem(package('psycopg', License_Expression='GPL-3.0-only')))

    def test_expression_is_preferred_over_old_fields(self):
        self.assertEqual(license_of(package(License_Expression='MIT', License='old text')), 'MIT')
