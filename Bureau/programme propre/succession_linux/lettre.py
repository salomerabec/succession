import pandas as pd
import os
import subprocess
import io
import shutil
from odf.opendocument import load
from odf.text import P
from pypdf import PdfWriter, PdfReader
from reportlab.pdfgen import canvas
from odf.element import Element
import pdfplumber

# ----------------------------
# CONFIG
# ----------------------------

MODELE_ODT = "lettre_heritier.odt"
CSV_FILE = "data.csv"
PDF_SOURCE = "annexes/pdf_logiciel.pdf"
OUTPUT_DIR = "output/pdf/decoupes"
OUTPUT_ODT = "output/odt"
OUTPUT_PDF = "output/pdf"
OUTPUT_FINAL = "output/final"
ANNEXES = "annexes"

TEXTE_DEBUT_SECTION = """Pour nous contacter\nCentredesfinancespubliques\nSIP"""

CHAMPS_MISE_EN_DEMEURE = {
    "montant":          (250, 383, 11),
    "montant_maj":      (250, 370, 11),
    "versements":       (370, 383, 11),
    "versements_maj":   (370, 370, 11),
    "total_montant":    (470, 383, 11),
    "total_maj":        (470, 370, 11),
    "total_general_1":  (470, 340, 11),
    "total_general_2":  (410, 20,  11),
}

# ----------------------------
# FONCTIONS
# ----------------------------

def lire_config():
    config = {"RIB": "", "OUTPUT": "", "MODELE_ODT": ""}
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.txt")
    if os.path.exists(config_path):
        with open(config_path) as f:
            for line in f:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    config[k] = v
    return config

def nettoyer_complement(row):
    complement = row.get("complement", "")
    if pd.isna(complement):
        complement = ""
    return str(complement).strip()

def remplacer(texte, data):
    for k, v in data.items():
        texte = texte.replace("{{" + k + "}}", str(v))
    return texte

def get_text(node):
    result = ""
    for child in node.childNodes:
        if child.nodeType == child.TEXT_NODE:
            result += child.data
        elif isinstance(child, Element):
            result += get_text(child)
    return result

def set_text(node, old_text, new_text):
    for child in node.childNodes:
        if child.nodeType == child.TEXT_NODE:
            if old_text in child.data:
                child.data = child.data.replace(old_text, new_text)
        elif isinstance(child, Element):
            set_text(child, old_text, new_text)

def generer_odt(data, filename):
    doc = load(MODELE_ODT)
    for p in doc.getElementsByType(P):
        for k, v in data.items():
            placeholder = "{{" + k + "}}"
            set_text(p, placeholder, str(v))
    path = os.path.join(OUTPUT_ODT, filename)
    doc.save(path)
    return path

def odt_to_pdf(odt_file):
    subprocess.run([
        "libreoffice", "--headless", "--convert-to", "pdf",
        "--outdir", OUTPUT_PDF, odt_file
    ], check=True)
    return os.path.join(
        OUTPUT_PDF,
        os.path.basename(odt_file).replace(".odt", ".pdf")
    )

def creer_calque_texte(data_champs, page_width, page_height):
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(page_width, page_height))
    c.setFillColorRGB(0, 0, 0)
    for champ, valeur in data_champs.items():
        if champ in CHAMPS_MISE_EN_DEMEURE:
            x, y, taille = CHAMPS_MISE_EN_DEMEURE[champ]
            c.setFont("Helvetica", taille)
            c.drawString(x, y, str(valeur))
    c.save()
    buffer.seek(0)
    return PdfReader(buffer)

def remplir_mise_en_demeure(pdf_source, output_path, data_champs):
    reader = PdfReader(pdf_source)
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        if i == 0:
            w = float(page.mediabox.width)
            h = float(page.mediabox.height)
            calque = creer_calque_texte(data_champs, w, h)
            page.merge_page(calque.pages[0])
        writer.add_page(page)
    with open(output_path, "wb") as f:
        writer.write(f)
    print(f"  → Mise en demeure remplie : {output_path}")

