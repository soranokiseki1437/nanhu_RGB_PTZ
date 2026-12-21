import os, re, copy
import docx
from docx.shared import Pt, Cm, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE_DIR = r'd:\PyProjects\RGB_PTZ_Integrated\课题\开题'
TEMPLATE_DOCX = os.path.join(BASE_DIR, r'03_合稿构建与交付\template_clean.docx')
OUTPUT_DOCX = os.path.join(BASE_DIR, r'03_合稿构建与交付\开题报告_最新合稿.docx')
DRAFT_DIR = os.path.join(BASE_DIR, '01_正文精修稿')
FIG_DIR = os.path.join(BASE_DIR, r'02_图表与绘图源码\export')

M_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


# ============================================================
# Low-level XML helpers (Fonts, Borders, Spacing, OMML Math)
# ============================================================
def set_run_font(run, cn_font='宋体', en_font='Times New Roman', size_pt=12, bold=False, italic=False, superscript=False, underline=False):
    run.bold = bold
    run.italic = italic
    run.font.superscript = superscript
    if underline:
        run.underline = True
    run.font.size = Pt(size_pt)
    run.font.name = en_font
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:ascii'), en_font)
    rFonts.set(qn('w:hAnsi'), en_font)
    rFonts.set(qn('w:eastAsia'), cn_font)
    rFonts.set(qn('w:cs'), en_font)


def set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent_pt=24, line_spacing_pt=20,
                    space_before_pt=0, space_after_pt=0, keep_with_next=False):
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Pt(first_indent_pt) if first_indent_pt else Pt(0)
    if line_spacing_pt:
        pf.line_spacing = Pt(line_spacing_pt)
    pf.space_before = Pt(space_before_pt)
    pf.space_after = Pt(space_after_pt)
    pf.keep_with_next = keep_with_next


def add_rich_text(p, text, cn_font='宋体', en_font='Times New Roman', size_pt=12, bold=False):
    """Add text with automatic superscript formatting for citations like [1], [1-3], [3, 4],
    plus clean handling of Unicode superscripts like 10⁻⁴."""
    # Split on citation brackets [1], [1-3], [3, 4] or 10⁻⁴
    pattern = re.compile(r'(\[\d+(?:[-,]\s*\d+)*\]|10⁻⁴)')
    parts = pattern.split(text)
    for part in parts:
        if not part:
            continue
        if part == '10⁻⁴':
            r1 = p.add_run('10')
            set_run_font(r1, cn_font, en_font, size_pt, bold=bold)
            r2 = p.add_run('-4')
            set_run_font(r2, cn_font, en_font, size_pt, bold=bold, superscript=True)
        elif re.fullmatch(r'\[\d+(?:[-,]\s*\d+)*\]', part):
            r = p.add_run(part)
            set_run_font(r, cn_font, en_font, size_pt, bold=bold, superscript=True)
        else:
            r = p.add_run(part)
            set_run_font(r, cn_font, en_font, size_pt, bold=bold)


def clear_cell(cell):
    """Remove all existing paragraphs/tables inside a cell, leaving one clean empty paragraph."""
    tc = cell._tc
    for child in list(tc):
        if child.tag != qn('w:tcPr'):
            tc.remove(child)
    p = OxmlElement('w:p')
    tc.append(p)
    return cell.paragraphs[0]


def add_heading_para(cell, text, level=2, first_para=None):
    p = first_para if first_para is not None else cell.add_paragraph()
    if level == 2:
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent_pt=0, line_spacing_pt=20,
                        space_before_pt=6, space_after_pt=3, keep_with_next=False)
        r = p.add_run(text)
        set_run_font(r, cn_font='黑体', en_font='Times New Roman', size_pt=12, bold=False)
    elif level == 3:
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent_pt=24, line_spacing_pt=20,
                        space_before_pt=4, space_after_pt=2, keep_with_next=False)
        r = p.add_run(text)
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=12, bold=True)
    else:
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent_pt=24, line_spacing_pt=20,
                        space_before_pt=3, space_after_pt=1, keep_with_next=False)
        r = p.add_run(text)
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=12, bold=True)
    return p


def add_body_para(cell, text, first_para=None, bold_prefix=None):
    p = first_para if first_para is not None else cell.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent_pt=24, line_spacing_pt=20,
                    space_before_pt=0, space_after_pt=0)
    if bold_prefix and text.startswith(bold_prefix):
        r = p.add_run(bold_prefix)
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=12, bold=True)
        add_rich_text(p, text[len(bold_prefix):], size_pt=12)
    else:
        add_rich_text(p, text, size_pt=12)
    return p


def add_figure_block(cell, img_filename, caption, width_cm=14.2):
    img_path = os.path.join(FIG_DIR, img_filename)
    if not os.path.exists(img_path):
        raise FileNotFoundError(f'Missing figure: {img_path}')
    p_img = cell.add_paragraph()
    set_para_format(p_img, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=None,
                    space_before_pt=6, space_after_pt=2, keep_with_next=True)
    run = p_img.add_run()
    run.add_picture(img_path, width=Cm(width_cm))

    p_cap = cell.add_paragraph()
    set_para_format(p_cap, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=16,
                    space_before_pt=2, space_after_pt=6, keep_with_next=False)
    r = p_cap.add_run(caption)
    set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=10.5, bold=False)


