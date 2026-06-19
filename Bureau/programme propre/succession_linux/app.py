from flask import Flask, render_template, request, jsonify
import shutil
import os
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ANNEXES = os.path.join(BASE_DIR, "annexes")
CONFIG_FILE = os.path.join(BASE_DIR, "config.txt")

os.makedirs(ANNEXES, exist_ok=True)

tache_statut = {"en_cours": False, "message": "", "ok": None}

app = Flask(__name__)

def lire_config():
    config = {"RIB": "", "OUTPUT": "", "MODELE_ODT": ""}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            for line in f:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    config[k] = v
    return config

def sauvegarder_config(updates):
    config = lire_config()  # lire l'existant
    config.update(updates)  # mettre à jour seulement les clés modifiées
    with open(CONFIG_FILE, "w") as f:
        for k, v in config.items():
            f.write(f"{k}={v}\n")

def copier_si_different(src, dst):
    if os.path.abspath(src) != os.path.abspath(dst):
        shutil.copy(src, dst)

def lancer_subprocess(commande):
    global tache_statut
    tache_statut = {"en_cours": True, "message": "", "ok": None}
    print(f"Lancement : {commande}")
    try:
        subprocess.run(commande, check=True)
        tache_statut = {"en_cours": False, "message": "✅ Terminé !", "ok": True}
        print("Terminé avec succès")
    except subprocess.CalledProcessError as e:
        tache_statut = {"en_cours": False, "message": str(e), "ok": False}
        print(f"Erreur : {e}")

def cmd(script):
    return [
        "/home/salome/miniconda3/envs/graph/bin/python", "-c",
        f"import sys; sys.path.insert(0, r'{BASE_DIR}'); import os; os.chdir(r'{BASE_DIR}'); from lettre import {script}; {script}()"
    ]

@app.route("/")
def index():
    config = lire_config()
    return render_template("index.html", config=config)

@app.route("/statut")
def statut():
    return jsonify(tache_statut)

@app.route("/upload", methods=["POST"])
def upload():
    type_fichier = request.form.get("type")
    fichier = request.files.get("fichier")
    if not fichier:
        return jsonify({"ok": False, "erreur": "Pas de fichier"})

    destinations = {
        "csv":          os.path.join(BASE_DIR, "data.csv"),
        "pdf_logiciel": os.path.join(ANNEXES, "pdf_logiciel.pdf"),
        "avis":         os.path.join(ANNEXES, "avis_taxe.pdf"),
        "rib":          os.path.join(ANNEXES, "rib.pdf"),
        "modele_odt":   os.path.join(BASE_DIR, "lettre_heritier.odt"),
    }

    if type_fichier not in destinations:
        return jsonify({"ok": False, "erreur": "Type inconnu"})

    fichier.save(destinations[type_fichier])

    if type_fichier == "rib":
        sauvegarder_config({"RIB": destinations[type_fichier]})

    if type_fichier == "modele_odt":
        sauvegarder_config({"MODELE_ODT": destinations[type_fichier]})

    return jsonify({"ok": True, "nom": fichier.filename})

@app.route("/choisir_output", methods=["POST"])
def choisir_output():
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    path = filedialog.askdirectory()
    root.destroy()
    if path:
        sauvegarder_config({"OUTPUT": path})
        return jsonify({"ok": True, "path": path})
    return jsonify({"ok": False})

@app.route("/lancer", methods=["POST"])
def lancer():
    print("Route /lancer appelée")
    
    def tache():
        global tache_statut
        tache_statut = {"en_cours": True, "message": "", "ok": None}
        try:
            subprocess.run([
                "/home/salome/miniconda3/envs/graph/bin/python",
                os.path.join(BASE_DIR, "lettre.py")
            ], check=True)
            
            # Copier uniquement les _DOSSIER.pdf vers le dossier de sortie
            config = lire_config()
            output_dir = config.get("OUTPUT", "")
            output_final = os.path.join(BASE_DIR, "output/final")
            nb = 0
            if output_dir and os.path.exists(output_final):
                for fichier in os.listdir(output_final):
                    if fichier.endswith("_DOSSIER.pdf"):
                        shutil.copy(
                            os.path.join(output_final, fichier),
                            os.path.join(output_dir, fichier)
                        )
                        nb += 1
                        print(f"  → Copié : {fichier}")

            tache_statut = {"en_cours": False, "message": f"✅ Terminé ! {nb} dossier(s) créé(s).", "ok": True}
        except subprocess.CalledProcessError as e:
            tache_statut = {"en_cours": False, "message": str(e), "ok": False}

    t = threading.Thread(target=tache)
    t.start()
    return jsonify({"ok": True})

@app.route("/decouper", methods=["POST"])
def decouper():
    print("Route /decouper appelée")
    t = threading.Thread(target=lancer_subprocess, args=(cmd("decouper_seulement"),))
    t.start()
    return jsonify({"ok": True})

@app.route("/lettres_seulement", methods=["POST"])
def lettres_seulement():
    t = threading.Thread(target=lancer_subprocess, args=(cmd("pipeline_lettres_seulement"),))
    t.start()
    return jsonify({"ok": True})

@app.route("/med_seulement", methods=["POST"])
def med_seulement():
    t = threading.Thread(target=lancer_subprocess, args=(cmd("pipeline_med_seulement"),))
    t.start()
    return jsonify({"ok": True})



if __name__ == "__main__":
    app.run(debug=True)