def grille_calibrage(pdf_source, output="calibrage.pdf", pas=50):
    reader = PdfReader(pdf_source)
    writer = PdfWriter()
    page = reader.pages[0]
    w = float(page.mediabox.width)
    h = float(page.mediabox.height)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setFont("Helvetica", 6)
    c.setFillColorRGB(1, 0, 0)
    for x in range(0, int(w), pas):
        for y in range(0, int(h), pas):
            c.drawString(x, y, f"{x},{y}")
    c.save()
    buf.seek(0)
    page.merge_page(PdfReader(buf).pages[0])
    writer.add_page(page)
    with open(output, "wb") as f:
        writer.write(f)
    print(f"Grille générée : {output}")

def fusionner(pdf_lettre, mise_en_demeure_remplie, output_name):
    merger = PdfWriter()
    merger.append(pdf_lettre)
    merger.append(mise_en_demeure_remplie)
    merger.append(os.path.join(ANNEXES, "avis_taxe.pdf"))
    merger.append(os.path.join(ANNEXES, "rib.pdf"))
    output_path = os.path.join(OUTPUT_FINAL, output_name)
    merger.write(output_path)
    merger.close()

def decouper_seulement(pdf_source=PDF_SOURCE, output_dir=OUTPUT_DIR, copier_sortie=True):
    os.makedirs(output_dir, exist_ok=True)
    pages_debut = []
    with pdfplumber.open(pdf_source) as pdf:
        for i, page in enumerate(pdf.pages):
            texte = page.extract_text() or ""
            if TEXTE_DEBUT_SECTION in texte:
                lignes = [l.strip() for l in texte.split("\n") if l.strip()]
                nom = lignes[21] if len(lignes) > 21 else f"usager_{i+1}"
                pages_debut.append((i, nom))
                print(f"  Trouvé : {nom} page {i+1}")

    reader = PdfReader(pdf_source)
    total = len(reader.pages)

    for idx, (page_debut, nom) in enumerate(pages_debut):
        page_fin = pages_debut[idx + 1][0] if idx + 1 < len(pages_debut) else total
        writer = PdfWriter()
        for p in range(page_debut, page_fin):
            writer.add_page(reader.pages[p])
        nom_fichier = nom.replace(" ", "_").replace("/", "-")[:50]
        if nom_fichier.startswith("MME_"):
            nom_fichier = nom_fichier[4:]
        elif nom_fichier.startswith("M_"):
            nom_fichier = nom_fichier[2:]
        output_path = os.path.join(output_dir, f"{nom_fichier}.pdf")
        with open(output_path, "wb") as f:
            writer.write(f)
        print(f"  → {output_path}")

    # Copie vers dossier de sortie uniquement si demandé
    if copier_sortie:
        config = lire_config()
        sortie = config.get("OUTPUT", "")
        if sortie and os.path.abspath(sortie) != os.path.abspath(output_dir):
            for fichier in os.listdir(output_dir):
                if fichier.endswith(".pdf"):
                    shutil.copy(
                        os.path.join(output_dir, fichier),
                        os.path.join(sortie, fichier)
                    )
                    print(f"  → Copié : {fichier}")

def construire_data(row):
    complement = nettoyer_complement(row)
    return {
        "nom":          row["nom"],
        "prenom":       row["prenom"],
        "rue":          row["rue"],
        "complement":   complement,
        "ville":        row["ville"],
        "montant":      row["montant"],
        "decede":       row["decede"],
        "ville_defunt": row["ville_defunt"]
    }

def construire_champs(row):
    total_montant = row['montant'] - row.get('versements', 0)
    total_maj     = row['montant_maj'] - row.get('versements_maj', 0)
    total_general = total_montant + total_maj
    return {
        "montant":         f"{row['montant']:.2f}",
        "montant_maj":     f"{row['montant_maj']:.2f}",
        "versements":      f"{row.get('versements', 0):.2f}",
        "versements_maj":  f"{row.get('versements_maj', 0):.2f}",
        "total_montant":   f"{total_montant:.2f}",
        "total_maj":       f"{total_maj:.2f}",
        "total_general_1": f"{total_general:.2f}",
        "total_general_2": f"{total_general:.2f}",
    }, total_montant, total_maj, total_general