# ============================================================
# Native Word OMML Equation Builders (editable in Word Equation Editor!)
# ============================================================
def _mr(text, italic=True, bold=False):
    sty = 'bi' if (bold and italic) else ('b' if bold else ('i' if italic else 'p'))
    text_esc = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return (
        f'<m:r>'
        f'<m:rPr><m:sty m:val="{sty}"/></m:rPr>'
        f'<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="22"/></w:rPr>'
        f'<m:t>{text_esc}</m:t>'
        f'</m:r>'
    )

def _msub(base_xml, sub_xml):
    return f'<m:sSub><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub></m:sSub>'

def _msup(base_xml, sup_xml):
    return f'<m:sSup><m:e>{base_xml}</m:e><m:sup>{sup_xml}</m:sup></m:sSup>'

def _msubsup(base_xml, sub_xml, sup_xml):
    return f'<m:sSubSup><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub><m:sup>{sup_xml}</m:sup></m:sSubSup>'

def _mfrac(num_xml, den_xml):
    return f'<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>'

def _mrad(inner_xml):
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{inner_xml}</m:e></m:rad>'

def _macc(base_xml, ch='̂'):
    return f'<m:acc><m:accPr><m:chr m:val="{ch}"/></m:accPr><m:e>{base_xml}</m:e></m:acc>'

def _mdel(inner_xml, beg='(', end=')'):
    return f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr><m:e>{inner_xml}</m:e></m:d>'

def add_omml_equation(cell, omath_inner_xml, eq_num=''):
    """Insert a centered native Word OMML equation with optional right-aligned equation number using a clean borderless 3-col layout or centered paragraph."""
    p = cell.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=18,
                    space_before_pt=3, space_after_pt=3)
    omml_str = (
        f'<m:oMath xmlns:m="{M_NS}" xmlns:w="{W_NS}">'
        f'{omath_inner_xml}'
        f'</m:oMath>'
    )
    p._p.append(parse_xml(omml_str))
    if eq_num:
        r = p.add_run(f'    {eq_num}')
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=11)


# Pre-built exact OMML XML for all 9 formulas in Section 3.2
OMML_FORMULAS = {
    'eq_bisgp': (
        _msub(_mr('F'), _mr('2', False)) + _mr(' = ', False)
        + _msubsup(_mr('P'), _mr('2', False), _mr('′', False))
        + _mr(' ⊙ ', False)
        + _mdel(
            _mr('0.5 + ', False) + _mr('G')
            + _mdel(
                _mr('Concat', False)
                + _mdel(
                    _mr('Up', False) + _mdel(_msub(_mr('P'), _mr('4', False)))
                    + _mr(', ', False) + _msub(_mr('P'), _mr('3', False))
                    + _mr(', ', False) + _msubsup(_mr('P'), _mr('2', False), _mr('′', False))
                )
            ),
            beg='[', end=']'
        )
    ),
    'eq_sbl1': (
        _mr('L') + _mr(' = ', False) + _msub(_mr('L'), _mr('CIoU', False))
        + _mr(' + ', False) + _mr('λ') + _mr(' · ', False)
        + _mfrac(
            _mdel(_mr('t') + _mr(' − ', False) + _msup(_mr('t'), _mr('*', False)), beg='|', end='|'),
            _mrad(_mr('w') + _mr(' · ', False) + _mr('h')) + _mr(' + ', False) + _msub(_mr('τ'), _mr('0', False))
        )
    ),
    'eq_repvgg': (
        _mr('W') + _mr(' = ', False) + _msub(_mr('W'), _mr('3', False))
        + _mr(' + ', False) + _mr('Pad', False) + _mdel(_msub(_mr('W'), _mr('1', False)))
        + _mr(' + ', False) + _msub(_mr('W'), _mr('0', False))
        + _mr(' ,   ', False)
        + _mr('b') + _mr(' = ', False) + _msub(_mr('b'), _mr('3', False))
        + _mr(' + ', False) + _msub(_mr('b'), _mr('1', False))
        + _mr(' + ', False) + _msub(_mr('b'), _mr('0', False))
    ),
    'eq_centerness': (
        _mr('S') + _mdel(_mr('x') + _mr(', ', False) + _mr('y'))
        + _mr(' = ', False)
        + _mrad(
            _mr('C') + _mdel(_mr('x') + _mr(', ', False) + _mr('y'))
            + _mr(' · ', False)
            + _mr('M') + _mdel(_mr('x') + _mr(', ', False) + _mr('y'))
        )
    ),
    'eq_exp_scale': (
        _mr('d') + _mr(' = ', False)
        + _mr('exp', False) + _mdel(_mr('clamp', False) + _mdel(_mr('p')))
        + _mr(' · ', False) + _mr('s')
    ),
    'eq_amft_r': (
        _mr('R') + _mdel(_mr('t')) + _mr(' = ', False)
        + _msub(_mr('w'), _mr('1', False)) + _msub(_mr('S'), _mr('1', False)) + _mdel(_mr('t'))
        + _mr(' + ', False)
        + _msub(_mr('w'), _mr('2', False)) + _msub(_mr('S'), _mr('2', False)) + _mdel(_mr('t'))
        + _mr(' + ', False)
        + _msub(_mr('w'), _mr('3', False)) + _msub(_mr('S'), _mr('3', False)) + _mdel(_mr('t'))
    ),
    'eq_amft_tau': (
        _mr('τ') + _mdel(_mr('t')) + _mr(' = ', False)
        + _mr('clip', False)
        + _mdel(
            _msub(_mr('τ'), _mr('0', False)) + _mr(' − ', False) + _mr('α') + _mr(' · ', False)
            + _mr('σ') + _mdel(_mr('t')) + _mr(', ', False)
            + _msub(_mr('τ'), _mr('1', False)) + _mr(', ', False)
            + _msub(_mr('τ'), _mr('2', False))
        )
    ),
    'eq_kf_err': (
        _msub(_mr('e'), _mr('x')) + _mr(' = ', False)
        + _mdel(_msub(_macc(_mr('p')), _mr('x')) + _mr(' + ', False) + _mr('N') + _mr(' · ', False) + _msub(_macc(_mr('v')), _mr('x')))
        + _mr(' − ', False) + _mfrac(_mr('W'), _mr('2', False))
        + _mr(' ,   ', False)
        + _msub(_mr('e'), _mr('y')) + _mr(' = ', False)
        + _mdel(_msub(_macc(_mr('p')), _mr('y')) + _mr(' + ', False) + _mr('N') + _mr(' · ', False) + _msub(_macc(_mr('v')), _mr('y')))
        + _mr(' − ', False) + _mfrac(_mr('H'), _mr('2', False))
    ),
    'eq_pid_u': (
        _mr('u') + _mr(' = ', False)
        + _mr('clip', False)
        + _mdel(
            _msub(_mr('K'), _mr('f')) + _mr(' · ', False) + _macc(_mr('v'))
            + _mr(' + ', False) + _msub(_mr('K'), _mr('p')) + _mr(' · ', False) + _msup(_mr('e'), _mr('′', False))
            + _mr(' + ', False) + _mr('I') + _mr(' + ', False) + _mr('D')
            + _mr(', ', False) + _mr('−', False) + _msub(_mr('u'), _mr('m'))
            + _mr(', ', False) + _msub(_mr('u'), _mr('m'))
        )
    ),
}


