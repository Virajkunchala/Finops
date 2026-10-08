"""Bounded, read-only extraction of the first visible sheet in an XLSX workbook."""

import io
import posixpath
import re
import zipfile
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree as ET

MAX_ARCHIVE_FILES = 200
MAX_EXPANDED_BYTES = 50 * 1024 * 1024
MAX_ROWS = 10_000

MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
DOC_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
BUILTIN_DATE_FORMATS = set(range(14, 23)) | set(range(27, 37)) | {45, 46, 47} | set(range(50, 59))
CELL_REFERENCE = re.compile(r"^([A-Z]+)")


class XlsxReadError(ValueError):
    """The workbook is invalid or exceeds the supported extraction limits."""


def _xml_root(raw: bytes) -> ET.Element:
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise XlsxReadError("The spreadsheet contains unsupported XML declarations")
    try:
        return ET.fromstring(raw)
    except ET.ParseError as exc:
        raise XlsxReadError("The spreadsheet contains invalid workbook data") from exc


def _column_index(reference: str) -> int:
    match = CELL_REFERENCE.match(reference)
    if match is None:
        raise XlsxReadError("The spreadsheet contains an invalid cell reference")
    result = 0
    for char in match.group(1):
        result = result * 26 + ord(char) - ord("A") + 1
    if result > 256:
        raise XlsxReadError("The worksheet has too many columns")
    return result - 1


