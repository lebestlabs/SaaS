import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

def generer_facture_pdf(facture, config, path_to_save):
    # Setup document
    # A4: 595.27 x 841.89 points
    doc = SimpleDocTemplate(
        path_to_save,
        pagesize=A4,
        rightMargin=1.5*cm,
        leftMargin=1.5*cm,
        topMargin=1.5*cm,
        bottomMargin=1.5*cm
    )

    story = []

    # Configuration des styles
    styles = getSampleStyleSheet()

    # Custom colors
    primary_color = colors.HexColor('#1e293b')   # Dark Navy
    secondary_color = colors.HexColor('#4f46e5') # Indigo
    text_color = colors.HexColor('#334155')      # Slate text
    light_bg = colors.HexColor('#f8fafc')        # Very light slate/grey
    border_color = colors.HexColor('#cbd5e1')    # Grey border

    # Custom Paragraph Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=secondary_color,
        spaceAfter=15
    )

    company_style = ParagraphStyle(
        'CompanyDetails',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=primary_color
    )

    normal_style = ParagraphStyle(
        'NormalText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=text_color
    )

    bold_style = ParagraphStyle(
        'BoldText',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=primary_color
    )

    client_header_style = ParagraphStyle(
        'ClientHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=14,
        textColor=secondary_color
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        textColor=colors.white
    )

    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        textColor=text_color
    )

    table_cell_bold_style = ParagraphStyle(
        'TableCellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=primary_color
    )

    total_label_style = ParagraphStyle(
        'TotalLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=primary_color,
        alignment=2 # Right
    )

    total_val_style = ParagraphStyle(
        'TotalVal',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=secondary_color,
        alignment=2 # Right
    )

    # 1. EN-TÊTE : Logo et Infos Émetteur (votre entreprise)
    header_data = []

    logo_path = None
    if config.logo_filename:
        # Resolve full path of the uploaded logo
        potential_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads', config.logo_filename)
        if os.path.exists(potential_path):
            logo_path = potential_path

    # Bloc de gauche (Logo ou nom de l'entreprise)
    if logo_path:
        try:
            # Let's scaling logo nicely keeping aspect ratio
            logo_img = Image(logo_path, width=2.5*cm, height=2.5*cm, kind='proportional')
            left_flowables = [logo_img]
        except Exception:
            left_flowables = [Paragraph(f"<b>{config.nom}</b>", title_style)]
    else:
        left_flowables = [Paragraph(f"<b>{config.nom}</b>", title_style)]

    # Bloc de droite (Adresse, Siret de l'entreprise)
    emitter_info = [
        Paragraph(f"<b>{config.nom}</b>", company_style),
        Spacer(1, 4)
    ]
    if config.adresse:
        emitter_info.append(Paragraph(config.adresse.replace("\n", "<br/>"), normal_style))
    if config.telephone:
        emitter_info.append(Paragraph(f"Tél: {config.telephone}", normal_style))
    if config.email:
        emitter_info.append(Paragraph(f"Email: {config.email}", normal_style))
    if config.siret:
        emitter_info.append(Paragraph(f"SIRET: {config.siret}", normal_style))
    if config.tva_intracom:
        emitter_info.append(Paragraph(f"N° TVA Intracom: {config.tva_intracom}", normal_style))

    header_table_data = [[left_flowables, emitter_info]]
    header_table = Table(header_table_data, colWidths=[8*cm, 10*cm])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))

    story.append(header_table)
    story.append(Spacer(1, 1.5*cm))

    # 2. BLOC DEUXIÈME SECTION : Info Facture & Client
    # Titre dynamique selon statut
    doc_title = "FACTURE"
    if facture.statut == "Payée":
        doc_title = "FACTURE ACQUITTÉE / REÇU"

    doc_num = facture.numero
    doc_date = facture.date_creation.strftime("%d/%m/%Y")
    doc_due = facture.date_echeance.strftime("%d/%m/%Y") if facture.date_echeance else "À réception"

    # Bloc gauche : Informations de la facture
    facture_details_flowable = [
        Paragraph(doc_title, title_style),
        Paragraph(f"<b>N° de document :</b> {doc_num}", normal_style),
        Paragraph(f"<b>Date d'émission :</b> {doc_date}", normal_style),
        Paragraph(f"<b>Date d'échéance :</b> {doc_due}", normal_style),
    ]
    if facture.statut == "Payée":
        facture_details_flowable.append(Paragraph("<b>Statut :</b> PAYÉ / ACQUITTÉ", bold_style))

    # Bloc droit : Informations client
    client = facture.client
    client_details_flowable = [
        Paragraph("<b>ADRESSÉ À :</b>", client_header_style),
        Spacer(1, 5),
        Paragraph(f"<b>{client.nom}</b>", company_style),
    ]
    if client.adresse:
        client_details_flowable.append(Paragraph(client.adresse.replace("\n", "<br/>"), normal_style))
    if client.email or client.telephone:
        contact_line = []
        if client.email: contact_line.append(client.email)
        if client.telephone: contact_line.append(client.telephone)
        client_details_flowable.append(Paragraph(" / ".join(contact_line), normal_style))
    if client.siret:
        client_details_flowable.append(Paragraph(f"SIRET: {client.siret}", normal_style))
    if client.tva_intracom:
        client_details_flowable.append(Paragraph(f"N° TVA Intracom: {client.tva_intracom}", normal_style))

    mid_table_data = [[facture_details_flowable, client_details_flowable]]
    mid_table = Table(mid_table_data, colWidths=[9*cm, 9*cm])
    mid_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('BACKGROUND', (1,0), (1,0), light_bg),
        ('BOX', (1,0), (1,0), 1, border_color),
        ('INNERGRID', (1,0), (1,0), 1, border_color),
        ('TOPPADDING', (1,0), (1,0), 10),
        ('BOTTOMPADDING', (1,0), (1,0), 10),
        ('LEFTPADDING', (1,0), (1,0), 12),
        ('RIGHTPADDING', (1,0), (1,0), 12),
    ]))

    story.append(mid_table)
    story.append(Spacer(1, 1.2*cm))

    # 3. TABLEAU DES ARTICLES / PRESTATIONS
    # En-tête : Désignation, Prix Unitaire HT, Qté, Remise %, TVA %, Total HT
    table_content = [[
        Paragraph("Désignation / Description", table_header_style),
        Paragraph("P.U. HT (€)", table_header_style),
        Paragraph("Qté", table_header_style),
        Paragraph("Remise", table_header_style),
        Paragraph("TVA", table_header_style),
        Paragraph("Total HT (€)", table_header_style),
    ]]

    for ligne in facture.lignes:
        nom_p = Paragraph(f"<b>{ligne.nom_article}</b>", table_cell_bold_style)
        pu_p = Paragraph(f"{ligne.prix_unitaire_ht:.2f}", table_cell_style)
        qte_p = Paragraph(f"{ligne.quantite}", table_cell_style)
        remise_p = Paragraph(f"{ligne.remise_percent:.1f} %" if ligne.remise_percent > 0 else "-", table_cell_style)
        tva_p = Paragraph(f"{ligne.taux_tva:.1f} %", table_cell_style)
        total_p = Paragraph(f"{ligne.total_ht_apres_remise:.2f}", table_cell_bold_style)

        table_content.append([nom_p, pu_p, qte_p, remise_p, tva_p, total_p])

    # Colonnes : Total de la page fait 18 cm de large disponible
    col_widths = [6.5*cm, 2.3*cm, 1.2*cm, 1.8*cm, 1.5*cm, 2.7*cm]

    articles_table = Table(table_content, colWidths=col_widths, repeatRows=1)
    articles_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), primary_color),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,0), 8),
        ('TOPPADDING', (0,0), (-1,0), 8),
        ('BOTTOMPADDING', (0,1), (-1,-1), 8),
        ('TOPPADDING', (0,1), (-1,-1), 8),
        ('ALIGN', (1,0), (-1,-1), 'RIGHT'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, light_bg]),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
    ]))

    story.append(articles_table)
    story.append(Spacer(1, 0.8*cm))

    # 4. BLOC DES TOTAUX ET TVA (Keep together to avoid bad page-breaks)
    totaux_flowables = []

    # On prépare la table de calcul de la TVA et les totaux
    totaux_table_rows = []

    # Total HT Brut
    totaux_table_rows.append([
        Paragraph("<b>Total HT brut</b>", total_label_style),
        Paragraph(f"{facture.total_ht_avant_remise:.2f} €", total_val_style)
    ])

    # Remise(s)
    if facture.total_remise > 0:
        totaux_table_rows.append([
            Paragraph("<b>Total des remises</b>", total_label_style),
            Paragraph(f"- {facture.total_remise:.2f} €", total_val_style)
        ])

    # Total HT Net
    totaux_table_rows.append([
        Paragraph("<b>Total HT net</b>", total_label_style),
        Paragraph(f"{facture.total_ht:.2f} €", total_val_style)
    ])

    # Détail de TVA par taux
    for taux, details in facture.detail_tva.items():
        totaux_table_rows.append([
            Paragraph(f"<i>TVA à {taux:.1f}% (sur {details['base_ht']:.2f} €)</i>", total_label_style),
            Paragraph(f"{details['montant_tva']:.2f} €", total_val_style)
        ])

    # Total TVA globale
    totaux_table_rows.append([
        Paragraph("<b>Total TVA</b>", total_label_style),
        Paragraph(f"{facture.total_tva:.2f} €", total_val_style)
    ])

    # TOTAL TTC (Grand total)
    grand_total_style_label = ParagraphStyle(
        'GrandTotalLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=14,
        textColor=primary_color,
        alignment=2
    )
    grand_total_style_val = ParagraphStyle(
        'GrandTotalVal',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=15,
        textColor=secondary_color,
        alignment=2
    )

    totaux_table_rows.append([
        Paragraph("<b>TOTAL TTC</b>", grand_total_style_label),
        Paragraph(f"<b>{facture.total_ttc:.2f} €</b>", grand_total_style_val)
    ])

    totaux_table = Table(totaux_table_rows, colWidths=[5.5*cm, 3.5*cm])
    totaux_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LINEBELOW', (0,-1), (-1,-1), 1.5, secondary_color),
        ('LINEABOVE', (0,-1), (-1,-1), 1, border_color),
    ]))

    # Organiser les totaux à droite, et un bloc de mentions légales à gauche
    mentions_legales = [
        Paragraph("<b>Conditions et modes de paiement :</b>", bold_style),
        Spacer(1, 4),
        Paragraph(config.conditions_paiement.replace("\n", "<br/>") if config.conditions_paiement else "Paiement à réception de facture.", normal_style),
    ]
    if facture.statut == "Payée":
        mentions_legales.append(Spacer(1, 10))
        mentions_legales.append(Paragraph("<b>Informations de paiement :</b> Facture entièrement réglée et acquittée. Merci de votre confiance.", bold_style))

    bloc_fin_table_data = [[mentions_legales, totaux_table]]
    bloc_fin_table = Table(bloc_fin_table_data, colWidths=[8.5*cm, 9.5*cm])
    bloc_fin_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))

    totaux_flowables.append(bloc_fin_table)

    story.append(KeepTogether(totaux_flowables))

    # 5. FOOTER AVEC NUMÉROATION DE PAGE ET MENTIONS DE L'ENTREPRISE (via canvas callback)
    def footer_callback(canvas, doc_obj):
        canvas.saveState()
        # Ligne de séparation du footer
        canvas.setStrokeColor(border_color)
        canvas.setLineWidth(0.5)
        canvas.line(1.5*cm, 2*cm, 19.5*cm, 2*cm)

        # Texte de footer
        footer_parts = [config.nom]
        if config.siret: footer_parts.append(f"SIRET : {config.siret}")
        if config.tva_intracom: footer_parts.append(f"TVA intracom : {config.tva_intracom}")
        if config.adresse: footer_parts.append(config.adresse.replace("\n", " - "))

        footer_text = " | ".join(footer_parts)

        # Draw corporate info
        canvas.setFont('Helvetica', 7)
        canvas.setFillColor(colors.HexColor('#64748b'))
        canvas.drawCentredString(10.5*cm, 1.4*cm, footer_text)

        # Page numbering
        page_num_str = f"Page {doc_obj.page}"
        canvas.drawRightString(19.5*cm, 1.4*cm, page_num_str)
        canvas.restoreState()

    # Build PDF
    doc.build(story, onFirstPage=footer_callback, onLaterPages=footer_callback)