# ============================================================
# Standard Academic Three-Line Table (标准三线表)
# ============================================================
def set_cell_borders(cell, top=None, bottom=None, left='none', right='none'):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.find(qn('w:tcBorders'))
    if tcBorders is None:
        tcBorders = OxmlElement('w:tcBorders')
        tcPr.append(tcBorders)
    for edge, spec in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        if spec is None:
            continue
        el = tcBorders.find(qn(f'w:{edge}'))
        if el is None:
            el = OxmlElement(f'w:{edge}')
            tcBorders.append(el)
        if spec == 'none':
            el.set(qn('w:val'), 'none')
            el.set(qn('w:sz'), '0')
            el.set(qn('w:space'), '0')
            el.set(qn('w:color'), 'auto')
        else:
            sz = str(spec)  # eighths of a point: 12 = 1.5pt, 6 = 0.75pt
            el.set(qn('w:val'), 'single')
            el.set(qn('w:sz'), sz)
            el.set(qn('w:space'), '0')
            el.set(qn('w:color'), '000000')


def set_cell_margins(cell, top=55, bottom=55, left=70, right=70):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = tcPr.find(qn('w:tcMar'))
    if tcMar is None:
        tcMar = OxmlElement('w:tcMar')
        tcPr.append(tcMar)
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        el = tcMar.find(qn(f'w:{m}'))
        if el is None:
            el = OxmlElement(f'w:{m}')
            tcMar.append(el)
        el.set(qn('w:w'), str(val))
        el.set(qn('w:type'), 'dxa')


def add_three_line_table(parent_cell, caption, headers, rows_data, col_widths_cm, font_pt=9.5, bold_last_row=False, page_break_before=False):
    # Caption above table
    p_cap = parent_cell.add_paragraph()
    set_para_format(p_cap, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=16,
                    space_before_pt=(28 if page_break_before else 6), space_after_pt=3, keep_with_next=True)
    r = p_cap.add_run(caption)
    set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=10.5, bold=True)

    tbl = parent_cell.add_table(rows=1 + len(rows_data), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Clear outer table borders completely; manage via cell borders for crisp 3-line look
    tblPr = tbl._tbl.tblPr
    tblBorders = tblPr.find(qn('w:tblBorders'))
    if tblBorders is not None:
        tblPr.remove(tblBorders)
    tblBorders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '</w:tblBorders>'
    )
    tblPr.append(tblBorders)

    # Header row
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement('w:tblHeader'))
    trPr.append(OxmlElement('w:cantSplit'))
    for ci, htext in enumerate(headers):
        c = hdr_row.cells[ci]
        c.width = Cm(col_widths_cm[ci])
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_borders(c, top=12, bottom=6, left='none', right='none')
        set_cell_margins(c, top=60, bottom=60, left=55, right=55)
        p = c.paragraphs[0]
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=13, space_before_pt=0, space_after_pt=0)
        run = p.add_run(htext)
        set_run_font(run, cn_font='宋体', en_font='Times New Roman', size_pt=font_pt, bold=True)

    # Also set keep_with_next on header row cells so header + body stay glued
    for c in hdr_row.cells:
        c.paragraphs[0].paragraph_format.keep_with_next = True

    # Data rows
    for ri, rvals in enumerate(rows_data):
        row = tbl.rows[1 + ri]
        r_trPr = row._tr.get_or_add_trPr()
        r_trPr.append(OxmlElement('w:cantSplit'))
        is_last = (ri == len(rows_data) - 1)
        is_bold = bold_last_row and is_last
        for ci, val in enumerate(rvals):
            c = row.cells[ci]
            c.width = Cm(col_widths_cm[ci])
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_borders(c, top='none', bottom=(12 if is_last else 'none'), left='none', right='none')
            set_cell_margins(c, top=48, bottom=48, left=55, right=55)
            p = c.paragraphs[0]
            align = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
            # Keep compact 7-row three-line tables together on one page (no orphan last row!)
            set_para_format(p, align=align, first_indent_pt=0, line_spacing_pt=13, space_before_pt=0, space_after_pt=0,
                            keep_with_next=(not is_last))
            run = p.add_run(val)
            set_run_font(run, cn_font='宋体', en_font='Times New Roman', size_pt=font_pt, bold=is_bold)

    # Spacer paragraph after nested table
    p_sp = parent_cell.add_paragraph()
    set_para_format(p_sp, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent_pt=0, line_spacing_pt=6, space_before_pt=0, space_after_pt=4)


