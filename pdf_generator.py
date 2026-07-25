import os
import io
import qrcode
from num2words import num2words
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

def get_qr_flowable(data, size=2*cm):
    """Generates an in-memory QR code flowable for ReportLab."""
    qr = qrcode.QRCode(version=1, box_size=5, border=1)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_byte_arr.seek(0)
    return Image(img_byte_arr, width=size, height=size)

def generer_facture_pdf(payment, school, path_to_save):
    """Generates the official Ivorian administrative receipt PDF for a school fee payment."""
    student = payment.student
    active_year = payment.school_year

    # Setup document
    # A4 dimensions: 595.27 x 841.89 points
    doc = SimpleDocTemplate(
        path_to_save,
        pagesize=A4,
        rightMargin=1.2*cm,
        leftMargin=1.2*cm,
        topMargin=1.2*cm,
        bottomMargin=1.2*cm
    )

    story = []

    # Get sample stylesheet and extend/customise
    styles = getSampleStyleSheet()

    # Hex Colors
    primary_color = colors.HexColor('#1C2635')      # Dark Navy Blue
    accent_color = colors.HexColor(school.color_accent or '#1B8A4B') # School Accent (Default institutionnel green)
    text_dark = colors.HexColor('#2B2F38')         # Dark grey
    light_bg = colors.HexColor('#F4F6F8')          # Very light grey
    border_color = colors.HexColor('#E7E9EC')      # Clean thin borders

    # Custom styles
    style_inst_left = ParagraphStyle(
        'InstLeft',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7,
        leading=9,
        textColor=primary_color,
        alignment=1 # Centered
    )

    style_inst_sub = ParagraphStyle(
        'InstSub',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=6.5,
        leading=8.5,
        textColor=primary_color,
        alignment=1 # Centered
    )

    style_inst_right = ParagraphStyle(
        'InstRight',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=primary_color,
        alignment=1 # Centered
    )

    style_title_band = ParagraphStyle(
        'TitleBand',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=15,
        textColor=colors.white,
        alignment=1 # Centered
    )

    style_section_title = ParagraphStyle(
        'SectionTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=primary_color
    )

    style_body_bold = ParagraphStyle(
        'BodyBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=11,
        textColor=text_dark
    )

    style_body = ParagraphStyle(
        'BodyNormal',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=text_dark
    )

    style_table_header = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=colors.white
    )

    style_table_cell = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.5,
        leading=10,
        textColor=text_dark
    )

    style_table_cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=10,
        textColor=primary_color
    )

    # ----------------------------------------------------
    # BLOC 1 — En-tête institutionnel (fixe, 2 colonnes)
    # ----------------------------------------------------

    # Left column: MINISTÈRE DE L'ÉDUCATION NATIONALE ET DE L'ALPHABÉTISATION
    left_elements = [
        Paragraph("MINISTÈRE DE L'ÉDUCATION NATIONALE<br/>ET DE L'ALPHABÉTISATION", style_inst_left),
        Spacer(1, 4),
        HRFlowable(width="70%", thickness=0.5, color=primary_color, spaceAfter=4, spaceBefore=2),
        Paragraph("DIRECTION DES ÉTUDES, DES STRATÉGIES,<br/>DE LA PLANIFICATION ET DES STATISTIQUES", style_inst_sub)
    ]

    # Try loading school logo if exists, else show school name as emblem
    logo_path = None
    if school.logo_filename:
        potential_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads', school.logo_filename)
        if os.path.exists(potential_path):
            logo_path = potential_path

    if logo_path:
        try:
            school_logo_img = Image(logo_path, width=2.0*cm, height=2.0*cm, kind='proportional')
            left_elements.append(Spacer(1, 5))
            left_elements.append(school_logo_img)
        except Exception:
            left_elements.append(Spacer(1, 5))
            left_elements.append(Paragraph(f"<b>{school.nom}</b>", style_inst_left))
    else:
        left_elements.append(Spacer(1, 5))
        left_elements.append(Paragraph(f"<b>{school.nom}</b>", style_inst_left))

    # Right column: RÉPUBLIQUE DE CÔTE D'IVOIRE
    right_elements = [
        Paragraph("RÉPUBLIQUE DE CÔTE D'IVOIRE", style_inst_right),
        Paragraph("<i>Union - Discipline - Travail</i>", style_inst_sub),
        Spacer(1, 10)
    ]

    # Draw armoiries placeholder elegantly in text or vector if no png is present
    armoiries_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'images', 'armoiries-ci.png')
    if os.path.exists(armoiries_path):
        try:
            right_elements.append(Image(armoiries_path, width=1.5*cm, height=1.5*cm, kind='proportional'))
        except Exception:
            right_elements.append(Paragraph("<b>[Armoiries Nationales]</b>", style_inst_sub))
    else:
        # Elegant vector text placeholder for Côte d'Ivoire crest
        right_elements.append(Paragraph("<b>ARMOIRIES DE LA RÉPUBLIQUE</b>", style_inst_sub))

    header_table = Table([[left_elements, right_elements]], colWidths=[9.5*cm, 9.1*cm])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))

    story.append(header_table)
    story.append(Spacer(1, 12))

    # ----------------------------------------------------
    # BLOC 2 — Bandeau titre coloré
    # ----------------------------------------------------
    title_band_table = Table([[Paragraph("REÇU DE PAIEMENT DE SCOLARITÉ", style_title_band)]], colWidths=[18.6*cm])
    title_band_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), accent_color),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))

    story.append(title_band_table)
    story.append(Spacer(1, 10))

    # ----------------------------------------------------
    # BLOC 3 — Identification (Année, QR de vérification, N° Reçu, Matricule)
    # ----------------------------------------------------
    verification_url = f"https://scolarzen.com/verify-receipt/{payment.receipt_number}"
    qr_flowable = get_qr_flowable(verification_url, size=2.2*cm)

    id_details_left = [
        Paragraph(f"<b>N° REÇU :</b> {payment.receipt_number}", style_body_bold),
        Spacer(1, 4),
        Paragraph(f"<b>ANNÉE SCOLAIRE :</b> {active_year.label}", style_body_bold),
        Spacer(1, 4),
        Paragraph(f"<b>MATRICULE :</b> <font size=11 color='{school.color_accent}'><b>{student.matricule}</b></font>", style_body_bold)
    ]

    id_table = Table([[qr_flowable, id_details_left]], colWidths=[3.2*cm, 15.4*cm])
    id_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))

    story.append(id_table)
    story.append(Spacer(1, 10))

    # ----------------------------------------------------
    # BLOC 4 & 5 — Informations Élève et Établissement
    # ----------------------------------------------------
    student_info_cells = [
        [Paragraph("<b>Nom & Prénoms :</b>", style_body), Paragraph(f"<b>{student.nom} {student.prenom}</b>", style_body_bold)],
        [Paragraph("<b>Date / Lieu Naiss :</b>", style_body), Paragraph(f"{student.date_naissance.strftime('%d/%m/%Y')} à {student.lieu_naissance or '-'}", style_body)],
        [Paragraph("<b>Genre / Statut :</b>", style_body), Paragraph(f"{student.sexe} | {student.statut}(e) de l'État", style_body)],
        [Paragraph("<b>Classe / Niveau :</b>", style_body), Paragraph(f"{student.classe.name} ({student.level.name})", style_body_bold)],
    ]
    student_table = Table(student_info_cells, colWidths=[3.2*cm, 6.0*cm])
    student_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
    ]))

    school_info_cells = [
        [Paragraph("<b>Établissement :</b>", style_body), Paragraph(f"<b>{school.nom}</b>", style_body_bold)],
        [Paragraph("<b>Code École :</b>", style_body), Paragraph(school.code_etablissement or '-', style_body)],
        [Paragraph("<b>Zone DRENA :</b>", style_body), Paragraph(school.drena_zone or '-', style_body)],
        [Paragraph("<b>Contact :</b>", style_body), Paragraph(school.contact_telephone or '-', style_body)],
    ]
    school_table = Table(school_info_cells, colWidths=[2.8*cm, 6.1*cm])
    school_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
    ]))

    info_container_table = Table([[student_table, school_table]], colWidths=[9.3*cm, 9.3*cm])
    info_container_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BACKGROUND', (0,0), (-1,-1), light_bg),
        ('BOX', (0,0), (-1,-1), 1, border_color),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))

    story.append(info_container_table)
    story.append(Spacer(1, 12))

    # ----------------------------------------------------
    # BLOC 6 — Détails du paiement
    # ----------------------------------------------------
    # Get amount in letters in French
    try:
        amount_letters = num2words(int(payment.amount), lang='fr').upper() + " FRANCS CFA"
    except Exception:
        amount_letters = f"{payment.amount} FRANCS CFA"

    total_due = student.get_total_due(active_year)
    total_paid_so_far = student.get_total_paid(active_year)
    remaining_due = student.get_remaining_due(active_year)

    payment_details_cells = [
        [Paragraph("SCOLARITÉ DU APPLICABLE", style_body), Paragraph(f"<b>{total_due:,.2f} CFA</b>".replace(",", " "), style_body_bold)],
        [Paragraph("MONTANT DE CE VERSEMENT", style_body), Paragraph(f"<font color='{school.color_accent}'><b>{payment.amount:,.2f} CFA</b></font>".replace(",", " "), style_body_bold)],
        [Paragraph("MONTANT EN LETTRES", style_body), Paragraph(f"<i>{amount_letters}</i>", style_body_bold)],
        [Paragraph("MODE DE RÈGLEMENT", style_body), Paragraph(f"{payment.payment_mode} {('(' + payment.transaction_reference + ')') if payment.transaction_reference else ''}", style_body)],
        [Paragraph("DATE & HEURE ENCAISSEMENT", style_body), Paragraph(payment.payment_date.strftime('%d/%m/%Y à %H:%M'), style_body)],
        [Paragraph("TOTAL CUMULÉ VERSÉ À CE JOUR", style_body), Paragraph(f"<b>{total_paid_so_far:,.2f} CFA</b>".replace(",", " "), style_body_bold)],
        [Paragraph("RESTE À RECOUVRER À CE JOUR", style_body), Paragraph(f"<b>{remaining_due:,.2f} CFA</b>".replace(",", " "), style_body_bold)],
    ]

    payment_details_table = Table(payment_details_cells, colWidths=[6.0*cm, 12.6*cm])
    payment_details_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))

    story.append(Paragraph("<b>RÉCAPITULATIF DE LA TRANSACTION</b>", style_section_title))
    story.append(Spacer(1, 4))
    story.append(payment_details_table)
    story.append(Spacer(1, 12))

    # ----------------------------------------------------
    # BLOC 7 — Historique des paiements
    # ----------------------------------------------------
    history_headers = [
        Paragraph("Date", style_table_header),
        Paragraph("Référence Reçu", style_table_header),
        Paragraph("Montant", style_table_header),
        Paragraph("Mode", style_table_header),
        Paragraph("Reste à devoir", style_table_header),
    ]

    history_rows = [history_headers]
    running_total_paid = 0.0
    all_payments = sorted(student.payments, key=lambda p: p.payment_date)

    for pay in all_payments:
        running_total_paid += pay.amount
        rem_at_step = max(0.0, total_due - running_total_paid)

        history_rows.append([
            Paragraph(pay.payment_date.strftime('%d/%m/%Y'), style_table_cell),
            Paragraph(pay.receipt_number, style_table_cell),
            Paragraph(f"{pay.amount:,.0f} CFA".replace(",", " "), style_table_cell_bold),
            Paragraph(pay.payment_mode, style_table_cell),
            Paragraph(f"{rem_at_step:,.0f} CFA".replace(",", " "), style_table_cell),
        ])

    history_table = Table(history_rows, colWidths=[2.5*cm, 6.1*cm, 3.5*cm, 3.0*cm, 3.5*cm])
    history_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), primary_color),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, light_bg]),
    ]))

    story.append(Paragraph("<b>HISTORIQUE DES VERSEMENTS DE L'ANNÉE SCOLAIRE</b>", style_section_title))
    story.append(Spacer(1, 4))
    story.append(history_table)
    story.append(Spacer(1, 15))

    # ----------------------------------------------------
    # BLOC 8 — Pied de page & Signatures (Keep Together)
    # ----------------------------------------------------
    footer_elements = []

    sign_label_style = ParagraphStyle(
        'SignLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=primary_color,
        alignment=1 # Centered
    )

    signature_box_cells = [
        [Paragraph("<b>CACHET DE L'ÉCOLE</b>", sign_label_style), Paragraph("<b>LE CAISSIER / COMPTABLE</b>", sign_label_style)],
        [Spacer(1, 45), Spacer(1, 45)] # Empty spaces for signature/stamp
    ]
    signature_table = Table(signature_box_cells, colWidths=[9.3*cm, 9.3*cm])
    signature_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, border_color),
        ('INNERGRID', (0,0), (-1,-1), 0.5, border_color),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 6),
    ]))

    footer_elements.append(signature_table)
    footer_elements.append(Spacer(1, 10))

    # Legal notices
    style_legal = ParagraphStyle(
        'LegalText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=6.5,
        leading=8,
        textColor=colors.HexColor('#64748B'),
        alignment=1 # Centered
    )
    footer_elements.append(Paragraph("<i>Reçu strictement individuel. Toute tentative de reproduction frauduleuse est passible de poursuites.</i>", style_legal))
    footer_elements.append(Paragraph(f"© {school.nom} - Année Scolaire {active_year.label} | Propulsé par ScolarZen", style_legal))

    story.append(KeepTogether(footer_elements))

    # Build PDF Document
    doc.build(story)
