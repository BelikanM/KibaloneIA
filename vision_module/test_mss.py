import bettercam
import cv2
import time

# Crée la caméra
cam = bettercam.create()

while True:
    frame = cam.grab()

    # Vérifie que la frame est valide
    if frame is None:
        time.sleep(0.01)  # petite pause pour laisser le GPU/BetterCam se stabiliser
        continue

    # Affiche la frame
    cv2.imshow("Bureau RTX 5090 - Temps réel", frame[:, :, ::-1])

    # Quitte si on appuie sur 'q'
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()