def fill_cover(doc):
    # P00: 密级：公开
    p0 = doc.paragraphs[0]
    p0.text = ''
    r1 = p0.add_run('密级：')
    set_run_font(r1, cn_font='黑体', en_font='Times New Roman', size_pt=14)
    r2 = p0.add_run('   公开   ')
    set_run_font(r2, cn_font='仿宋', en_font='Times New Roman', size_pt=14, underline=True)

    # P06: 硕士/博士/硕博连读（直博） -> 硕士
    p6 = doc.paragraphs[6]
    p6.text = ''
    r6 = p6.add_run('硕士')
    set_run_font(r6, cn_font='黑体', en_font='Times New Roman', size_pt=28, bold=True)

    # Table 0: Cover fields (三号仿宋 = 16 pt 仿宋 underlined)
    t0 = doc.tables[0]

    # Title spans cleanly on 1–2 lines in 三号仿宋; compact spacing so cover fits 100% on Page 1
    def set_cover_single(row_idx, label, value):
        cell = t0.rows[row_idx].cells[0]
        p = clear_cell(cell)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.line_spacing = Pt(22)
        pf.space_before = Pt(2)
        pf.space_after = Pt(2)
        r_lbl = p.add_run(label)
        set_run_font(r_lbl, cn_font='黑体', en_font='Times New Roman', size_pt=16)
        r_val = p.add_run(value)
        set_run_font(r_val, cn_font='仿宋', en_font='Times New Roman', size_pt=16, underline=True)

    def set_cover_pair(row_idx, l1, v1, l2, v2):
        cell = t0.rows[row_idx].cells[0]
        p = clear_cell(cell)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.line_spacing = Pt(22)
        pf.space_before = Pt(2)
        pf.space_after = Pt(2)
        r = p.add_run(l1); set_run_font(r, '黑体', 'Times New Roman', 16)
        r = p.add_run(v1); set_run_font(r, '仿宋', 'Times New Roman', 16, underline=True)
        r = p.add_run(' '); set_run_font(r, '黑体', 'Times New Roman', 16)
        r = p.add_run(l2); set_run_font(r, '黑体', 'Times New Roman', 16)
        r = p.add_run(v2); set_run_font(r, '仿宋', 'Times New Roman', 16, underline=True)

    # Remove fixed tall row heights on Table 0 so it sits compactly on Page 1
    for row in t0.rows:
        trPr = row._tr.get_or_add_trPr()
        trH = trPr.find(qn('w:trHeight'))
        if trH is not None:
            trPr.remove(trH)

    c0 = t0.rows[0].cells[0]
    p_t = clear_cell(c0)
    p_t.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_t.paragraph_format.line_spacing = Pt(22)
    p_t.paragraph_format.space_before = Pt(2)
    p_t.paragraph_format.space_after = Pt(2)
    r = p_t.add_run('论文题目：'); set_run_font(r, '黑体', 'Times New Roman', 16)
    r = p_t.add_run(' 基于轻量检测跟踪协同的反无人机云台跟踪系统研究 '); set_run_font(r, '仿宋', 'Times New Roman', 16, underline=True)

    set_cover_pair(1, '学    号：', '   （待填）   ', '姓名：', '    李行    ')
    set_cover_single(2, '学科专业：', '          光学工程          ')
    set_cover_single(3, '研究方向：', '      光电智能探测与感知技术      ')
    set_cover_pair(4, '指导教师：', '   （待填）   ', '职称：', '  （待填）  ')
    set_cover_single(5, '学    院：', '        前沿交叉学科学院        ')

    c6 = t0.rows[6].cells[0]
    p_d = clear_cell(c6)
    p_d.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_d.paragraph_format.line_spacing = Pt(22)
    p_d.paragraph_format.space_before = Pt(2)
    p_d.paragraph_format.space_after = Pt(2)
    for txt, fnt, ul in [
        ('开题时间：', '黑体', False),
        ('  2026  ', '仿宋', True),
        ('年', '黑体', False),
        ('  12  ', '仿宋', True),
        ('月', '黑体', False),
        (' （待填） ', '仿宋', True),
        ('日', '黑体', False),
    ]:
        r = p_d.add_run(txt); set_run_font(r, fnt, 'Times New Roman', 16, underline=ul)

    # Slightly tighten blank spacer paragraphs between title/table/footer on Page 1 so footer never overflows to Page 2
    for idx in [8, 9, 10, 11]:
        if idx < len(doc.paragraphs) and not doc.paragraphs[idx].text.strip():
            doc.paragraphs[idx].paragraph_format.line_spacing = Pt(12)
            doc.paragraphs[idx].paragraph_format.space_before = Pt(0)
            doc.paragraphs[idx].paragraph_format.space_after = Pt(0)