def pipeline_lettres_seulement():
    config = lire_config()
    output_dir = config.get("OUTPUT", "")
    df = pd.read_csv(CSV_FILE)
    for i, row in df.iterrows():
        data = construire_data(row)
        base_name = f"{row['nom']}_{row['prenom']}"
        odt_file = generer_odt(data, base_name + ".odt")
        pdf_file = odt_to_pdf(odt_file)
        if output_dir:
            shutil.copy(pdf_file, os.path.join(output_dir, base_name + "_lettre.pdf"))
        print(f"  → Lettre générée : {base_name}")

def pipeline_med_seulement():
    config = lire_config()
    output_dir = config.get("OUTPUT", "")
    df = pd.read_csv(CSV_FILE)
    for i, row in df.iterrows():
        base_name = f"{row['nom']}_{row['prenom']}"
        mise_en_demeure_vierge = os.path.join(OUTPUT_DIR, f"{row['nom']}_{row['prenom']}.pdf")
        if not os.path.exists(mise_en_demeure_vierge):
            mise_en_demeure_vierge = os.path.join(OUTPUT_DIR, f"{row['prenom']}_{row['nom']}.pdf")
        if not os.path.exists(mise_en_demeure_vierge):
            print(f"  ⚠️ Fichier introuvable pour {row['nom']} {row['prenom']}, on passe.")
            continue
        mise_en_demeure_remplie = os.path.join(OUTPUT_PDF, base_name + "_MED.pdf")
        champs, _, _, _ = construire_champs(row)
        remplir_mise_en_demeure(mise_en_demeure_vierge, mise_en_demeure_remplie, champs)
        if output_dir:
            shutil.copy(mise_en_demeure_remplie, os.path.join(output_dir, base_name + "_MED.pdf"))
        print(f"  → MED remplie : {base_name}")

# ----------------------------
# LANCEMENT DIRECT
# ----------------------------

if __name__ == "__main__":
    os.makedirs(OUTPUT_ODT, exist_ok=True)
    os.makedirs(OUTPUT_PDF, exist_ok=True)
    os.makedirs(OUTPUT_FINAL, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    decouper_seulement(copier_sortie=False)

    df = pd.read_csv(CSV_FILE)
    config = lire_config()
    output_dir = config.get("OUTPUT", "")

    for i, row in df.iterrows():
        data = construire_data(row)
        base_name = f"{row['nom']}_{row['prenom']}"

        odt_file = generer_odt(data, base_name + ".odt")
        pdf_lettre = odt_to_pdf(odt_file)

        mise_en_demeure_vierge = os.path.join(OUTPUT_DIR, f"{row['nom']}_{row['prenom']}.pdf")
        if not os.path.exists(mise_en_demeure_vierge):
            mise_en_demeure_vierge = os.path.join(OUTPUT_DIR, f"{row['prenom']}_{row['nom']}.pdf")
        if not os.path.exists(mise_en_demeure_vierge):
            print(f"  ⚠️ Fichier introuvable pour {row['nom']} {row['prenom']}, on passe.")
            continue

        mise_en_demeure_remplie = os.path.join(OUTPUT_PDF, base_name + "_MED.pdf")
        champs, _, _, _ = construire_champs(row)

        remplir_mise_en_demeure(mise_en_demeure_vierge, mise_en_demeure_remplie, champs)
        fusionner(pdf_lettre, mise_en_demeure_remplie, base_name + "_DOSSIER.pdf")
        print("OK :", base_name)

    # Copie vers dossier de sortie uniquement les fichiers du CSV
    if output_dir:
        for i, row in df.iterrows():
            base_name = f"{row['nom']}_{row['prenom']}"
            fichier = base_name + "_DOSSIER.pdf"
            src = os.path.join(OUTPUT_FINAL, fichier)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(output_dir, fichier))
                print(f"  → Copié : {fichier}")