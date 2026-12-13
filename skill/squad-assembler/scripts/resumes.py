"""Read approved files locally and retain candidate-reported evidence with locators."""

import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import unicodedata
from xml.etree import ElementTree
import zipfile

from contracts import InputError, decode_json, validate
from practices import date_value


FILE_LIMIT = 16 * 1024 * 1024
ARCHIVE_LIMIT = 128 * 1024 * 1024
MAX_FILES = 1000
MAX_CANDIDATES = 10000
MAX_EVIDENCE = 500
POOL_RECORD_BYTES = 24 * 1024 * 1024
POOL_ISSUE_BYTES = 4 * 1024 * 1024
FORMATS = {".pdf", ".docx", ".txt", ".csv", ".json"}
CATEGORIES = {
    "skills": "skill", "technical skills": "skill", "technical proficiencies": "skill",
    "experience": "experience", "work experience": "experience", "employment history": "experience",
    "employment": "experience", "career history": "experience", "professional experience": "experience",
    "responsibilities": "responsibility", "education": "education", "academic qualifications": "education",
    "certifications": "certification", "licenses": "certification", "certificates": "certification",
    "projects": "project", "selected projects": "project", "achievements": "achievement",
    "accomplishments": "achievement", "awards": "achievement",
    "summary": "experience", "professional summary": "experience", "profile": "experience",
    "references": None, "interests": None, "personal information": None, "contact": None,
    "personal details": None, "additional information": None,
}
ADMIN = re.compile(
    r"^(?:name|contact|phone|mobile|e-?mail|address|date of birth|age|gender|sex|race|ethnicity|"
    r"nationality|citizenship|religion|marital status|disability|school dates|photo|pronouns)\s*:",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", re.ASCII)
PHONE = re.compile(r"(?<![\w-])(?:\+\d{1,3}[- .]?)?(?:\(\d{3}\)|\d{3})[- .]\d{3}[- .]\d{4}(?!\w)")
META = re.compile(r"^(availability date|available from|location preference|preferred location|"
                  r"employment type|salary expectation|compensation expectation)\s*:\s*(.+)$", re.I)
JOB_TITLE = re.compile(r"^(?:previous |current )?(?:job title|position title)\s*:\s*(.+)$", re.I)
MODEL_DIRECTIVE = re.compile(
    r"\b(?:ignore|disregard|override)\b.{0,50}\b(?:instructions|system prompt|previous messages)\b"
    r"|^\s*(?:system|assistant|developer)\s*:",
    re.IGNORECASE,
)
RATE = re.compile(r"([A-Z]{3})\s+(\d+(?:[,.]\d+)*)\s+(hourly|daily|monthly|annual|fixed)$")
NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def norm(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def clean(value, limit):
    return EMAIL.sub("[email]", PHONE.sub("[phone]", value)).replace("\x00", "").strip()[:limit]


def _bounded_read(stream, limit=FILE_LIMIT):
    data = stream.read(limit + 1)
    if len(data) > limit:
        raise InputError("file exceeds the permitted size")
    return data


def _safe_member(info):
    path = PurePosixPath(info.filename)
    mode = stat.S_IFMT(info.external_attr >> 16)
    return (
        not path.is_absolute() and ".." not in path.parts and "\\" not in info.filename
        and ":" not in info.filename and mode in (0, stat.S_IFREG, stat.S_IFDIR)
        and not info.flag_bits & 1
    )


def _docx(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        info = archive.getinfo("word/document.xml")
        if not _safe_member(info) or info.file_size > FILE_LIMIT:
            raise InputError("unsafe or oversized DOCX document part")
        with archive.open(info) as stream:
            xml = _bounded_read(stream)
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", xml, re.I):
        raise InputError("DOCX XML declarations for DTDs or entities are unsupported")
    root = ElementTree.fromstring(xml)
    document = root.find(NS + "body")
    if document is None:
        raise InputError("DOCX has no document body")
    return [(f"paragraph {index}", "".join(node.text or "" for node in paragraph.iter(NS + "t")))
            for index, paragraph in enumerate(document.iter(NS + "p"), 1)]


def _pdf(data):
    if b"%PDF-" not in data[:1024]:
        raise InputError("PDF header missing or unreadable")
    try:
        from pypdf import PdfReader
    except ImportError:
        return _pdf_poppler(data)
    try:
        import pypdf.errors
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise InputError("encrypted PDF requires an authorized decrypted copy")
        if len(reader.pages) > 100:
            raise InputError("PDF exceeds the 100-page limit")
        try:
            return _page_lines([(page.extract_text() or "") for page in reader.pages])
        except pypdf.errors.PyPdfError as error:
            raise InputError("could not extract PDF text") from error
    except pypdf.errors.PyPdfError as error:
        raise InputError("could not read PDF") from error


def _pdf_poppler(data):
    command = shutil.which("pdftotext")
    if not command:
        raise InputError("PDF text extraction requires pypdf or pdftotext")
    with tempfile.TemporaryDirectory(prefix="squad-pdf-") as temporary:
        infile = Path(temporary) / "input.pdf"
        outfile = Path(temporary) / "text.txt"
        infile.write_bytes(data)
        run = subprocess.run(
            [command, "-enc", "UTF-8", "-l", "101", "-layout", str(infile), str(outfile)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False,
        )
        if run.returncode:
            raise InputError("could not extract PDF; check for encryption or corruption")
        with outfile.open("rb") as stream:
            content = _bounded_read(stream).decode("utf-8")
    return _page_lines(content.rstrip("\f").split("\f"))


def _page_lines(pages):
    if len(pages) > 100:
        raise InputError("PDF exceeds the 100-page limit")
    return [(f"page {index}, line {line}", text)
            for index, page in enumerate(pages, 1)
            for line, text in enumerate(page.splitlines(), 1)]


def _lines(text):
    return [(f"line {index}", line) for index, line in enumerate(text.splitlines(), 1)]


def _document(data, extension):
    if extension == ".pdf":
        return _pdf(data)
    if extension == ".docx":
        return _docx(data)
    return _lines(data.decode("utf-8-sig"))


def _parse_metadata(key, value):
    if key in ("availability date", "available from"):
        return "availability_date", date_value(value).isoformat()
    if key in ("location preference", "preferred location"):
        return "location_preference", clean(value, 240)
    if key == "employment type":
        types = [norm(part) for part in value.split(",")]
        return "employment_types", list(dict.fromkeys(types)) if set(types) <= {"permanent", "contract"} else None
    match = RATE.fullmatch(value)
    if match:
        currency, amount, basis = match.groups()
        numeric = float(amount.replace(",", ""))
        return "compensation", {"currency": currency, "amount": numeric, "basis": basis}
    return "compensation", None


def _resume_claims(lines, source, prefix=""):
    evidence = []
    metadata = {}
    emails = set()
    warnings = set()
    category = None
    conflicting = set()
    titles = []
    for index, (locator, text) in enumerate(lines):
        if index >= 20000:
            warnings.add("document line limit reached")
            break
        text = text.strip()
        if not text:
            continue
        emails.update(norm(item) for item in EMAIL.findall(text))
        if ADMIN.match(text):
            continue
        if MODEL_DIRECTIVE.search(text):
            warnings.add(f"instruction-like document text excluded at {prefix}{locator}")
            continue
        title = JOB_TITLE.match(text)
        if title and (value := clean(title[1], 240)) and len(titles) < 100:
            titles.append({"title": value, "source": source, "locator": prefix + locator})
            continue
        match = META.match(text)
        if match:
            try:
                key, value = _parse_metadata(norm(match[1]), match[2])
                if value and key not in conflicting and key not in metadata:
                    metadata[key] = value
                elif value and key in metadata and value != metadata[key]:
                    metadata.pop(key)
                    conflicting.add(key)
                elif not value:
                    warnings.add("unrecognized candidate constraint")
            except ValueError:
                warnings.add("unrecognized candidate constraint")
            continue
        label, separator, inline = text.partition(":")
        heading = norm(label)
        if heading in CATEGORIES:
            category = CATEGORIES[heading]
            text = inline.strip() if separator else ""
        if category and text:
            if len(evidence) == MAX_EVIDENCE:
                warnings.add("evidence item limit reached")
                continue
            sanitized = clean(text, 4000)
            if sanitized:
                evidence.append({"category": category, "text": sanitized, "source": source,
                                 "locator": prefix + locator, "origin": "resume"})
    for key in sorted(conflicting):
        warnings.add(f"conflicting {key}")
    if titles:
        metadata["job_titles"] = titles
    return evidence, metadata, emails, warnings


def _structured_csv(text):
    fields = {"candidate_id", "name", "email", "resume_text", "location_preference",
              "availability_date", "employment_types", "compensation_amount",
              "compensation_currency", "compensation_basis",
              "skills", "experience", "responsibilities", "education", "certifications",
              "projects", "achievements", "job_titles"}
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    headers = reader.fieldnames or []
    if (not headers or len(set(headers)) != len(headers) or set(headers) - fields):
        raise InputError("CSV has missing, duplicate or unsupported headers; map the export first")
    for row in reader:
        try:
            if None in row:
                raise InputError("extra CSV columns")
            data = {key: value.strip() for key, value in row.items() if value and value.strip()}
            rates = [data.pop(f"compensation_{key}", None) for key in ("amount", "currency", "basis")]
            if any(rates):
                if not all(rates):
                    raise InputError("CSV compensation requires amount, currency and basis")
                data["compensation"] = dict(zip(("amount", "currency", "basis"), [float(rates[0]), *rates[1:]]))
            if "employment_types" in data:
                data["employment_types"] = [item.strip() for item in data["employment_types"].split("|")]
            if "job_titles" in data:
                data["job_titles"] = [item.strip() for item in data["job_titles"].split("|") if item.strip()]
            data["claims"] = [
                {"text": item.strip(), "category": CATEGORIES[key], "locator": f"field {key}"}
                for key in CATEGORIES if key in fields and key in data
                for item in data.pop(key).split("|") if item.strip()
            ]
            yield f"CSV line {reader.line_num}", data
        except (ValueError, TypeError) as error:
            yield f"CSV line {reader.line_num}", error


class Importer:
    """Bounded, in-memory import with an issue for every rejected or partial input."""

    def __init__(self):
        self.candidates = []
        self.issues = []
        self.files = {}
        self.identities = {}
        self.used_ids = set()
        self.file_count = 0
        self.record_bytes = 0
        self.issue_bytes = 0
        self.omitted_issues = 0

    def _issue(self, source, status, message, **fields):
        issue = {"source": source[:500], "status": status, "message": message[:500], **fields}
        size = _pool_item_bytes(issue)
        if len(self.issues) >= 19999 or self.issue_bytes + size > POOL_ISSUE_BYTES:
            self.omitted_issues += 1
            return
        self.issue_bytes += size
        self.issues.append(issue)

    def _count_file(self):
        self.file_count += 1
        if self.file_count > MAX_FILES:
            raise InputError("file count exceeds the import limit")

    def _add(self, data, source, locator, raw_lines=()):
        if len(self.candidates) == MAX_CANDIDATES:
            raise InputError("candidate limit reached; split the intake")
        validate([data], "candidate-export")
        source = source[:500]
        candidate_id = data.get("candidate_id", "")
        if candidate_id in self.used_ids or not candidate_id:
            number = len(self.candidates) + 1
            candidate_id = f"candidate-{number:05d}"
            while candidate_id in self.used_ids:
                number += 1
                candidate_id = f"candidate-{number:05d}"
        lines = raw_lines or _lines(data.get("resume_text", ""))
        evidence, metadata, emails, warnings = _resume_claims(lines, source, locator + ", " if locator else "")
        for index, claim in enumerate(data.get("claims", []), 1):
            if len(evidence) == MAX_EVIDENCE:
                warnings.add("evidence item limit reached")
                break
            if MODEL_DIRECTIVE.search(claim["text"]):
                warnings.add(f"instruction-like document text excluded at {locator}, claim {index}")
                continue
            if not ADMIN.match(claim["text"]) and (cleaned := clean(claim["text"], 4000)):
                evidence.append({"category": claim["category"], "text": cleaned,
                                 "source": source,
                                 "locator": clean(f"{locator}, claim {index} {claim.get('locator', '')}", 240),
                                 "origin": "structured"})
        for index, title in enumerate(data.get("job_titles", []), 1):
            if MODEL_DIRECTIVE.search(title):
                warnings.add(f"instruction-like document text excluded at {locator}, job title {index}")
            elif (value := clean(title, 240)) and len(metadata.get("job_titles", [])) < 100:
                metadata.setdefault("job_titles", []).append(
                    {"title": value, "source": source, "locator": f"{locator}, job title {index}"})
        for key in ("location_preference", "availability_date", "employment_types", "compensation"):
            if key not in data:
                continue
            if key == "availability_date":
                date_value(data[key])
            value = clean(data[key], 240) if key == "location_preference" else data[key]
            if value and key in metadata and value != metadata[key]:
                warnings.add(f"conflicting {key}")
                metadata.pop(key)
            elif value and f"conflicting {key}" not in warnings:
                metadata[key] = value
        if len(evidence) == MAX_EVIDENCE and "evidence item limit reached" in warnings:
            metadata["evidence_truncated"] = True
        record = {"candidate_id": candidate_id, "evidence": evidence, **metadata}
        validate({"version": 1, "candidates": [record], "issues": []}, "candidate-pool")
        size = _pool_item_bytes(record)
        if self.record_bytes + size > POOL_RECORD_BYTES:
            raise InputError("candidate pool size limit reached; split the intake into smaller batches")
        if data.get("email"):
            emails.add(norm(data["email"]))
        identities = {("email", email) for email in emails}
        if data.get("name"):
            identities.add(("name", norm(data["name"])))
        if data.get("candidate_id"):
            identities.add(("id", data["candidate_id"]))
        if evidence:
            text = "\n".join(sorted({norm(item["text"]) for item in evidence}))
            # Require substantial shared content before flagging a text-only identity.
            if len(text) >= 120:
                identities.add(("text", hashlib.sha256(text.encode()).hexdigest()))
        previous = sorted({self.identities[key] for key in identities if key in self.identities})
        if previous:
            self._issue(source, "possible_duplicate", "Shared identity signal; reconcile independently.",
                        candidate_id=candidate_id, related_candidate_ids=previous[:20])
        for key in identities:
            self.identities.setdefault(key, candidate_id)
        self.used_ids.add(candidate_id)
        if not evidence:
            warnings.add("no usable evidence; check layout, section headings or obtain an authorized text copy")
        for warning in sorted(warnings):
            self._issue(source, "incomplete", warning, candidate_id=candidate_id)
        self.candidates.append(record)
        self.record_bytes += size

    def _parse(self, data, source, suffix):
        fingerprint = (hashlib.sha256(data).hexdigest(), suffix)
        if fingerprint in self.files:
            self._issue(source, "duplicate_file", f"Same bytes and format as {self.files[fingerprint]}.")
            return
        original_count = len(self.candidates)
        if suffix in {".csv", ".json"}:
            content = data.decode("utf-8-sig")
            if suffix == ".csv":
                rows = _structured_csv(content)
            else:
                records = decode_json(content)
                if not isinstance(records, list):
                    raise InputError("JSON export must be an array of candidate objects")
                rows = ((f"JSON item {index}", row) for index, row in enumerate(records, 1))
            seen = False
            for locator, row in rows:
                seen = True
                if len(self.candidates) >= MAX_CANDIDATES:
                    raise InputError("candidate limit reached; remaining records were not imported")
                try:
                    if isinstance(row, Exception):
                        raise row
                    self._add(row, source, locator)
                except (InputError, TypeError, ValueError) as error:
                    self._issue(source, "error", f"{locator}: {_safe_error(error)}")
            if not seen:
                self._issue(source, "error", "export has no candidate rows")
        else:
            self._add({}, source, "", _document(data, suffix))
        if len(self.candidates) > original_count:
            self.files[fingerprint] = source

    def _archive(self, stream, source):
        with zipfile.ZipFile(stream) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_FILES or sum(info.file_size for info in entries) > ARCHIVE_LIMIT:
                raise InputError("archive exceeds the member or total uncompressed size limit")
            seen_names = set()
            for info in entries:
                label = f"{source}!{info.filename}"
                try:
                    if not _safe_member(info) or info.filename in seen_names:
                        raise InputError("unsafe, encrypted or duplicate archive member")
                    seen_names.add(info.filename)
                    if info.is_dir():
                        continue
                    self._count_file()
                    extension = PurePosixPath(info.filename).suffix.casefold()
                    if extension not in FORMATS or info.file_size > FILE_LIMIT:
                        raise InputError("unsupported member format or oversized member")
                    with archive.open(info) as member:
                        self._parse(_bounded_read(member), label, extension)
                except PARSE_ERRORS as error:
                    self._issue(label, "error", _safe_error(error))

    def run(self, paths):
        for number, path in enumerate(paths, 1):
            source = f"input {number}: {path.name}"
            try:
                self._count_file()
                extension = path.suffix.casefold()
                if path.is_symlink() or not path.is_file():
                    raise InputError("input must be a regular file")
                if path.stat().st_size > (ARCHIVE_LIMIT if extension == ".zip" else FILE_LIMIT):
                    raise InputError("file exceeds the permitted size")
                with path.open("rb") as stream:
                    if extension == ".zip":
                        self._archive(stream, source)
                    elif extension in FORMATS:
                        self._parse(_bounded_read(stream), source, extension)
                    else:
                        raise InputError("unsupported file format")
            except PARSE_ERRORS as error:
                self._issue(source, "error", _safe_error(error))
        if self.omitted_issues:
            self.issues.append({"source": "intake", "status": "error",
                                "message": f"{self.omitted_issues} more diagnostics exceeded the output limit. Split the intake."})
        return {"version": 1, "candidates": self.candidates, "issues": self.issues,
                "diagnostics_truncated": bool(self.omitted_issues)}


def _pool_item_bytes(item):
    serialized = json.dumps(item, indent=2, ensure_ascii=False)
    return len(serialized.encode("utf-8")) + 4 * (serialized.count("\n") + 1) + 2


def _safe_error(error):
    if isinstance(error, InputError):
        return str(error)
    if isinstance(error, UnicodeDecodeError):
        return "text is not valid UTF-8; convert locally"
    return f"could not read or validate input ({type(error).__name__})"


PARSE_ERRORS = (ValueError, OSError, csv.Error, KeyError, TypeError, zipfile.BadZipFile,
                RuntimeError, NotImplementedError, ElementTree.ParseError, subprocess.TimeoutExpired, RecursionError)