def parse_md_blocks(md_text):
    """Yield (kind, text) blocks from clean markdown."""
    blocks = []
    for raw in md_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('# '):
            blocks.append(('h1', line[2:].strip().strip('*')))
        elif line.startswith('## '):
            blocks.append(('h2', line[3:].strip().strip('*')))
        elif line.startswith('### '):
            blocks.append(('h3', line[4:].strip().strip('*')))
        elif line.startswith('#### '):
            blocks.append(('h4', line[5:].strip().strip('*')))
        else:
            blocks.append(('p', line))
    return blocks


def populate_sections_1_and_2(doc):
    with open(os.path.join(DRAFT_DIR, '01_立论依据与文献综述_精修.md'), encoding='utf-8') as f:
        md12 = f.read()

    sec1_md, sec2_md = md12.split('# 二、文献综述')

    # --- Table 1: 一、学位论文选题的立论依据 ---
    t1 = doc.tables[1]
    c_src = t1.rows[0].cells[0]
    c_body = t1.rows[1].cells[0]

    # Parse sec1 blocks into 1. 课题来源 vs 2. 选题依据 & 3. 研究意义
    blocks1 = parse_md_blocks(sec1_md)
    p_src_first = clear_cell(c_src)
    p_body_first = clear_cell(c_body)
    in_source = False
    body_used_first = False
    src_used_first = False

    for kind, txt in blocks1:
        if kind == 'h1':
            continue
        if kind == 'h2' and txt.startswith('1.'):
            in_source = True
            add_heading_para(c_src, txt, level=2, first_para=p_src_first if not src_used_first else None)
            src_used_first = True
            continue
        if kind == 'h2' and (txt.startswith('2.') or txt.startswith('3.')):
            in_source = False
            add_heading_para(c_body, txt, level=2, first_para=p_body_first if not body_used_first else None)
            body_used_first = True
            continue
        if in_source:
            add_body_para(c_src, txt, first_para=p_src_first if not src_used_first else None)
            src_used_first = True
        else:
            add_body_para(c_body, txt, first_para=p_body_first if not body_used_first else None)
            body_used_first = True

    # --- Table 2: 二、文献综述 ---
    t2 = doc.tables[2]
    c2 = t2.rows[0].cells[0]
    p2_first = clear_cell(c2)
    used_first = False
    for kind, txt in parse_md_blocks(sec2_md):
        if kind == 'h2':
            add_heading_para(c2, txt, level=2, first_para=p2_first if not used_first else None)
        elif kind == 'h3':
            add_heading_para(c2, txt, level=3, first_para=p2_first if not used_first else None)
        else:
            add_body_para(c2, txt, first_para=p2_first if not used_first else None)
        used_first = True


