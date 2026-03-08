import torch
import numpy as np
from PIL import ImageGrab
from transformers import CLIPProcessor, CLIPModel
import os
import glob

# Configuration des chemins
BASE_PATH = r"C:\Users\Admin\Desktop\kibaloneIA"
CLIP_BASE = os.path.join(BASE_PATH, "models--openai--clip-vit-base-patch32")

def get_snapshot_path(base_path):
    """Trouve automatiquement le dossier snapshot contenant les poids du modèle."""
    snapshot_dir = os.path.join(base_path, "snapshots")
    snapshots = glob.glob(os.path.join(snapshot_dir, "*"))
    if not snapshots:
        return None
    # Retourne le premier dossier trouvé (le plus récent)
    return snapshots[0] 

def test_pipeline():
    print(f"--- Diagnostic de la chaîne de vision ---")
    
    # 1. Résolution dynamique du chemin
    clip_path = get_snapshot_path(CLIP_BASE)
    
    if not clip_path or not os.path.exists(clip_path):
        print(f"❌ Erreur : Dossier snapshot non trouvé dans {CLIP_BASE}")
        return

    print(f"✅ Dossier snapshot détecté : {clip_path}")
    print("⏳ Chargement du modèle en cours... (cela peut prendre quelques secondes)")
    
    try:
        # Chargement du modèle depuis le snapshot
        model = CLIPModel.from_pretrained(clip_path)
        processor = CLIPProcessor.from_pretrained(clip_path)
        print("✅ CLIP chargé avec succès.")

        # 2. Capture écran
        screenshot = ImageGrab.grab()
        print(f"✅ Capture écran réussie : {screenshot.size}")

        # 3. Pré-traitement
        inputs = processor(images=screenshot, return_tensors="pt")
        
        # 4. Inférence (CPU pour le diagnostic)
        with torch.no_grad():
            features = model.get_image_features(**inputs)
        
        print(f"✅ Inférence réussie. Vecteur de caractéristiques : {features.shape}")
        print("🚀 Pipeline Vision OK : Ton modèle est prêt à être intégré au backend.")
        
    except Exception as e:
        print(f"❌ Erreur critique lors du test : {e}")

if __name__ == "__main__":
    test_pipeline()