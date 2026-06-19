import customtkinter as ctk
from tkinter import filedialog, messagebox
import shutil
import os
import subprocess

# ----------------------------
# CONFIG
# ----------------------------
ctk.set_appearance_mode("dark")       # "dark" ou "light"
ctk.set_default_color_theme("blue")   # "blue", "green", "dark-blue"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ANNEXES = os.path.join(BASE_DIR, "annexes")
CONFIG_FILE = os.path.join(BASE_DIR, "config.txt")

os.makedirs(ANNEXES, exist_ok=True)

def lire_config():
    config = {"RIB": "", "OUTPUT": ""}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            for line in f:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    config[k] = v
    return config

def sauvegarder_config(config):
    with open(CONFIG_FILE, "w") as f:
        for k, v in config.items():
            f.write(f"{k}={v}\n")

# ----------------------------
# INTERFACE
# ----------------------------

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Succession")
        self.geometry("650x550")
        self.resizable(False, False)

        config = lire_config()

        self.csv_path = ctk.StringVar()
        self.pdf_logiciel_path = ctk.StringVar()
        self.avis_path = ctk.StringVar()
        self.rib_path = ctk.StringVar(value=config["RIB"])
        self.output_dir = ctk.StringVar(value=config["OUTPUT"])

        # --- Titre ---
        ctk.CTkLabel(self, text="Succession",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(20, 10))

        # --- Fichiers ---
        self._ligne("Fichier CSV", self.csv_path, self.choisir_csv)
        self._ligne("PDF logiciel", self.pdf_logiciel_path, self.choisir_pdf_logiciel)
        self._ligne("Avis d'imposition", self.avis_path, self.choisir_avis)
        self._ligne("RIB", self.rib_path, self.choisir_rib, bouton="Modifier")

        # --- Dossier de sortie ---
        ctk.CTkLabel(self, text="Dossier de sortie",
                     anchor="w").pack(fill="x", padx=30, pady=(8, 0))
        cadre = ctk.CTkFrame(self, fg_color="transparent")
        cadre.pack(fill="x", padx=30)
        ctk.CTkEntry(cadre, textvariable=self.output_dir, width=430).pack(side="left")
        ctk.CTkButton(cadre, text="Choisir", width=90,
                      command=self.choisir_output).pack(side="left", padx=(8, 0))

        # --- Séparateur ---
        ctk.CTkFrame(self, height=2).pack(fill="x", padx=30, pady=15)

        # --- Boutons ---
        cadre_boutons = ctk.CTkFrame(self, fg_color="transparent")
        cadre_boutons.pack()

        ctk.CTkButton(
            cadre_boutons,
            text="▶  Traitement complet",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#2e7d32", hover_color="#1b5e20",
            width=220, height=45,
            command=self.lancer
        ).pack(side="left", padx=10)

        ctk.CTkButton(
            cadre_boutons,
            text="✂  Découper PDF seulement",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1565c0", hover_color="#0d47a1",
            width=220, height=45,
            command=self.lancer_decoupage
        ).pack(side="left", padx=10)

        # --- Barre de progression ---
        self.progress = ctk.CTkProgressBar(self, width=580)
        self.progress.pack(pady=(15, 5))
        self.progress.set(0)

        # --- Statut ---
        self.statut = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=12))
        self.statut.pack()

    def _ligne(self, label, variable, commande, bouton="Parcourir"):
        ctk.CTkLabel(self, text=label, anchor="w").pack(fill="x", padx=30, pady=(8, 0))
        cadre = ctk.CTkFrame(self, fg_color="transparent")
        cadre.pack(fill="x", padx=30)
        ctk.CTkEntry(cadre, textvariable=variable, width=430).pack(side="left")
        ctk.CTkButton(cadre, text=bouton, width=90,
                      command=commande).pack(side="left", padx=(8, 0))

    def choisir_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if path:
            self.csv_path.set(path)

    def choisir_pdf_logiciel(self):
        path = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if path:
            self.pdf_logiciel_path.set(path)

    def choisir_avis(self):
        path = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if path:
            self.avis_path.set(path)

    def choisir_rib(self):
        path = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if path:
            self.rib_path.set(path)
            config = lire_config()
            config["RIB"] = path
            sauvegarder_config(config)

    def choisir_output(self):
        path = filedialog.askdirectory()
        if path:
            self.output_dir.set(path)
            config = lire_config()
            config["OUTPUT"] = path
            sauvegarder_config(config)

    def copier_si_different(self, src, dst):
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copy(src, dst)

    def lancer(self):
        if not self.csv_path.get():
            messagebox.showerror("Erreur", "Veuillez choisir un fichier CSV.")
            return
        if not self.pdf_logiciel_path.get():
            messagebox.showerror("Erreur", "Veuillez choisir le PDF logiciel.")
            return
        if not self.avis_path.get():
            messagebox.showerror("Erreur", "Veuillez choisir l'avis d'imposition.")
            return
        if not self.rib_path.get():
            messagebox.showerror("Erreur", "Veuillez choisir le RIB.")
            return
        if not self.output_dir.get():
            messagebox.showerror("Erreur", "Veuillez choisir un dossier de sortie.")
            return

        self.statut.configure(text="Copie des fichiers...", text_color="orange")
        self.progress.set(0.2)
        self.update()

        self.copier_si_different(self.csv_path.get(), os.path.join(BASE_DIR, "data.csv"))
        self.copier_si_different(self.pdf_logiciel_path.get(), os.path.join(ANNEXES, "pdf_logiciel.pdf"))
        self.copier_si_different(self.avis_path.get(), os.path.join(ANNEXES, "avis_taxe.pdf"))
        self.copier_si_different(self.rib_path.get(), os.path.join(ANNEXES, "rib.pdf"))

        self.statut.configure(text="Traitement en cours...", text_color="orange")
        self.progress.set(0.5)
        self.update()

        try:
            subprocess.run(
                ["/home/salome/miniconda3/envs/graph/bin/python",
                 os.path.join(BASE_DIR, "lettre.py")],
                check=True
            )

            output_final = os.path.join(BASE_DIR, "output/final")
            nb = 0
            for fichier in os.listdir(output_final):
                if fichier.endswith(".pdf"):
                    shutil.copy(
                        os.path.join(output_final, fichier),
                        os.path.join(self.output_dir.get(), fichier)
                    )
                    nb += 1

            self.progress.set(1.0)
            self.statut.configure(
                text=f"✅ Terminé ! {nb} fichier(s) enregistré(s).",
                text_color="green"
            )

        except subprocess.CalledProcessError as e:
            self.progress.set(0)
            self.statut.configure(text="❌ Erreur pendant le traitement.", text_color="red")
            messagebox.showerror("Erreur", str(e))

    def lancer_decoupage(self):
        if not self.pdf_logiciel_path.get():
            messagebox.showerror("Erreur", "Veuillez choisir le PDF logiciel.")
            return
        if not self.output_dir.get():
            messagebox.showerror("Erreur", "Veuillez choisir un dossier de sortie.")
            return

        self.copier_si_different(
            self.pdf_logiciel_path.get(),
            os.path.join(ANNEXES, "pdf_logiciel.pdf")
        )

        self.statut.configure(text="Découpage en cours...", text_color="orange")
        self.progress.set(0.3)
        self.update()

        try:
            subprocess.run(
                ["/home/salome/miniconda3/envs/graph/bin/python", "-c",
                 f"""
import sys
sys.path.insert(0, r'{BASE_DIR}')
from lettre import decouper_seulement
decouper_seulement(r'{os.path.join(ANNEXES, "pdf_logiciel.pdf")}', r'{self.output_dir.get()}')
"""],
                check=True
            )
            self.progress.set(1.0)
            self.statut.configure(text="✅ Découpage terminé !", text_color="green")

        except subprocess.CalledProcessError as e:
            self.progress.set(0)
            self.statut.configure(text="❌ Erreur pendant le découpage.", text_color="red")
            messagebox.showerror("Erreur", str(e))

# ----------------------------
# LANCEMENT
# ----------------------------
app = App()
app.mainloop()