def populate_section_3(doc):
    with open(os.path.join(DRAFT_DIR, '02_研究内容_核验定稿.md'), encoding='utf-8') as f:
        md3 = f.read().replace(r'\*', '*')

    # Split Section 3 cleanly matching the ENTIRE heading lines!
    m1 = re.search(r'^## \*\*1\. .*$', md3, re.M)
    m2 = re.search(r'^## \*\*2\. .*$', md3, re.M)
    m3 = re.search(r'^## \*\*3\. .*$', md3, re.M)
    m4 = re.search(r'^## \*\*4\. .*$', md3, re.M)
    part1 = md3[m1.end():m2.start()].strip()
    part2 = md3[m2.end():m3.start()].strip()
    part3 = md3[m3.end():m4.start()].strip()
    part4 = md3[m4.end():].strip()

    t3 = doc.tables[3]

    # Row 0: 1.研究目标
    c0 = t3.rows[0].cells[0]
    p0 = clear_cell(c0)
    add_heading_para(c0, '1. 研究目标', level=2, first_para=p0)
    for ln in part1.splitlines():
        if ln.strip():
            add_body_para(c0, ln.strip())

    # Row 1: 2.主要研究内容、需要解决的关键理论问题或技术问题
    c1 = t3.rows[1].cells[0]
    p1 = clear_cell(c1)
    add_heading_para(c1, '2. 主要研究内容、需要解决的关键理论问题或技术问题', level=2, first_para=p1)
    for ln in part2.splitlines():
        s = ln.strip()
        if not s:
            continue
        if re.match(r'^[1-3]）', s):
            add_heading_para(c1, s, level=3)
        else:
            add_body_para(c1, s)

    # Row 2: 3.工作方案（研究方法、技术路线等）及可行性分析 (with OMML formulas, 10 Figures, 3 Three-line Tables!)
    c2 = t3.rows[2].cells[0]
    p2 = clear_cell(c2)
    add_heading_para(c2, '3. 工作方案（研究方法、技术路线等）及可行性分析', level=2, first_para=p2)

    FIG_MAP = {
        '图 1': ('fig01_overall_roadmap.png', '图 1  课题总体技术路线流程图', 14.3),
        '图 2': ('fig02_bisgp_yolo11_arch.png', '图 2  BiSGP-YOLO11 无人机目标检测网络整体结构图', 14.3),
        '图 3': ('fig03_bisgp_and_signed_head.png', '图 3  双向浅层特征融合（BiSGPFusion）与连续偏移回归头结构示意图', 14.3),
        '图 4': ('fig04_rep_lighttrack_arch.png', '图 4  轻量化单目标跟踪网络 Rep-LightTrack 结构图', 14.3),
        '图 5': ('fig05_amft_state_machine.png', '图 5  检测-跟踪四态协同状态机与分级重捕流程图', 14.3),
        '图 6': ('fig06_ptz_servo_control.png', '图 6  卡尔曼前馈与防抖限幅 PID 云台视觉伺服控制框图', 14.3),
        '图 7': ('fig07_rk3588_system_arch.png', '图 7  嵌入式反无人机云台跟踪系统架构与三核 NPU 调度图', 14.3),
        '图 8': ('fig08_small_target_diagnosis.png', '图 8  小目标亚网格定位瓶颈诊断与典型困难场景示意图', 14.3),
        '图 9': ('fig09_sot_pareto.png', '图 9  主流单目标跟踪算法精度-速度-参数量分布图（Pareto 图）', 13.8),
        '图 10': ('fig10_amft_and_hardware_link.png', '图 10  AMFT 遮挡状态评估时序响应与系统物理链路图', 14.3),
    }

    FORMULA_LINE_MAP = [
        ('F₂ =', 'eq_bisgp', '(3-1)'),
        ('L = L(CIoU)', 'eq_sbl1', '(3-2)'),
        ('W = W₃ +', 'eq_repvgg', '(3-3)'),
        ('S(x, y) =', 'eq_centerness', '(3-4)'),
        ('d = exp(clamp(p))', 'eq_exp_scale', '(3-5)'),
        ('R(t) = w₁', 'eq_amft_r', '(3-6)'),
        ('τ(t) = clip', 'eq_amft_tau', '(3-7)'),
        ('eₓ = (p̂ₓ', 'eq_kf_err', '(3-8)'),
        ('u = clip(Kᶠ', 'eq_pid_u', '(3-9)'),
    ]

    TABLE_DEFS = {
        '表 1': (
            '表 1  代表性无人机目标检测基线与 BiSGP-YOLO11n 实测结果（融合验证集，5,213 张）',
            ['模型', '参数量(M)', 'GFLOPs', 'mAP@50(%)', 'mAP@50-95(%)', '<8 px R50(%)', '空帧误报'],
            [3.05, 1.75, 1.55, 1.95, 2.20, 2.15, 1.65],
            True,
        ),
        '表 2': (
            '表 2  代表性单目标跟踪基线实测结果（DUT Anti-UAV 20 序列，24,804 帧）',
            ['跟踪算法', '参数量(M)', '成功率(AUC)', '归一化精度', '距离精度(DP@20)', '平均中心误差(px)', '跟丢率(%)'],
            [2.45, 1.70, 1.90, 1.85, 2.30, 2.30, 1.80],
            False,
        ),
        '表 3': (
            '表 3  零先验冷启动重捕策略离线消融结果（7 组序列，925 有效帧 + 64 缺失帧）',
            ['检测模型与重捕策略', '重捕AUC(%)', 'DP@20(%)', '漏检率(%)', '误锁(%)', '命中误差(px)', '缺失误报(%)'],
            [4.55, 1.55, 1.50, 1.45, 1.40, 1.80, 2.05],
            True,
        ),
    }

    lines = part3.splitlines()
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        i += 1
        if not s:
            continue

        # Headings
        if s.startswith('### '):
            add_heading_para(c2, s[4:].strip().strip('*'), level=3)
            continue
        if s.startswith('#### '):
            add_heading_para(c2, s[5:].strip().strip('*'), level=4)
            continue

        # Bold sub-section markers like **（1）...**
        if s.startswith('**') and s.endswith('**'):
            add_heading_para(c2, s.strip('*'), level=4)
            continue

        # Figure placeholder 【图 X：...】
        fig_m = re.match(r'^【(图\s*\d+)：', s)
        if fig_m:
            fkey = re.sub(r'\s+', ' ', fig_m.group(1))
            fn, cap, wcm = FIG_MAP[fkey]
            add_figure_block(c2, fn, cap, width_cm=wcm)
            continue

        # Table block starting with 表 1 / 表 2 / 表 3 ONLY when followed by a markdown table!
        tbl_m = re.match(r'^(表\s*[123])\s+', s)
        next_nonempty = ''
        for j in range(i, len(lines)):
            if lines[j].strip():
                next_nonempty = lines[j].strip()
                break
        if tbl_m and next_nonempty.startswith('|'):
            tkey = re.sub(r'\s+', ' ', tbl_m.group(1))
            cap, headers, widths, bold_last = TABLE_DEFS[tkey]
            rows_data = []
            while i < len(lines):
                tl = lines[i].strip()
                if not tl:
                    i += 1
                    if rows_data:
                        break
                    continue
                if tl.startswith('|'):
                    cells = [x.strip() for x in tl.strip('|').split('|')]
                    if not all(re.fullmatch(r':?-+:?', x) for x in cells):
                        rows_data.append(cells)
                    i += 1
                else:
                    break
            add_three_line_table(c2, cap, headers, rows_data[1:], widths, font_pt=9.0 if tkey == '表 3' else 9.5,
                                 bold_last_row=bold_last, page_break_before=(tkey == '表 3'))
            continue

        # Native OMML Formula line
        matched_eq = None
        for prefix, eq_key, eq_num in FORMULA_LINE_MAP:
            if s.startswith(prefix):
                matched_eq = (eq_key, eq_num)
                break
        if matched_eq:
            add_omml_equation(c2, OMML_FORMULAS[matched_eq[0]], eq_num=matched_eq[1])
            continue

        # Normal paragraph (bold numbered lead-in like "1）...：" if present)
        s_clean = s.replace('**', '')
        lead_m = re.match(r'^([1-4]）[^：]+：)', s_clean)
        if lead_m and len(lead_m.group(1)) <= 36:
            add_body_para(c2, s_clean, bold_prefix=lead_m.group(1))
        else:
            add_body_para(c2, s_clean)

    # Row 3: 4.预期创新点
    c3 = t3.rows[3].cells[0]
    p3 = clear_cell(c3)
    add_heading_para(c3, '4. 预期创新点', level=2, first_para=p3)
    for ln in part4.splitlines():
        s = ln.strip()
        if not s:
            continue
        lead_m = re.match(r'^(（[1-3]）[^：]+：)', s)
        if lead_m:
            add_body_para(c3, s, bold_prefix=lead_m.group(1))
        else:
            add_body_para(c3, s)


