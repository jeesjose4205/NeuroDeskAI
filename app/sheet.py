"""Small, macro-free Excel workbook with literal headers."""
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape
import re


def write_sheet(path, text):
    columns = re.split(r",\s*| and ", text, flags=re.I)
    if len(columns) > 26 or any(len(c) > 255 or any(ord(x)<32 for x in c) for c in columns):
        raise ValueError("Use up to 26 short column names.")
    ns = "http://schemas.openxmlformats.org/"
    rel = ns + "officeDocument/2006/relationships"
    main = ns + "spreadsheetml/2006/main"
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml."

    def relationship(kind, target):
        return (f'<Relationships xmlns="{ns}package/2006/relationships">'
                f'<Relationship Id="rId1" Type="{rel}/{kind}" Target="{target}"/></Relationships>')

    cells = "".join(f'<c r="{chr(65+i)}1" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
                    for i,value in enumerate(columns))
    with ZipFile(path, "w", ZIP_DEFLATED) as book:
        book.writestr("[Content_Types].xml",
            f'<Types xmlns="{ns}package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{mime}sheet.main+xml"/>'
            f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{mime}worksheet+xml"/></Types>')
        book.writestr("_rels/.rels", relationship("officeDocument", "xl/workbook.xml"))
        book.writestr("xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>')
        book.writestr("xl/_rels/workbook.xml.rels", relationship("worksheet", "worksheets/sheet1.xml"))
        book.writestr("xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{main}"><sheetData><row r="1">{cells}</row></sheetData></worksheet>')
