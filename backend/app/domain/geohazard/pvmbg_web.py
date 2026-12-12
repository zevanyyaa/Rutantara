"""Public Badan Geologi report index, separate from authenticated MAGMA API.

Only report metadata and official links are collected. No credentials, no hazard
inference, no map geometry from article titles, no republishing article bodies.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from .normalize import UUID

ROOT = 'https://geologi.esdm.go.id'
ARCHIVE = ROOT + '/pvmbg/arsip-berita'
SOURCE = 'PVMBG / Badan Geologi (arsip web)'
MONTHS = {m: i for i, m in enumerate('januari februari maret april mei juni juli agustus september oktober november desember'.split(), 1)}
ROUTE = re.compile(r'/media-center/vsi/(analisis-geologi|kejadian-gerakan-tanah)/(' + UUID + r')/?')


def report_url(href):
    if not isinstance(href, str) or len(href) > 500:
        return None
    try:
        u = urlsplit(urljoin(ARCHIVE, href))
        if (u.scheme != 'https' or u.netloc != 'geologi.esdm.go.id' or u.query or u.fragment):
            return None
        match = ROUTE.fullmatch(u.path)
        if match:
            return ROOT + u.path.rstrip('/'), ('earthquake' if match[1] == 'analisis-geologi' else 'landslide')
    except ValueError:
        pass
    return None


def title_date(title):
    match = re.search(r'\b(\d{1,2})\s+(' + '|'.join(MONTHS) + r')\s+(20\d{2})\b', title, re.I)
    if match:
        try:
            return date(int(match[3]), MONTHS[match[2].lower()], int(match[1])).isoformat()
        except ValueError:
            pass
    return None


def row(url, kind, title, *, report_date=None, date_label=None, historical=False):
    return {'id': 'pvmbg-web:'+hashlib.sha256(url.encode()).hexdigest()[:20],
            'source': SOURCE, 'kind': kind, 'title': title, 'url': url,
            'time': None, 'report_date': report_date or title_date(title),
            'date_label': date_label or 'Tanggal pada judul',
            'lat': None, 'lon': None, 'magnitude': None, 'depth_km': None,
            'notice_type': 'ARSIP WEB PVMBG', 'historical_reference': historical,
            'description': 'Indeks laporan resmi. Baca analisis dan rekomendasi lengkap di tautan sumber. Bukan peringatan aktif atau data navigasi.'}


class ArchiveParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.current = None
        self.chunks = []
        self.rows = {}
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        if tag == 'a' and not self.skip:
            self.finish_anchor()
            self.current = report_url(dict(attrs).get('href'))
            self.chunks = []

    def handle_data(self, data):
        if self.current and not self.skip and len(self.chunks) < 100:
            self.chunks.append(data[:500])

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip-1)
        if tag == 'a':
            self.finish_anchor()

    def finish_anchor(self):
        if self.current:
            url, kind = self.current
            title = ' '.join(' '.join(self.chunks).split())[:350]
            # Ignore duplicate "Selengkapnya", icons and other navigation links.
            if len(title) >= 20 and re.search(r'\b(gempa\s*bumi|gempa|tsunami|gerakan\s+tanah|longsor|relokasi|lahan)\b', title, re.I):
                if url not in self.rows or len(title) > len(self.rows[url]['title']):
                    self.rows[url] = row(url, kind, title)
        self.current = None
        self.chunks = []


def parse_archive(raw):
    p = ArchiveParser()
    p.feed(raw.decode('utf-8-sig', errors='replace'))
    p.close()
    p.finish_anchor()
    if not p.rows:
        raise ValueError('No recognizable official report links')
    return list(p.rows.values())[:50]


# References inspected on 2026-12-12. Titles are short editorial labels,
# not copied article text. These are not an HTTP response or a live snapshot.
_REFERENCE_ROWS = (
    ('analisis-geologi/499c72d6-27f3-4c2c-82f7-5ecbde2f2644', 'earthquake', 'Analisis gempa Melonguane, Sulawesi Utara', '2026-11-22'),
    ('analisis-geologi/22df65b4-6861-4f13-b22b-944fa48cf3a6', 'earthquake', 'Analisis gempa Maluku Barat Daya', '2026-11-21'),
    ('analisis-geologi/cb740554-d6cc-40da-8505-723f6c6b4bff', 'earthquake', 'Analisis gempa Gorontalo Utara', '2026-11-15'),
    ('kejadian-gerakan-tanah/65e862d6-9f63-4bca-9e76-f2088a01c3dc', 'landslide', 'Pemeriksaan lahan relokasi Batahan, Mandailing Natal', '2026-11-25'),
)


def references(kind):
    return [row(ROOT+'/media-center/vsi/'+path, k, title, report_date=day,
                date_label='Tanggal publikasi', historical=True)
            for path,k,title,day in _REFERENCE_ROWS if k == kind]