def _date_style_ids(archive: zipfile.ZipFile) -> set[int]:
    try:
        root = _xml_root(archive.read("xl/styles.xml"))
    except KeyError:
        return set()
    custom_formats: dict[int, str] = {}
    formats = root.find(f"{MAIN}numFmts")
    if formats is not None:
        custom_formats = {
            int(item.attrib["numFmtId"]): item.attrib.get("formatCode", "")
            for item in formats.findall(f"{MAIN}numFmt")
        }
    xfs = root.find(f"{MAIN}cellXfs")
    if xfs is None:
        return set()
    dates: set[int] = set()
    for style_index, xf in enumerate(xfs.findall(f"{MAIN}xf")):
        try:
            number_format = int(xf.attrib.get("numFmtId", "0"))
        except ValueError as exc:
            raise XlsxReadError("The workbook contains an invalid number format") from exc
        custom = re.sub(r'"[^\"]*"|\\.|\[[^\]]*\]', "", custom_formats.get(number_format, ""))
        if number_format in BUILTIN_DATE_FORMATS or re.search(r"(?i)[dmyhs]", custom):
            dates.add(style_index)
    return dates


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    try:
        root = _xml_root(archive.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    values: list[str] = []
    for item in root.findall(f"{MAIN}si"):
        values.append("".join(text.text or "" for text in item.iter(f"{MAIN}t")))
    return values


def _worksheet_path(archive: zipfile.ZipFile) -> tuple[str, str]:
    workbook = _xml_root(archive.read("xl/workbook.xml"))
    relationships = _xml_root(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {
        item.attrib["Id"]: item.attrib["Target"]
        for item in relationships.findall(f"{PKG_REL}Relationship")
    }
    sheets = workbook.find(f"{MAIN}sheets")
    if sheets is None:
        raise XlsxReadError("The workbook has no worksheets")
    for sheet in sheets.findall(f"{MAIN}sheet"):
        if sheet.attrib.get("state", "visible") != "visible":
            continue
        relationship_id = sheet.attrib.get(f"{DOC_REL}id")
        target = targets.get(relationship_id or "")
        if not target:
            raise XlsxReadError("The first visible worksheet is missing")
        path = posixpath.normpath(target.lstrip("/") if target.startswith("/") else f"xl/{target}")
        if not path.startswith("xl/worksheets/"):
            raise XlsxReadError("The worksheet path is not supported")
        return sheet.attrib.get("name", "Sheet1")[:100], path
    raise XlsxReadError("The workbook has no visible worksheet")


def _column_text(
    cell: ET.Element, shared: list[str], date_styles: set[int], date_1904: bool
) -> str:
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        inline = cell.find(f"{MAIN}is")
        if inline is None:
            return ""
        return "".join(text.text or "" for text in inline.iter(f"{MAIN}t"))
    value = cell.find(f"{MAIN}v")
    if value is None or value.text is None:
        return ""
    raw = value.text
    if cell_type == "s":
        try:
            shared_index = int(raw)
            if shared_index < 0:
                raise IndexError
            return shared[shared_index]
        except (ValueError, IndexError) as exc:
            raise XlsxReadError("The workbook refers to a missing shared string") from exc
    if cell_type == "b":
        return "TRUE" if raw == "1" else "FALSE"
    if cell_type in {"str", "e"}:
        return raw
    if cell_type == "d":
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()
        except ValueError as exc:
            raise XlsxReadError("The workbook contains an invalid date value") from exc
    try:
        style_id = int(cell.attrib.get("s", "0"))
    except ValueError as exc:
        raise XlsxReadError("The workbook contains an invalid cell style") from exc
    if style_id in date_styles:
        try:
            serial = Decimal(raw)
            excel_epoch = datetime(1904, 1, 1) if date_1904 else datetime(1899, 12, 30)
            if not date_1904 and serial < 60:
                serial += 1
            return (excel_epoch + timedelta(days=float(serial))).date().isoformat()
        except (InvalidOperation, OverflowError, ValueError) as exc:
            raise XlsxReadError("The workbook contains an invalid date value") from exc
    return raw


def read_xlsx_table(raw_content: bytes) -> tuple[str, list[list[str]]]:
    """Return worksheet name and rows while enforcing limits on the ZIP container."""

    try:
        archive = zipfile.ZipFile(io.BytesIO(raw_content))
    except zipfile.BadZipFile as exc:
        raise XlsxReadError("Upload a valid .xlsx spreadsheet") from exc
    with archive:
        members = archive.infolist()
        if len(members) > MAX_ARCHIVE_FILES:
            raise XlsxReadError("The spreadsheet contains too many internal files")
        if sum(member.file_size for member in members) > MAX_EXPANDED_BYTES:
            raise XlsxReadError("The spreadsheet expands beyond the supported size")
        if "[Content_Types].xml" not in archive.namelist():
            raise XlsxReadError("Upload a valid .xlsx spreadsheet")
        try:
            sheet_name, sheet_path = _worksheet_path(archive)
            workbook = _xml_root(archive.read("xl/workbook.xml"))
            properties = workbook.find(f"{MAIN}workbookPr")
            date_1904 = properties is not None and properties.attrib.get("date1904") in {
                "1",
                "true",
            }
            shared = _shared_strings(archive)
            date_styles = _date_style_ids(archive)
            sheet_xml = archive.read(sheet_path)
        except KeyError as exc:
            raise XlsxReadError("The workbook is missing required spreadsheet data") from exc
        if b"<!DOCTYPE" in sheet_xml.upper() or b"<!ENTITY" in sheet_xml.upper():
            raise XlsxReadError("The worksheet contains unsupported XML declarations")

        rows: list[list[str]] = []
        expected_row = 1
        try:
            for _, element in ET.iterparse(io.BytesIO(sheet_xml), events=("end",)):
                if element.tag != f"{MAIN}row":
                    continue
                try:
                    row_number = int(element.attrib.get("r", str(expected_row)))
                except ValueError as exc:
                    raise XlsxReadError("The worksheet contains an invalid row number") from exc
                if row_number > MAX_ROWS + 1:
                    raise XlsxReadError(f"Spreadsheets are limited to {MAX_ROWS:,} data rows")
                while expected_row < row_number:
                    rows.append([])
                    expected_row += 1
                values: list[str] = []
                for cell in element.findall(f"{MAIN}c"):
                    index = _column_index(cell.attrib.get("r", ""))
                    if len(values) <= index:
                        values.extend([""] * (index + 1 - len(values)))
                    values[index] = _column_text(cell, shared, date_styles, date_1904)
                rows.append(values)
                expected_row = row_number + 1
                element.clear()
        except ET.ParseError as exc:
            raise XlsxReadError("The worksheet contains invalid XML") from exc
        return sheet_name, rows
