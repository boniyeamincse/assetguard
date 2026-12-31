from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from apps.assets.models import Asset
from apps.audit.models import AuditLog
from apps.teams.models import Membership, Team
from apps.vulnerabilities.models import Vulnerability, VulnerabilityEvidence
from apps.vulnerabilities.services import evidence


def picture(kind):
    stream = BytesIO()
    Image.new('RGB', (4, 4)).save(stream, format=kind)
    return stream.getvalue()


def pdf():
    stream = BytesIO()
    document = Canvas(stream)
    document.drawString(20, 20, 'example')
    document.save()
    return stream.getvalue()


def office(kind):
    stream = BytesIO()
    if kind == 'docx':
        path, root, family, mime = 'word/document.xml', 'document', 'wordprocessingml', 'document'
    else:
        path, root, family, mime = 'xl/workbook.xml', 'workbook', 'spreadsheetml', 'sheet'
    with ZipFile(stream, 'w') as archive:
        archive.writestr(
            '[Content_Types].xml',
            f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/{path}" ContentType="application/vnd.openxmlformats-officedocument.{family}.{mime}.main+xml"/></Types>',
        )
        archive.writestr(path, f'<{root} xmlns="http://schemas.openxmlformats.org/{family}/2006/main"/>')
    return stream.getvalue()


class EvidenceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        for name, role in [
            ('admin', 'super_admin'),
            ('security', 'security_team'),
            ('owner', 'project_owner'),
            ('management', 'management_viewer'),
            ('lead', 'software_team'),
            ('dev', 'software_team'),
            ('other', 'software_team'),
        ]:
            setattr(cls, name, users.create_user(name, f'{name}@example.com', role_id=role))
        team = Team.objects.create(team_name='Example', team_type='software')
        Membership.objects.create(team=team, user=cls.lead, role_id='team_leader')
        Membership.objects.create(team=team, user=cls.dev)
        asset = Asset.objects.create(asset_name='sample', asset_type='api', project_owner=cls.owner, software_team=team)
        cls.item = Vulnerability.objects.create(
            asset=asset, title='sample', severity='low', bug_type='xss', assigned_to=cls.dev
        )
        cls.upload_url = reverse('vulnerabilities:evidence_upload', args=[cls.item.pk])
        cls.detail = reverse('vulnerabilities:vulnerability_detail', args=[cls.item.pk])

    def upload(self, name, data):
        return self.client.post(
            self.upload_url, {'file': SimpleUploadedFile(name, data, content_type='application/octet-stream')}
        )

    def test_allowed_types_use_detected_mime_and_private_names(self):
        self.client.force_login(self.security)
        for ext, data, mime in [
            ('JPG', picture('JPEG'), 'image/jpeg'),
            ('png', picture('PNG'), 'image/png'),
            ('gif', picture('GIF'), 'image/gif'),
            ('pdf', pdf(), 'application/pdf'),
            ('txt', 'নোট'.encode(), 'text/plain'),
            ('csv', b'name,value\na,b\n', 'text/csv'),
            ('docx', office('docx'), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
            ('xlsx', office('xlsx'), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
        ]:
            with self.subTest(ext=ext):
                name = f'private report.{ext}'
                self.assertRedirects(self.upload(name, data), self.detail)
                entry = self.item.evidences.get(file_name=name)
                self.assertEqual((entry.file_size, entry.file_type), (len(data), mime))
                self.assertNotIn('private', entry.file.name)
                with self.assertRaises(NotImplementedError):
                    _ = entry.file.url
                with entry.file.open() as stored:
                    self.assertEqual(stored.read(), data)

    def test_invalid_data_never_creates_evidence_or_audit_entries(self):
        self.client.force_login(self.security)
        for name, data in [
            ('fake.png', picture('JPEG')),
            ('fake.gif', b'GIF89a'),
            ('fake.jpg', b'wrong'),
            ('fake.pdf', b'%PDF-1.7\nwrong\n%%EOF'),
            ('fake.txt', picture('PNG')),
            ('fake.csv', b'a,b\n"unclosed'),
            ('fake.xlsx', office('docx')),
            ('fake.docx', b'PK'),
            ('old.doc', office('docx')),
            ('missing', b'a'),
            ('empty.txt', b''),
            ('big.txt', b'a' * (5 * 1024 * 1024 + 1)),
        ]:
            with self.subTest(name=name):
                response = self.upload(name, data)
                self.assertRedirects(response, self.detail)
                self.assertTrue(list(get_messages(response.wsgi_request)))
                self.assertFalse(self.item.evidences.exists())
        self.assertFalse(AuditLog.objects.filter(action='evidence.uploaded').exists())

    def test_exact_size_and_duplicate_names(self):
        self.client.force_login(self.dev)
        self.upload('report.txt', b'a' * (5 * 1024 * 1024))
        self.upload('report.txt', b'next')
        names = set(self.item.evidences.values_list('file', flat=True))
        self.assertEqual(len(names), 2)
        self.assertTrue(all('report' not in name for name in names))

    def test_path_characters_and_false_size(self):
        for name in ['..\\secret.txt', 'drive:note.txt', 'bad\nname.txt']:
            with self.subTest(name=name), self.assertRaises(ValidationError):
                evidence.upload(self.dev, self.item, SimpleUploadedFile(name, b'note'))
        file = SimpleUploadedFile('note.txt', b'x' * (5 * 1024 * 1024 + 1))
        file.size = 1
        with self.assertRaises(ValidationError):
            evidence.upload(self.dev, self.item, file)
        self.assertFalse(self.item.evidences.exists())

    def test_download_by_role_and_soft_delete(self):
        self.client.force_login(self.dev)
        self.upload('notes.txt', b'private')
        entry = self.item.evidences.get()
        url = reverse('vulnerabilities:evidence_download', args=[entry.pk])
        delete = reverse('vulnerabilities:evidence_delete', args=[entry.pk])
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
        for person, status in [
            (self.admin, 200),
            (self.security, 200),
            (self.owner, 200),
            (self.lead, 200),
            (self.management, 403),
            (self.other, 404),
            (self.dev, 200),
        ]:
            with self.subTest(user=person.username):
                self.client.force_login(person)
                response = self.client.get(url)
                self.assertEqual(response.status_code, status)
                if status == 200:
                    self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
                    self.assertEqual(response['Content-Disposition'], 'attachment; filename="notes.txt"')
                    self.assertEqual(b''.join(response.streaming_content), b'private')
        self.assertEqual(AuditLog.objects.filter(action='evidence.viewed').count(), 5)
        self.assertEqual(self.client.get(delete).status_code, 405)
        self.assertRedirects(self.client.post(delete), self.detail)
        entry.refresh_from_db()
        self.assertEqual(entry.deleted_by, self.dev)
        self.assertIsNotNone(entry.deleted_at)
        self.assertTrue(entry.file.storage.exists(entry.file.name))
        self.assertNotContains(self.client.get(self.detail), 'notes.txt')
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(delete).status_code, 404)
        self.assertEqual(AuditLog.objects.filter(action='evidence.deleted').count(), 1)
        self.assertFalse(VulnerabilityEvidence.objects.filter(pk=entry.pk).exists())

    def test_failed_audit_keeps_original_file_visible(self):
        self.client.force_login(self.dev)
        self.upload('retained.txt', b'kept')
        entry = self.item.evidences.get()
        with (
            patch('apps.vulnerabilities.services.evidence.record', side_effect=IntegrityError),
            self.assertRaises(IntegrityError),
        ):
            evidence.delete(self.dev, entry.pk)
        self.assertTrue(self.item.evidences.filter(pk=entry.pk).exists())
        self.assertTrue(entry.file.storage.exists(entry.file.name))

    def test_admin_can_inspect_metadata_without_bypassing_file_actions(self):
        self.admin.is_staff = self.admin.is_superuser = True
        self.admin.save()
        self.client.force_login(self.admin)
        self.upload('example.txt', b'private')
        entry = self.item.evidences.get()
        prefix = 'admin:vulnerabilities_vulnerabilityevidence_'
        url = reverse(prefix + 'change', args=[entry.pk])
        response = self.client.get(url)
        self.assertContains(response, 'example.txt')
        self.assertNotContains(response, entry.file.name)
        self.assertEqual(self.client.post(url, {'file_name': 'changed.txt'}).status_code, 403)
        self.assertEqual(self.client.post(reverse(prefix + 'delete', args=[entry.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse(prefix + 'add')).status_code, 403)
