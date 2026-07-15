from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.platypus.tables import Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from io import BytesIO
import boto3
import fitz
from botocore.exceptions import ClientError
from PIL import Image
from io import BytesIO
import os
import time
from . import dynamodb
import uuid
import environ
# Create a PDF document
env = environ.Env()
# reading .env file
environ.Env.read_env()


def create_info_table(issue_date):
    data = [
        ["Issue Date"],
        [issue_date],
    ]

    # Establece el estilo de la tabla
    style = TableStyle([
        # Encabezados de color gris
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#ffffff")),
        # Texto blanco en encabezados
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.gray),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),  # Centrar el contenido
        # Fuente en negritas para encabezados
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        # Espacio inferior en encabezados
        ('BOTTOMPADDING', (0, 0), (-1, 0), 5),
        # Fondo blanco para valores
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        # Líneas de la tabla en blanco
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#ffffff")),
    ])

    # Crea la tabla
    info_table = Table(data, colWidths=[1.5*inch, 1.5*inch])
    info_table.setStyle(style)

    return info_table


def generate_certificate(client_name, issue_date, co2_unit, sdg_icons):
    buffer = BytesIO()

   # Inicializa el canvas
    c = canvas.Canvas(buffer, pagesize=landscape(letter))

    # Funciones auxiliares
    def draw_line(start_x, end_x, y):
        c.line(start_x, y, end_x, y)

    def add_image(image_path, x, y, width, height):
        c.drawImage(image_path, x, y, width, height)

    def apply_scripting(textobject, text, rise):
        textobject.setFont("Helvetica", 10)
        textobject.setRise(rise)
        textobject.textOut(text)
        textobject.setFont("Helvetica", 15)
        textobject.setRise(0)

    def draw_centered_text(text, x, y, font="Helvetica", size=12, bold=False, color='Black'):
        if bold:
            font += "-Bold"
        c.setFont(font, size)
        c.setFillColor(color)
        c.drawCentredString(x, y, text)

    # Configura las dimensiones del certificado
    width, height = landscape(letter)

    # Dibuja el borde del certificado
    border_margin = inch * 0.2
    c.setStrokeColor(colors.HexColor("#0288D1"))
    c.setLineWidth(5)
    c.rect(border_margin, border_margin, width - 2 *
           border_margin, height - 2 * border_margin)

    # Centra la imagen del logo
    logo_width = 140
    logo_height = 111
    # Calcula la posición x para centrar la imagen
    logo_x = (width - logo_width) / 2
    logo_y = height - 130
    c.drawImage("logo.jpg", logo_x, logo_y, logo_width, logo_height)

    # draw_centered_text("Greenpow S.A",
    #                    width / 2, height - 150, size=20, bold=True, color="#0288D1")

    # Dibuja el título del certificado
    draw_centered_text("Carbon Offset Certificate",
                       width / 2, height - 200, size=16)

    draw_centered_text("This certificate celebrates that",
                       width/2, height - 250)
    draw_centered_text(client_name, width/2, height - 280, size=18)
    draw_centered_text(
        "Has taken an active commitment to protecting our planet. In collaboration with GreenPow, it has offset ", width/2, height - 310)

    text_object = c.beginText()
    text_object.setFont('Helvetica', 18)
    text_object.setTextOrigin((width/2) - 50, height - 340)
    text_object.textOut(f'{co2_unit} CO')
    apply_scripting(text_object, '2', -3)
    text_object._textOut('e')

    c.drawText(text_object)

    draw_centered_text(
        f'By choosing GreenPow and its eco-conscious infraestructure, ', width/2, height - 370)

    draw_centered_text(
        f'{client_name} has paved the way towards a more sustainable future.', width/2, height - 385)

    c.setLineWidth(1)
    c.setStrokeColor(colors.HexColor("#021c27"))
    c.line(width / 2 - 300, 140, width / 2 + 300, 140)

    info_table = create_info_table(issue_date)
    table_width, table_height = info_table.wrapOn(c, width, height)
    # Calcula la posición x para centrar la tabla
    table_x = (width - table_width) / 2
    table_y = height - 530
    info_table.drawOn(c, table_x, table_y)

    icon_left = 30

    if sdg_icons:
        for icon in sdg_icons:
            c.drawImage(icon,
                        icon_left, height - 590, 40, 40, mask='auto')
            icon_left += 45

    # Guarda el PDF
    c.save()
    buffer.seek(0)
    return buffer


def checkOrUploadCertificate(buffer, item_id):

    script_directory = os.path.dirname(os.path.realpath(__file__))
    file_path = os.path.join(script_directory, 'carbonCertificate.pdf')

    with open(file_path, 'wb') as file:
        file.write(buffer.read())

    pdf_path = os.path.join(os.path.dirname(
        os.path.realpath(__file__)), 'carbonCertificate.pdf')

    pdf_document = fitz.open(pdf_path)

    pdf_page = pdf_document[0]

    pix = pdf_page.get_pixmap()

    image_bytes = pix.samples

    image = Image.frombytes("RGB", [pix.width, pix.height], image_bytes)

    jpg_path = os.path.splitext(pdf_path)[0] + ".jpg"

    image.save(jpg_path, "JPEG")

    session = boto3.Session(
        aws_access_key_id=env('AWS_ACCESS_KEY'),
        aws_secret_access_key=env('AWS_ACCESS_SECRET'),
        region_name="us-east-1"
    )

    s3 = session.client('s3')

    bucket = 'carbon-certificates'

    s3_path = f"{uuid.uuid4()}.jpg"

    try:
        existing_entry = dynamodb.get_server_carbon_certificate(item_id)

        if existing_entry:

            return existing_entry

        else:
            jpg_buffer = BytesIO()
            image.save(jpg_buffer, "JPEG")
            jpg_buffer.seek(0)
            s3.upload_fileobj(jpg_buffer, bucket, s3_path)
            url = f"https://{bucket}.s3.amazonaws.com/{s3_path}"
            dynamodb.update_server_carbon_certificate(item_id, url)

            return url

    finally:

        if pdf_document:
            pdf_document.close()

        time.sleep(2)
        os.remove(pdf_path)
        os.remove(jpg_path)