def populate_sections_4_and_5(doc):
    with open(os.path.join(DRAFT_DIR, '03_研究条件与工作计划_核验定稿.md'), encoding='utf-8') as f:
        md45 = f.read()
    sec4_md, sec5_md = md45.split('# **五、学位论文工作计划**')

    # --- Table 4: 四、研究条件 ---
    t4 = doc.tables[4]
    c4 = t4.rows[0].cells[0]
    p4_first = clear_cell(c4)
    # Keep official prompt line in light note or go straight to clean subheadings like senior proposal
    p4_first.alignment = WD_ALIGN_PARAGRAPH.LEFT
    set_para_format(p4_first, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent_pt=24, line_spacing_pt=20, space_after_pt=3)
    r_hint = p4_first.add_run('（开展研究应具备的条件及已具备的条件，可能遇到的困难与问题和解决措施。）')
    set_run_font(r_hint, cn_font='宋体', en_font='Times New Roman', size_pt=12)

    for ln in sec4_md.splitlines():
        s = ln.strip()
        if not s or '四、研究条件' in s:
            continue
        if s.startswith('# '):
            add_heading_para(c4, s[2:].strip().strip('*'), level=2)
        else:
            add_body_para(c4, s.replace('**', ''))

    # --- Table 5: 五、学位论文工作计划 ---
    t5 = doc.tables[5]
    # Parse markdown table rows from sec5_md
    plan_rows = []
    for ln in sec5_md.splitlines():
        s = ln.strip()
        if s.startswith('|'):
            cells = [x.strip() for x in s.strip('|').split('|')]
            if not all(re.fullmatch(r':?-+:?', x) for x in cells):
                plan_rows.append(cells)
    plan_data = plan_rows[1:]  # skip header

    # Resize Table 5 to exact 1 + len(plan_data) rows (remove extra empty template rows)
    while len(t5.rows) > 1 + len(plan_data):
        t5._tbl.remove(t5.rows[-1]._tr)
    while len(t5.rows) < 1 + len(plan_data):
        t5.add_row()

    # Format header row cleanly
    hdr_row = t5.rows[0]
    hdr_row._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for ci, htxt in enumerate(['起讫日期', '主要完成研究内容', '预期成果']):
        c = hdr_row.cells[ci]
        p = clear_cell(c)
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=16)
        r = p.add_run(htxt)
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=12, bold=True)

    # Sync Table 5 tblGrid + cell widths to exact 15.00 cm (8505 dxa) matching all other outer tables
    col_dxa = [1905, 4310, 2290]  # 1905 + 4310 + 2290 = 8505 dxa = 15.00 cm
    col_w = [Cm(3.36), Cm(7.60), Cm(4.04)]
    tblGrid = t5._tbl.tblGrid
    for gc, w_dxa in zip(tblGrid.findall(qn('w:gridCol')), col_dxa):
        gc.set(qn('w:w'), str(w_dxa))
    for ci, w_dxa in enumerate(col_dxa):
        tcW = hdr_row.cells[ci]._tc.get_or_add_tcPr().find(qn('w:tcW'))
        if tcW is not None:
            tcW.set(qn('w:w'), str(w_dxa))
            tcW.set(qn('w:type'), 'dxa')

    for ri, (dt, content, outcome) in enumerate(plan_data):
        row = t5.rows[1 + ri]
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for ci, w_dxa in enumerate(col_dxa):
            tcW = row.cells[ci]._tc.get_or_add_tcPr().find(qn('w:tcW'))
            if tcW is not None:
                tcW.set(qn('w:w'), str(w_dxa))
                tcW.set(qn('w:type'), 'dxa')
        # Col 0: date split nicely across 3 lines
        c0 = row.cells[0]
        c0.width = col_w[0]
        c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p0 = clear_cell(c0)
        parts = [x.strip() for x in dt.split('——')]
        set_para_format(p0, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=16)
        r = p0.add_run(f'{parts[0]}\n——\n{parts[1]}' if len(parts) == 2 else dt)
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=11)
        set_cell_margins(c0, top=80, bottom=80, left=70, right=70)

        # Col 1: research content
        c1 = row.cells[1]
        c1.width = col_w[1]
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p1 = clear_cell(c1)
        set_para_format(p1, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent_pt=0, line_spacing_pt=17)
        r = p1.add_run(content)
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=11)
        set_cell_margins(c1, top=80, bottom=80, left=90, right=90)

        # Col 2: expected outcomes
        c2 = row.cells[2]
        c2.width = col_w[2]
        c2.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p2 = clear_cell(c2)
        set_para_format(p2, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent_pt=0, line_spacing_pt=17)
        r = p2.add_run(outcome)
        set_run_font(r, cn_font='宋体', en_font='Times New Roman', size_pt=11)
        set_cell_margins(c2, top=80, bottom=80, left=90, right=90)


