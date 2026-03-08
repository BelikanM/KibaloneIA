import sys
import os

# Ajouter le dossier courant au path pour que memory_faiss soit trouvé
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import torch
from transformers import CLIPProcessor, CLIPModel
import cv2
import numpy as np
import pyautogui
from memory_faiss import VectorMemory
from time import sleep
from PIL import Image

# Configuration CLIP
clip_path = r"C:\Users\Admin\Desktop\kibaloneIA\models--openai--clip-vit-base-patch32\snapshots\3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
device = "cuda" if torch.cuda.is_available() else "cpu"

print("Loading CLIP...")
model = CLIPModel.from_pretrained(clip_path).to(device)
processor = CLIPProcessor.from_pretrained(clip_path)
print("CLIP loaded ✅")

# Initialiser mémoire vectorielle
memory = VectorMemory(dim=512)  # CLIP ViT-B/32 embeddings 512 dim

# Boucle principale
while True:
    # Capture écran
    screenshot = pyautogui.screenshot()
    frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

    # Convertir en PIL pour CLIP
    pil_image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

    # Calcul embeddings
    inputs = processor(images=pil_image, return_tensors="pt").to(device)
    with torch.no_grad():
        features = model.get_image_features(**inputs)
        features = features[0].cpu().numpy()

    # Stocker dans la mémoire vectorielle
    metadata = {"frame_snapshot": frame[:100, :100, :].tolist()}  # mini-snapshot
    memory.add(features, metadata=metadata)

    # Test de recherche (optionnel)
    results = memory.search(features, k=3)
    print(f"Memory search top {len(results)} results")

    # Affichage rapide
    cv2.imshow("Screen feed", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cv2.destroyAllWindows()