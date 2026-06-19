import pytesseract
from pdf2image import convert_from_path

images = convert_from_path("votre_acte.pdf", dpi=300)
for i, image in enumerate(images):
    texte = pytesseract.image_to_string(image, lang="fra")
    print(f"=== PAGE {i+1} ===")
    print(texte)