def populate_section_6_refs(doc):
    with open(os.path.join(DRAFT_DIR, '04_主要参考文献_GBT7714.md'), encoding='utf-8') as f:
        ref_md = f.read()

    refs = []
    for m in re.finditer(r'^\|\s*(\d+)\s*\|\s*(.+?)\s*\|$', ref_md, re.M):
        refs.append((m.group(1), m.group(2).strip()))

    t6 = doc.tables[6]
    # Header repeat
    t6.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))

    # Clone last template row XML until we have 1 + len(refs) rows (preserving exact borders & widths!)
    template_row_tr = copy.deepcopy(t6.rows[1]._tr)
    while len(t6.rows) > 1 + len(refs):
        t6._tbl.remove(t6.rows[-1]._tr)
    while len(t6.rows) < 1 + len(refs):
        t6._tbl.append(copy.deepcopy(template_row_tr))

    for ri, (num, entry) in enumerate(refs):
        row = t6.rows[1 + ri]
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn('w:cantSplit')) is None:
            trPr.append(OxmlElement('w:cantSplit'))
        # Remove fixed exact height if present so multi-line refs never get clipped!
        trH = trPr.find(qn('w:trHeight'))
        if trH is not None:
            trPr.remove(trH)

        c0, c1 = row.cells[0], row.cells[1]
        c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c0, top=40, bottom=40, left=40, right=40)
        set_cell_margins(c1, top=40, bottom=40, left=80, right=80)

        p0 = clear_cell(c0)
        set_para_format(p0, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent_pt=0, line_spacing_pt=15)
        r0 = p0.add_run(num)
        set_run_font(r0, cn_font='宋体', en_font='Times New Roman', size_pt=10.5)

        p1 = clear_cell(c1)
        set_para_format(p1, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent_pt=0, line_spacing_pt=15)
        r1 = p1.add_run(entry)
        set_run_font(r1, cn_font='宋体', en_font='Times New Roman', size_pt=10.5)

    print(f'Populated {len(refs)} GB/T 7714 references into Table 6.')


def fix_outer_container_pagination(doc):
    """Restore exact original .doc outer table left indent (tblInd = 108 dxa = 5.4 pt in Word compat mode)
    so every outer box border aligns flush with the page margins and header rule; strip fixed row heights
    and cantSplit on outer section tables (Tables 1-4) to prevent orphan headings."""
    for ti in [1, 2, 3, 4, 5, 6, 7]:
        tbl = doc.tables[ti]
        tblPr = tbl._tbl.tblPr
        tblInd = tblPr.find(qn('w:tblInd'))
        if tblInd is None:
            tblInd = OxmlElement('w:tblInd')
            tblPr.append(tblInd)
        tblInd.set(qn('w:w'), '108')
        tblInd.set(qn('w:type'), 'dxa')
        if ti in [1, 2, 3, 4]:
            for row in tbl.rows:
                trPr = row._tr.get_or_add_trPr()
                for tag in ('w:trHeight', 'w:cantSplit'):
                    el = trPr.find(qn(tag))
                    if el is not None:
                        trPr.remove(el)
    # Keep section headings glued only where needed; start Section 6 cleanly on a new page
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith('六、主要参考文献'):
            p.paragraph_format.page_break_before = True
        elif any(t.startswith(pfx) for pfx in ['一、', '二、', '三、', '四、', '五、', '七、']):
            p.paragraph_format.keep_with_next = True
        elif not t:
            # Never leave keep_with_next / page_break_before marks on empty spacer paragraphs!
            p.paragraph_format.keep_with_next = False
            p.paragraph_format.keep_together = False
            p.paragraph_format.page_break_before = False


def main():
    doc = docx.Document(TEMPLATE_DOCX)
    fill_cover(doc)
    populate_sections_1_and_2(doc)
    populate_section_3(doc)
    populate_sections_4_and_5(doc)
    populate_section_6_refs(doc)
    fix_outer_container_pagination(doc)
    # Table 7 (七、指导教师评语) intentionally left untouched!
    doc.save(OUTPUT_DOCX)
    print(f'SUCCESS: Built {OUTPUT_DOCX} ({os.path.getsize(OUTPUT_DOCX):,} bytes)')


if __name__ == '__main__':
    main()
