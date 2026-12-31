"""Check the supplied name and bytes independently of the browser's MIME type."""

import csv
import re
import warnings
from io import BytesIO, StringIO
from pathlib import PurePath
from xml.parsers import expat
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile
from zlib import error as ZlibError

from django.core.exceptions import ValidationError
from PIL import Image

from apps.settings.services import get_settings

MAX_BYTES = 5 * 1024 * 1024
IMAGE_FORMATS = {'.jpg': 'JPEG', '.png': 'PNG', '.gif': 'GIF'}
OFFICE_PARTS = {
    '.docx': ('word/document.xml', 'document', 'wordprocessingml'),
    '.xlsx': ('xl/workbook.xml', 'workbook', 'spreadsheetml'),
}
MIME_TYPES = {
    '.jpg': 'image/jpeg',
    '.png': 'image/png',
    '.gif': 'image/gif',
    '.pdf': 'application/pdf',
    '.txt': 'text/plain',
    '.csv': 'text/csv',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
}
INVALID = 'The file content does not match its extension or the file is damaged.'


def _image(data, extension):
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        with Image.open(BytesIO(data), formats=[IMAGE_FORMATS[extension]]) as image:
            image.verify()
        # JPEG and GIF verification alone does not decode the image data.
        with Image.open(BytesIO(data), formats=[IMAGE_FORMATS[extension]]) as image:
            image.load()


def _pdf(data):
    # Classic PDFs end in a cross-reference table, newer ones may use a stream.
    end = re.search(rb'startxref\s+([0-9]{1,10})\s+%%EOF\s*\Z', data[-1024:])
    if not re.match(rb'%PDF-[12]\.\d[\r\n]', data) or not end:
        raise ValidationError(INVALID)
    offset = int(end[1])
    if not re.match(rb'(?:xref\s|\d+\s+\d+\s+obj\b)', data[offset : offset + 64]):
        raise ValidationError(INVALID)


def _text(data, extension):
    text = data.decode('utf-8-sig')
    if not text or text.startswith('%PDF-') or re.search(r'[\x00-\x08\x0b\x0e-\x1f\x7f]', text):
        raise ValidationError('Upload readable UTF-8 text.')
    if extension == '.csv':
        for _ in csv.reader(StringIO(text, newline=''), strict=True):
            pass


def _reject_doctype(*args):
    raise ValidationError(INVALID)


def _check_xml(archive, path, root, part=None):
    # Inspect only the manifest and the main XML part without extracting files
    # or building an in-memory document tree.
    info = archive.getinfo(path)
    if info.file_size > MAX_BYTES or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or info.flag_bits & 1:
        raise ValidationError(INVALID)
    parser = expat.ParserCreate(namespace_separator=' ')
    parser.StartDoctypeDeclHandler = _reject_doctype
    found = found_root = False

    def start(tag, attrs):
        nonlocal found, found_root
        if not found_root:
            if tag != root:
                raise ValidationError(INVALID)
            found_root = True
        if part and tag == 'http://schemas.openxmlformats.org/package/2006/content-types Override':
            found |= (attrs.get('PartName'), attrs.get('ContentType')) == part

    parser.StartElementHandler = start
    with archive.open(info) as stream:
        parser.ParseFile(stream)
    if part and not found:
        raise ValidationError(INVALID)


def _office(data, extension):
    path, root, family = OFFICE_PARTS[extension]
    if not data.startswith(b'PK\x03\x04'):
        raise ValidationError(INVALID)
    with ZipFile(BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or any(name.lower().endswith('vbaproject.bin') for name in names):
            raise ValidationError(INVALID)
        _check_xml(
            archive,
            '[Content_Types].xml',
            'http://schemas.openxmlformats.org/package/2006/content-types Types',
            ('/' + path, MIME_TYPES[extension] + '.main+xml'),
        )
        _check_xml(archive, path, f'http://schemas.openxmlformats.org/{family}/2006/main {root}')


def validate_upload(file):
    name = file.name
    if not name or not name.isprintable() or any(char in name for char in '/\\:') or len(name) > 255:
        raise ValidationError('Choose a file name without paths or control characters.')
    extension = PurePath(name).suffix.lower()
    if extension not in MIME_TYPES:
        raise ValidationError('Choose a supported evidence file type.')
    file.seek(0)
    mb = get_settings().evidence_mb
    limit = mb * 1024 * 1024
    data = file.read(limit + 1)
    if not data or len(data) > limit:
        raise ValidationError(f'Choose a nonempty file no larger than {mb} MB.')
    try:
        if extension in IMAGE_FORMATS:
            _image(data, extension)
        elif extension in OFFICE_PARTS:
            _office(data, extension)
        elif extension == '.pdf':
            _pdf(data)
        else:
            _text(data, extension)
    except (
        OSError,
        ValueError,
        SyntaxError,
        KeyError,
        EOFError,
        BadZipFile,
        NotImplementedError,
        ZlibError,
        expat.ExpatError,
        csv.Error,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as error:
        raise ValidationError(INVALID) from error
    return data, MIME_TYPES[extension]
