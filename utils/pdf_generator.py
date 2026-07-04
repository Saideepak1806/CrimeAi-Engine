from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
import io

class PDFGenerator:
    @staticmethod
    def generate_crime_report(dataset_name, stats, trained_models):
        """
        Generates a professional PDF report containing crime intelligence analysis.
        Returns a file-like BytesIO stream.
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=54,
            leftMargin=54,
            topMargin=54,
            bottomMargin=54
        )
        
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'ReportTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=24,
            leading=28,
            textColor=colors.HexColor('#0f172a'),
            spaceAfter=20
        )
        
        subtitle_style = ParagraphStyle(
            'ReportSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=11,
            leading=14,
            textColor=colors.HexColor('#64748b'),
            spaceAfter=20
        )
        
        h2_style = ParagraphStyle(
            'SectionHeader',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=14,
            leading=18,
            textColor=colors.HexColor('#1e293b'),
            spaceBefore=15,
            spaceAfter=10,
            keepWithNext=True
        )
        
        body_style = ParagraphStyle(
            'Body',
            parent=styles['BodyText'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=colors.HexColor('#334155'),
            spaceAfter=8
        )
        
        bold_body = ParagraphStyle(
            'BoldBody',
            parent=body_style,
            fontName='Helvetica-Bold'
        )

        story = []
        
        story.append(Paragraph("CRIME INTELLIGENCE INCIDENT REPORT", title_style))
        story.append(Paragraph(f"Analysis generated dynamically from dataset: <b>{dataset_name}</b><br/>Report Date: {stats.get('generation_date', 'N/A')}", subtitle_style))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("Executive Summary Metrics", h2_style))
        
        summary_data = [
            [
                Paragraph("<b>Total Logged Incidents:</b>", body_style), 
                Paragraph(f"{stats.get('total_incidents', 0):,}", bold_body),
                Paragraph("<b>Active AI Models:</b>", body_style),
                Paragraph(str(len(trained_models)), bold_body)
            ],
            [
                Paragraph("<b>Primary Crime Category:</b>", body_style),
                Paragraph(stats.get('top_category', 'N/A'), bold_body),
                Paragraph("<b>Primary Hotspot Area:</b>", body_style),
                Paragraph(stats.get('top_region', 'N/A'), bold_body)
            ]
        ]
        
        summary_table = Table(summary_data, colWidths=[150, 100, 130, 120])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f8fafc')),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#cbd5e1')),
            ('PADDING', (0,0), (-1,-1), 8),
            ('LINEBELOW', (0,0), (-1,-2), 0.5, colors.HexColor('#e2e8f0')),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 20))
        
        story.append(Paragraph("Crime Category Prevalence", h2_style))
        story.append(Paragraph("Below is the distribution of the most prevalent categories registered in the system.", body_style))
        
        cat_data = [["Crime Class / Offense Type", "Incident Count", "Percentage Value"]]
        for cat, data in stats.get('category_distribution', {}).items():
            cat_data.append([
                Paragraph(cat, body_style),
                Paragraph(f"{data.get('count', 0):,}", body_style),
                Paragraph(f"{data.get('percentage', 0)}%", body_style)
            ])
            
        cat_table = Table(cat_data, colWidths=[250, 120, 130])
        cat_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0f172a')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('BOTTOMPADDING', (0,0), (-1,0), 6),
            ('TOPPADDING', (0,0), (-1,0), 6),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('BACKGROUND', (0,1), (-1,-1), colors.white),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')]),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#e2e8f0')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(cat_table)
        story.append(Spacer(1, 20))
        
        story.append(Paragraph("Top Regional Hotspots Analysis", h2_style))
        
        reg_data = [["Region / Division Name", "Incident Count", "Prevalence Percentage"]]
        for reg, data in stats.get('region_distribution', {}).items():
            reg_data.append([
                Paragraph(reg, body_style),
                Paragraph(f"{data.get('count', 0):,}", body_style),
                Paragraph(f"{data.get('percentage', 0)}%", body_style)
            ])
            
        reg_table = Table(reg_data, colWidths=[250, 120, 130])
        reg_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('BOTTOMPADDING', (0,0), (-1,0), 6),
            ('TOPPADDING', (0,0), (-1,0), 6),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')]),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#e2e8f0')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(reg_table)
        
        doc.build(story)
        buffer.seek(0)
        return buffer
