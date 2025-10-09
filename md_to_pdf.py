#!/usr/bin/env python3
import markdown
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import textwrap

def md_to_pdf(input_file, output_file):
    # Read markdown content
    with open(input_file, 'r', encoding='utf-8') as f:
        md_content = f.read()

    # Convert markdown to HTML
    html_content = markdown.markdown(md_content)

    # Create PDF document
    doc = SimpleDocTemplate(output_file, pagesize=A4)
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        alignment=1  # Center alignment
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        spaceAfter=12,
        spaceBefore=20
    )

    normal_style = styles['Normal']
    normal_style.spaceAfter = 12

    # Build content
    content = []

    # Split content into sections (basic parsing)
    lines = html_content.split('\n')
    current_paragraph = ""

    for line in lines:
        if line.startswith('<h1>'):
            if current_paragraph:
                content.append(Paragraph(current_paragraph, normal_style))
                content.append(Spacer(1, 12))
            # Extract title from h1 tags
            title = line.replace('<h1>', '').replace('</h1>', '')
            content.append(Paragraph(title, title_style))
            content.append(Spacer(1, 20))
            current_paragraph = ""
        elif line.startswith('<h2>'):
            if current_paragraph:
                content.append(Paragraph(current_paragraph, normal_style))
                content.append(Spacer(1, 12))
            # Extract heading from h2 tags
            heading = line.replace('<h2>', '').replace('</h2>', '')
            content.append(Paragraph(heading, heading_style))
            content.append(Spacer(1, 10))
            current_paragraph = ""
        elif line.strip() == '':
            if current_paragraph:
                content.append(Paragraph(current_paragraph, normal_style))
                content.append(Spacer(1, 8))
                current_paragraph = ""
        elif line.startswith('<p>'):
            # Handle paragraph tags
            current_paragraph += line.replace('<p>', '').replace('</p>', '') + " "
        elif line.strip() == '<hr />':
            content.append(Spacer(1, 20))
            current_paragraph = ""
        elif line.startswith('<li>'):
            # Handle list items
            item = line.replace('<li>', '').replace('</li>', '')
            content.append(Paragraph("• " + item, normal_style))
        elif line.startswith('<code>') or line.startswith('<pre>'):
            # Handle code blocks
            current_paragraph = ""
            content.append(Spacer(1, 12))
        else:
            # Regular text
            current_paragraph += line + " "

    # Add final paragraph if exists
    if current_paragraph:
        content.append(Paragraph(current_paragraph, normal_style))

    # Build PDF
    doc.build(content)
    print(f"PDF created successfully: {output_file}")

if __name__ == "__main__":
    md_to_pdf("REPORT.md", "REPORT.pdf")
