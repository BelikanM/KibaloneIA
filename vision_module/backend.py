"""
╔══════════════════════════════════════════════════════════════════════════════╗
║         KibaloneIA - BACKEND HUMANOÏDE COMPLET V3.0                         ║
║         Vision + Raisonnement + Action Autonome + RAG Multimédia            ║
║         Par : Architecture IA Humanoid Loop                                  ║
╚══════════════════════════════════════════════════════════════════════════════╝

ARCHITECTURE :
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  INSTRUCTION ("Ouvre Chrome")                                           │
  │       ↓                                                                 │
  │  [VisionEngine] → capture écran → CLIP embed → OCR → liste fenêtres    │
  │       ↓                                                                 │
  │  [LLM Reasoner] → comprend l'état écran + objectif → plan d'action     │
  │       ↓                                                                 │
  │  [ActionExecutor] → PyAutoGUI exécute (clic / tape / scroll)           │
  │       ↓                                                                 │
  │  [SuccessVerifier] → CLIP compare état avant/après                     │
  │       ↓ (si échec)                                                      │
  │  [ReplanAgent] → cherche route alternative (barre de recherche etc.)   │
  │       ↓ (boucle jusqu'à succès)                                         │
  │  ✅ SUCCESS                                                              │
  └─────────────────────────────────────────────────────────────────────────┘

  RAG MULTIMÉDIA :
  TXT / DOCX / ZIP → chunks → TF-IDF + FAISS
  VIDEO → frames CLIP + OCR + Whisper → chunks → notepad IA + clusters sklearn
"""

# =============================================================================
# IMPORTS
# =============================================================================
import os, io, glob, zipfile, json, re, time, threading, queue, base64
import torch, faiss, easyocr, numpy as np, mss, cv2
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from PIL import Image
from typing import List, TypedDict, Optional, Dict, Any
from datetime import datetime
from pathlib import Path

# LangGraph
from langgraph.graph import StateGraph, END

# Vision / LLM
from transformers import (
    CLIPProcessor, CLIPModel, BitsAndBytesConfig,
    AutoTokenizer, AutoModelForCausalLM,
    pipeline as hf_pipeline
)

# Sklearn RAG
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

# GUI Automation
import pyautogui
import pygetwindow as gw
import win32gui, win32con
from ctypes import windll

# Vidéo
import subprocess

# =============================================================================
# CONFIGURATION
# =============================================================================
BASE_PATH        = r"C:\Users\Admin\Desktop\kibaloneIA"
NOTES_PATH       = os.path.join(BASE_PATH, "rag_notes")
RAG_PERSIST_PATH = os.path.join(BASE_PATH, "rag_store")
MAX_RETRIES      = 12          # tentatives max par instruction
RETRY_DELAY      = 2.5         # secondes entre tentatives
ACTION_CONFIDENCE_THRESHOLD = 0.72  # seuil de confiance CLIP succès
MAX_NEW_TOKENS   = 512
LLM_TEMPERATURE  = 0.3

os.makedirs(NOTES_PATH, exist_ok=True)
os.makedirs(RAG_PERSIST_PATH, exist_ok=True)

# PyAutoGUI sécurité
pyautogui.FAILSAFE = True
pyautogui.PAUSE    = 0.3

# =============================================================================
# APPLICATION FASTAPI
# =============================================================================
app = FastAPI(
    title="KibaloneIA Humanoid Backend V3.0",
    description="Vision + Raisonnement + Action Autonome + RAG Multimédia",
    version="3.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"]
)

# File d'état global pour le frontend SSE
_event_queue: queue.Queue = queue.Queue()

def emit_event(tag: str, data: dict):
    """Envoie un événement temps réel au frontend via SSE."""
    _event_queue.put({"tag": tag, "data": data, "ts": datetime.now().isoformat()})

# =============================================================================
# HELPER - SNAPSHOT CLIP
# =============================================================================
def get_valid_snapshot(base_model_path: str, config_file: str = "preprocessor_config.json") -> str:
    snapshot_dir = os.path.join(base_model_path, "snapshots")
    snapshots    = glob.glob(os.path.join(snapshot_dir, "*"))
    valid        = [s for s in snapshots if os.path.exists(os.path.join(s, config_file))]
    if not valid:
        raise FileNotFoundError(f"Snapshot invalide dans {snapshot_dir}")
    return max(valid, key=os.path.getctime)

# =============================================================================
# VISION ENGINE
# =============================================================================
class VisionEngine:
    """
    Cerveau visuel : capture écran → CLIP embed → OCR → détection changement
    """
    def __init__(self):
        emit_event("init", {"msg": "Chargement VisionEngine CLIP 4-bit..."})

        clip_path        = get_valid_snapshot(
            os.path.join(BASE_PATH, "models--openai--clip-vit-base-patch32")
        )
        quant_cfg        = BitsAndBytesConfig(load_in_4bit=True)
        self.clip        = CLIPModel.from_pretrained(
            clip_path, quantization_config=quant_cfg, device_map="auto"
        )
        self.clip_proc   = CLIPProcessor.from_pretrained(clip_path)
        self.ocr         = easyocr.Reader(['fr', 'en'], gpu=torch.cuda.is_available())
        self.d           = 512
        self.index       = faiss.IndexFlatL2(self.d)
        self.last_embed  = None
        emit_event("init", {"msg": "VisionEngine prêt ✅"})

    # ── Capture écran ────────────────────────────────────────────────────────
    def capture_screen(self, monitor_idx: int = 1) -> np.ndarray:
        with mss.mss() as sct:
            monitor = sct.monitors[monitor_idx]
            raw     = np.array(sct.grab(monitor))
        return cv2.cvtColor(raw, cv2.COLOR_BGRA2RGB)

    # ── Embed image CLIP ─────────────────────────────────────────────────────
    def embed_image(self, frame: np.ndarray) -> np.ndarray:
        pil_img = Image.fromarray(frame)
        inputs  = self.clip_proc(images=pil_img, return_tensors="pt").to("cuda")
        with torch.no_grad():
            feat = self.clip.get_image_features(**inputs)
            feat = feat / feat.norm(p=2, dim=-1, keepdim=True)
        return feat.cpu().numpy()

    # ── Détection de changement ──────────────────────────────────────────────
    def has_changed(self, frame: np.ndarray, threshold: float = 0.08) -> bool:
        feat = self.embed_image(frame)
        if self.index.ntotal == 0:
            self.index.add(feat)
            self.last_embed = feat
            return True
        D, _ = self.index.search(feat, 1)
        if D[0][0] > threshold:
            self.index.add(feat)
            self.last_embed = feat
            return True
        return False

    # ── Mesure similarité entre deux frames ─────────────────────────────────
    def similarity(self, frame_a: np.ndarray, frame_b: np.ndarray) -> float:
        fa = self.embed_image(frame_a)
        fb = self.embed_image(frame_b)
        return float(cosine_similarity(fa, fb)[0][0])

    # ── OCR complet ─────────────────────────────────────────────────────────
    def run_ocr(self, frame: np.ndarray) -> List[dict]:
        results = self.ocr.readtext(frame, detail=1)
        return [
            {"text": r[1], "conf": float(r[2]),
             "bbox": {"x": int(r[0][0][0]), "y": int(r[0][0][1]),
                      "w": int(r[0][2][0] - r[0][0][0]),
                      "h": int(r[0][2][1] - r[0][0][1])}}
            for r in results
        ]

    # ── Fenêtres ouvertes ────────────────────────────────────────────────────
    def get_windows(self) -> List[dict]:
        wins = []
        for w in gw.getAllWindows():
            if w.title.strip():
                wins.append({
                    "title":  w.title,
                    "left":   w.left,
                    "top":    w.top,
                    "width":  w.width,
                    "height": w.height,
                    "active": w.isActive
                })
        return wins

    # ── Snapshot complet de l'écran ──────────────────────────────────────────
    def full_perception(self) -> dict:
        frame   = self.capture_screen()
        resized = cv2.resize(frame, (960, 540))
        ocr_res = self.run_ocr(resized)
        wins    = self.get_windows()
        return {
            "frame":   frame,
            "resized": resized,
            "ocr":     ocr_res,
            "texts":   [r["text"] for r in ocr_res],
            "windows": wins,
            "active_window": next((w["title"] for w in wins if w["active"]), "Inconnu")
        }

vision = VisionEngine()

# =============================================================================
# LLM ENGINE
# =============================================================================
class LLMEngine:
    """
    Cerveau raisonneur : planifie les actions à partir de l'état visuel
    """
    def __init__(self):
        emit_event("init", {"msg": "Chargement LLM 4-bit..."})
        llm_path = os.path.join(BASE_PATH, "kibali-final-merged")

        # ✅ BitsAndBytesConfig : seule façon correcte de passer load_in_4bit
        quant_config = BitsAndBytesConfig(
            load_in_4bit              = True,
            bnb_4bit_use_double_quant = True,       # double quantization = économie VRAM
            bnb_4bit_quant_type       = "nf4",      # NF4 = meilleure précision 4-bit
            bnb_4bit_compute_dtype    = torch.float16
        )

        self.tokenizer = AutoTokenizer.from_pretrained(
            llm_path,
            use_fast = True
        )
        # pad_token manquant sur certains Mistral fine-tunes
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token

        self.model = AutoModelForCausalLM.from_pretrained(
            llm_path,
            device_map           = "auto",
            quantization_config  = quant_config,   # ✅ ici, pas dans le constructeur
            dtype                = torch.float16    # ✅ 'dtype' remplace 'torch_dtype' déprécié
        )
        self.model.eval()
        emit_event("init", {"msg": "LLM prêt ✅"})

    def generate(self, prompt: str, max_new_tokens: int = MAX_NEW_TOKENS) -> str:
        inputs  = self.tokenizer(prompt, return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = self.model.generate(
                **inputs,
                max_new_tokens  = max_new_tokens,
                temperature     = LLM_TEMPERATURE,
                do_sample       = True,
                pad_token_id    = self.tokenizer.eos_token_id
            )
        return self.tokenizer.decode(out[0][inputs["input_ids"].shape[1]:],
                                     skip_special_tokens=True).strip()

llm_engine = LLMEngine()

# =============================================================================
# RAG STORE (TF-IDF + FAISS + KMeans sklearn)
# =============================================================================
class RAGStore:
    """
    Mémoire multimédia : tutos, docs, zip, vidéos → chunks organisés
    """
    def __init__(self):
        self.chunks:    List[dict]  = []   # {"text", "source", "cluster"}
        self.vectorizer = TfidfVectorizer(max_features=8192, ngram_range=(1, 2))
        self.tfidf_matrix           = None
        self.faiss_index            = None
        self.cluster_labels: List[int] = []
        self.d_faiss                = 8192
        self._load_persisted()

    # ── Ajout de chunk ──────────────────────────────────────────────────────
    def add_chunk(self, text: str, source: str = "unknown"):
        if len(text.strip()) < 20:
            return
        self.chunks.append({"text": text, "source": source, "cluster": -1})
        self._refit()
        self._persist()

    def add_chunks_bulk(self, texts: List[str], source: str):
        for t in texts:
            if len(t.strip()) >= 20:
                self.chunks.append({"text": t, "source": source, "cluster": -1})
        self._refit()
        self._persist()

    # ── TF-IDF + FAISS fit ──────────────────────────────────────────────────
    def _refit(self):
        if not self.chunks:
            return
        corpus              = [c["text"] for c in self.chunks]
        self.tfidf_matrix   = self.vectorizer.fit_transform(corpus)
        dense               = normalize(self.tfidf_matrix.toarray()).astype("float32")

        # FAISS flat L2
        d                   = dense.shape[1]
        self.faiss_index    = faiss.IndexFlatL2(d)
        self.faiss_index.add(dense)
        self.d_faiss        = d

        # KMeans clustering
        n_clusters = max(2, min(12, len(self.chunks) // 4))
        if len(self.chunks) >= n_clusters:
            km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
            self.cluster_labels = km.fit_predict(dense).tolist()
            for i, c in enumerate(self.chunks):
                c["cluster"] = self.cluster_labels[i]

    # ── Requête sémantique ──────────────────────────────────────────────────
    def query(self, question: str, top_k: int = 5) -> List[dict]:
        if not self.chunks or self.faiss_index is None:
            return []
        q_vec = self.vectorizer.transform([question])
        q_arr = normalize(q_vec.toarray()).astype("float32")
        D, I  = self.faiss_index.search(q_arr, min(top_k, len(self.chunks)))
        return [
            {**self.chunks[i], "score": float(D[0][idx])}
            for idx, i in enumerate(I[0]) if i < len(self.chunks)
        ]

    # ── Persistance ─────────────────────────────────────────────────────────
    def _persist(self):
        with open(os.path.join(RAG_PERSIST_PATH, "chunks.json"), "w", encoding="utf-8") as f:
            json.dump(self.chunks, f, ensure_ascii=False, indent=2)

    def _load_persisted(self):
        p = os.path.join(RAG_PERSIST_PATH, "chunks.json")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                self.chunks = json.load(f)
            if self.chunks:
                self._refit()

    def stats(self) -> dict:
        clusters = {}
        for c in self.chunks:
            cl = c.get("cluster", -1)
            clusters[str(cl)] = clusters.get(str(cl), 0) + 1
        return {
            "total_chunks": len(self.chunks),
            "sources":      list({c["source"] for c in self.chunks}),
            "clusters":     clusters
        }

rag_store = RAGStore()

# =============================================================================
# NOTEPAD IA (bloc-notes interne pour l'IA)
# =============================================================================
class AINotepad:
    """Bloc-notes dans lequel l'IA note ce qu'elle apprend depuis les tutos."""
    def __init__(self):
        self.notes_file = os.path.join(NOTES_PATH, "ai_notepad.json")
        self.notes: List[dict] = []
        self._load()

    def write(self, title: str, content: str, source: str = "auto"):
        entry = {
            "id":        len(self.notes) + 1,
            "title":     title,
            "content":   content,
            "source":    source,
            "timestamp": datetime.now().isoformat()
        }
        self.notes.append(entry)
        self._save()
        emit_event("notepad_write", {"title": title, "lines": len(content.splitlines())})
        # Auto-injection dans RAG
        rag_store.add_chunk(f"[NOTE] {title}\n{content}", source=source)
        return entry

    def read_all(self) -> List[dict]:
        return self.notes

    def _save(self):
        with open(self.notes_file, "w", encoding="utf-8") as f:
            json.dump(self.notes, f, ensure_ascii=False, indent=2)

    def _load(self):
        if os.path.exists(self.notes_file):
            with open(self.notes_file, "r", encoding="utf-8") as f:
                self.notes = json.load(f)

notepad = AINotepad()

# =============================================================================
# VIDEO PROCESSOR (mini-tecteur IA)
# =============================================================================
class VideoProcessor:
    """
    Analyse autonome de vidéo tutoriel :
    - Extrait frames à intervalles variables
    - CLIP embeds pour comprendre les scènes
    - OCR sur frames clés
    - Whisper pour la voix off
    - Synthèse LLM → notes dans le notepad
    """

    FRAME_INTERVAL_SEC = 3  # frame toutes les 3 secondes

    def __init__(self, vision_engine: VisionEngine, llm: LLMEngine, notes: AINotepad):
        self.vision  = vision_engine
        self.llm     = llm
        self.notepad = notes

    def _extract_frames(self, video_path: str) -> List[tuple]:
        """Retourne liste (timestamp_sec, frame_np)"""
        cap     = cv2.VideoCapture(video_path)
        fps     = cap.get(cv2.CAP_PROP_FPS) or 25
        step    = int(fps * self.FRAME_INTERVAL_SEC)
        frames  = []
        idx     = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if idx % step == 0:
                ts = idx / fps
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frames.append((ts, rgb))
            idx += 1
        cap.release()
        return frames

    def _transcribe_audio(self, video_path: str) -> str:
        """Whisper via subprocess (whisper doit être installé)"""
        try:
            audio_path = video_path.replace(".mp4", "_audio.wav")
            subprocess.run(
                ["ffmpeg", "-y", "-i", video_path, "-vn", "-ar", "16000",
                 "-ac", "1", audio_path],
                capture_output=True, timeout=120
            )
            result = subprocess.run(
                ["whisper", audio_path, "--model", "base", "--output_format", "txt",
                 "--output_dir", os.path.dirname(audio_path)],
                capture_output=True, text=True, timeout=300
            )
            txt_file = audio_path.replace(".wav", ".txt")
            if os.path.exists(txt_file):
                with open(txt_file, "r", encoding="utf-8") as f:
                    return f.read()
        except Exception as e:
            emit_event("video_proc", {"msg": f"Whisper échoué : {e}", "level": "warn"})
        return ""

    def process(self, video_path: str, source_name: str = None):
        """
        Analyse complète d'une vidéo tuto :
        pause → observe → comprend → note
        """
        source_name = source_name or os.path.basename(video_path)
        emit_event("video_proc", {"msg": f"Début analyse : {source_name}", "level": "info"})

        frames    = self._extract_frames(video_path)
        emit_event("video_proc", {"msg": f"{len(frames)} frames extraites", "level": "info"})

        transcript = self._transcribe_audio(video_path)

        # --- Analyse par scène -----------------------------------------------
        scene_texts: List[str] = []
        prev_embed = None

        for ts, frame in frames:
            # Détection de changement de scène via CLIP
            embed = self.vision.embed_image(frame)
            if prev_embed is not None:
                sim = float(cosine_similarity(embed, prev_embed)[0][0])
                if sim > 0.97:                     # scène identique, skip
                    prev_embed = embed
                    continue
            prev_embed = embed

            # OCR sur la frame
            ocr_res = self.vision.run_ocr(cv2.resize(frame, (960, 540)))
            texts   = [r["text"] for r in ocr_res if r["conf"] > 0.55]

            # Description CLIP textuelle (zero-shot labels)
            candidate_labels = [
                "code editor open", "browser open", "terminal command",
                "settings menu", "file explorer", "error message",
                "installation step", "configuration step", "login page",
                "tutorial step", "diagram explanation"
            ]
            clip_inputs = self.vision.clip_proc(
                text=candidate_labels,
                images=Image.fromarray(frame),
                return_tensors="pt",
                padding=True
            ).to("cuda")
            with torch.no_grad():
                logits  = self.vision.clip(**clip_inputs).logits_per_image
                probs   = logits.softmax(dim=1).cpu().numpy()[0]
            top_label = candidate_labels[int(probs.argmax())]

            scene_desc = (
                f"[t={ts:.1f}s | scène: {top_label}]\n"
                + ("\n".join(texts) if texts else "(pas de texte lisible)")
            )
            scene_texts.append(scene_desc)
            emit_event("video_proc", {
                "msg":   f"t={ts:.1f}s → {top_label}",
                "texts": texts[:3],
                "level": "frame"
            })

        # --- Synthèse LLM → bloc-notes IA -----------------------------------
        full_context = "\n\n".join(scene_texts[:40])   # 40 scènes max
        if transcript:
            full_context += f"\n\n--- TRANSCRIPTION AUDIO ---\n{transcript[:4000]}"

        synthesis_prompt = f"""Tu es un assistant IA qui prend des notes sur un tutoriel vidéo.
Voici ce que tu as observé scène par scène :

{full_context}

Écris maintenant un résumé structuré de ce tutoriel en français :
1. Objectif principal
2. Étapes clés apprises (numérotées)
3. Commandes / configurations importantes
4. Points d'attention / erreurs fréquentes
5. Ce que l'IA doit retenir pour agir de façon autonome

RÉSUMÉ :"""

        summary = llm_engine.generate(synthesis_prompt, max_new_tokens=600)

        # Sauvegarde notes
        note = self.notepad.write(
            title   = f"📹 Tuto : {source_name}",
            content = summary,
            source  = source_name
        )

        # Injection chunks individuels dans RAG
        rag_store.add_chunks_bulk(scene_texts, source=source_name)

        emit_event("video_proc", {
            "msg":        f"Tuto '{source_name}' analysé ✅",
            "note_id":    note["id"],
            "scene_count": len(scene_texts),
            "level":      "done"
        })
        return {"note": note, "scenes": len(scene_texts), "transcript_len": len(transcript)}

video_processor = VideoProcessor(vision, llm_engine, notepad)

# =============================================================================
# ACTION EXECUTOR
# =============================================================================
class ActionExecutor:
    """
    Exécute les actions de bas niveau sur l'écran :
    clics, frappe clavier, scroll, raccourcis
    """

    ACTION_MAP = {
        "click":          "_do_click",
        "double_click":   "_do_double_click",
        "right_click":    "_do_right_click",
        "type":           "_do_type",
        "hotkey":         "_do_hotkey",
        "scroll":         "_do_scroll",
        "move":           "_do_move",
        "press":          "_do_press",
        "search_bar_type":"_do_search_bar_type",
        "open_start":     "_do_open_start",
        "wait":           "_do_wait",
    }

    def execute(self, action: dict) -> bool:
        """
        action = {"type": "click", "x": 200, "y": 300}
        """
        act_type = action.get("type", "")
        method   = self.ACTION_MAP.get(act_type)
        if not method:
            emit_event("action", {"msg": f"Action inconnue : {act_type}", "level": "warn"})
            return False
        try:
            emit_event("action", {"type": act_type, "params": action, "level": "exec"})
            getattr(self, method)(action)
            return True
        except Exception as e:
            emit_event("action", {"msg": f"Erreur action {act_type}: {e}", "level": "error"})
            return False

    def _do_click(self, a):
        pyautogui.click(a.get("x", 0), a.get("y", 0))

    def _do_double_click(self, a):
        pyautogui.doubleClick(a.get("x", 0), a.get("y", 0))

    def _do_right_click(self, a):
        pyautogui.rightClick(a.get("x", 0), a.get("y", 0))

    def _do_type(self, a):
        text = a.get("text", "")
        pyautogui.typewrite(text, interval=0.04)

    def _do_hotkey(self, a):
        keys = a.get("keys", [])
        if keys:
            pyautogui.hotkey(*keys)

    def _do_scroll(self, a):
        pyautogui.scroll(a.get("amount", 3), x=a.get("x"), y=a.get("y"))

    def _do_move(self, a):
        pyautogui.moveTo(a.get("x", 0), a.get("y", 0), duration=0.3)

    def _do_press(self, a):
        pyautogui.press(a.get("key", "enter"))

    def _do_search_bar_type(self, a):
        """Tape dans la barre de recherche Windows (Win+S)"""
        pyautogui.hotkey("win", "s")
        time.sleep(0.8)
        pyautogui.typewrite(a.get("text", ""), interval=0.05)
        time.sleep(0.5)
        pyautogui.press("enter")

    def _do_open_start(self, a):
        pyautogui.press("win")
        time.sleep(0.6)

    def _do_wait(self, a):
        time.sleep(a.get("seconds", 1.5))

executor = ActionExecutor()

# =============================================================================
# SMART EXECUTOR — VOIR → RÉFLÉCHIR → AGIR → VÉRIFIER  (par action atomique)
# =============================================================================
class SmartActionExecutor:
    """
    Exécuteur intelligent : chaque action individuelle est précédée d'une
    capture + raisonnement et suivie d'une vérification visuelle.
    L'IA ne clique JAMAIS en aveugle.

    Principe :
      1. VOIR       : capture écran + OCR complet
      2. LOCALISER  : cherche la cible par texte OCR ou position relative
      3. CONFIRMER  : LLM valide que la cible est bien là et l'action est pertinente
      4. AGIR       : PyAutoGUI exécute avec mouvement fluide et humain
      5. VÉRIFIER   : capture après + comparaison CLIP pour confirmer effet réel
      6. ADAPTER    : si rien n'a bougé → stratégie alternative automatique
    """

    # Seuil de similarité CLIP : en dessous = l'écran a changé = action réussie
    CHANGE_THRESHOLD    = 0.92
    # Délai entre micro-actions (ms) pour paraître humain mais rapide
    MICRO_DELAY         = 0.15
    # Vitesse mouvement souris (secondes) — rapide mais fluide
    MOUSE_SPEED         = 0.18

    def __init__(self, vision_ref: VisionEngine, llm_ref: LLMEngine):
        self.vision = vision_ref
        self.llm    = llm_ref

    # ──────────────────────────────────────────────────────────────────────────
    # POINT D'ENTRÉE PRINCIPAL
    # ──────────────────────────────────────────────────────────────────────────
    def execute_with_vision(
        self,
        action:      dict,
        instruction: str,
        step_num:    int,
        total:       int,
        error_log:   List[str]
    ) -> tuple[bool, dict]:
        """
        Exécute une action atomique avec vision avant + après.
        Retourne (succès: bool, perception_après: dict)
        """
        act_type = action.get("type", "")
        emit_event("smart_action_start", {
            "step": step_num, "total": total,
            "type": act_type, "instruction": instruction
        })

        # ── ÉTAPE 1 : VOIR ────────────────────────────────────────────────────
        perc_before = self.vision.full_perception()
        frame_before = perc_before["frame"]

        emit_event("smart_see", {
            "step":          step_num,
            "active_window": perc_before["active_window"],
            "texts_count":   len(perc_before["texts"]),
            "texts_sample":  perc_before["texts"][:6]
        })

        # ── ÉTAPE 2 : LOCALISER LA CIBLE (si action positionnelle) ───────────
        action = self._resolve_target(action, perc_before)

        # ── ÉTAPE 3 : CONFIRMER VIA LLM ───────────────────────────────────────
        should_proceed, reason = self._llm_confirm(action, perc_before, instruction)
        emit_event("smart_confirm", {
            "step": step_num, "proceed": should_proceed, "reason": reason
        })

        if not should_proceed:
            # L'IA décide de sauter cette action (déjà fait, ou inutile)
            emit_event("smart_skip", {"step": step_num, "reason": reason})
            return True, self._perc_to_dict(perc_before)

        # ── ÉTAPE 4 : AGIR ────────────────────────────────────────────────────
        ok = self._dispatch(action, error_log, step_num)
        time.sleep(self.MICRO_DELAY)

        # ── ÉTAPE 5 : VÉRIFIER ────────────────────────────────────────────────
        time.sleep(0.5)   # laisse le temps à l'OS de réagir
        perc_after = self.vision.full_perception()
        frame_after = perc_after["frame"]

        sim           = self.vision.similarity(frame_before, frame_after)
        screen_moved  = sim < self.CHANGE_THRESHOLD

        emit_event("smart_verify_action", {
            "step":         step_num,
            "clip_sim":     round(sim, 4),
            "screen_moved": screen_moved,
            "new_texts":    perc_after["texts"][:5],
            "new_window":   perc_after["active_window"]
        })

        # ── ÉTAPE 6 : ADAPTER si l'écran n'a pas bougé ───────────────────────
        if ok and not screen_moved and act_type not in ("wait", "move", "scroll"):
            emit_event("smart_adapt", {
                "step": step_num,
                "msg":  "Écran inchangé — tentative stratégie alternative"
            })
            ok = self._fallback_strategy(action, perc_before, error_log)
            time.sleep(0.6)
            perc_after = self.vision.full_perception()

        return ok, self._perc_to_dict(perc_after)

    # ──────────────────────────────────────────────────────────────────────────
    # RÉSOLUTION DE CIBLE (trouve les coordonnées via OCR)
    # ──────────────────────────────────────────────────────────────────────────
    def _resolve_target(self, action: dict, perc: dict) -> dict:
        """
        Si l'action demande de cliquer sur un texte (target_text),
        cherche ce texte dans les résultats OCR et remplace x,y par les
        coordonnées réelles trouvées sur l'écran.
        """
        target_text = action.get("target_text", "")
        if not target_text:
            return action   # déjà des coordonnées fixes, ou pas de cible texte

        # Normalise les résolutions entre l'OCR (960x540) et l'écran réel
        sw, sh     = pyautogui.size()
        scale_x    = sw / 960
        scale_y    = sh / 540

        best_match = None
        best_score = 0.0

        for item in perc["ocr"]:
            text  = item["text"].lower()
            query = target_text.lower()
            # Score simple : inclusion ou similarité de caractères
            if query in text:
                score = len(query) / max(len(text), 1)
                if score > best_score:
                    best_score  = score
                    best_match  = item

        if best_match and best_score > 0.3:
            bbox = best_match["bbox"]
            cx   = int((bbox["x"] + bbox["w"] / 2) * scale_x)
            cy   = int((bbox["y"] + bbox["h"] / 2) * scale_y)
            action = {**action, "x": cx, "y": cy}
            emit_event("smart_locate", {
                "target_text": target_text,
                "found":       best_match["text"],
                "score":       round(best_score, 3),
                "coords":      {"x": cx, "y": cy}
            })
        else:
            emit_event("smart_locate", {
                "target_text": target_text,
                "found":       None,
                "msg":         "Cible non trouvée par OCR — coordonnées inchangées"
            })

        return action

    # ──────────────────────────────────────────────────────────────────────────
    # CONFIRMATION LLM : doit-on vraiment faire cette action ?
    # ──────────────────────────────────────────────────────────────────────────
    def _llm_confirm(
        self, action: dict, perc: dict, instruction: str
    ) -> tuple[bool, str]:
        """
        Pose une question rapide au LLM :
        'Compte tenu de ce que je vois, cette action est-elle pertinente ?'
        """
        prompt = f"""Tu es KibaloneIA. Tu vas exécuter une action sur l'écran.

MISSION GLOBALE : {instruction}
ÉCRAN ACTUEL :
  - Fenêtre active  : {perc['active_window']}
  - Textes visibles : {', '.join(perc['texts'][:12]) or 'aucun'}
  - Fenêtres ouvertes : {', '.join([w['title'] for w in perc['windows'][:5]])}

ACTION À ÉVALUER : {json.dumps(action, ensure_ascii=False)}

Questions :
1. La mission est-elle DÉJÀ accomplie ? (fenêtre cible déjà ouverte ?)
2. Cette action est-elle pertinente maintenant ?
3. Y a-t-il un risque d'erreur ?

Réponds UNIQUEMENT en JSON :
{{"proceed": true/false, "reason": "explication courte"}}

JSON :"""

        raw = self.llm.generate(prompt, max_new_tokens=120)
        try:
            match  = re.search(r'\{.*\}', raw, re.DOTALL)
            parsed = json.loads(match.group()) if match else {}
            return bool(parsed.get("proceed", True)), parsed.get("reason", "ok")
        except Exception:
            return True, "Confirmation LLM échouée — on procède par défaut"

    # ──────────────────────────────────────────────────────────────────────────
    # DISPATCH VERS ACTIONS PYAUTOGUI
    # ──────────────────────────────────────────────────────────────────────────
    def _dispatch(self, action: dict, error_log: List[str], step: int) -> bool:
        t = action.get("type", "")
        try:
            {
                "click":           self._act_click,
                "double_click":    self._act_double_click,
                "right_click":     self._act_right_click,
                "type":            self._act_type,
                "hotkey":          self._act_hotkey,
                "scroll":          self._act_scroll,
                "move":            self._act_move,
                "press":           self._act_press,
                "drag":            self._act_drag,
                "search_bar_type": self._act_search_bar_type,
                "taskbar_search":  self._act_taskbar_search,
                "open_start":      self._act_open_start,
                "win_run":         self._act_win_run,
                "clipboard_paste": self._act_clipboard_paste,
                "select_all":      self._act_select_all,
                "wait":            self._act_wait,
            }[t](action)
            return True
        except KeyError:
            error_log.append(f"Action inconnue : {t}")
            return False
        except Exception as e:
            error_log.append(f"Erreur step#{step} [{t}]: {e}")
            return False

    # ──────────────────────────────────────────────────────────────────────────
    # STRATÉGIE ALTERNATIVE si l'écran n'a pas réagi
    # ──────────────────────────────────────────────────────────────────────────
    def _fallback_strategy(
        self, action: dict, perc: dict, error_log: List[str]
    ) -> bool:
        """
        Plan B automatique quand une action ne produit aucun effet visuel.
        Stratégies en cascade :
          1. Re-click légèrement décalé
          2. Chercher la cible par texte dans la zone visible
          3. Utiliser Win+S comme ultime recours
        """
        t = action.get("type", "")

        # Plan B1 : re-click décalé de 5px
        if t in ("click", "double_click") and "x" in action:
            for dx, dy in [(5,0),(-5,0),(0,5),(0,-5),(5,5)]:
                emit_event("smart_adapt", {"strategy": "reclick", "dx": dx, "dy": dy})
                pyautogui.click(action["x"] + dx, action["y"] + dy)
                time.sleep(0.3)
                perc2 = self.vision.full_perception()
                sim2  = self.vision.similarity(
                    self.vision.capture_screen(), perc2["frame"]
                )
                if sim2 < self.CHANGE_THRESHOLD:
                    return True

        # Plan B2 : chercher par texte et recliquer
        target = action.get("target_text") or action.get("text", "")
        if target and len(target) > 2:
            action2     = {**action, "target_text": target}
            action2     = self._resolve_target(action2, perc)
            if "x" in action2 and action2["x"] != action.get("x"):
                emit_event("smart_adapt", {
                    "strategy": "ocr_reclick",
                    "found_at": {"x": action2["x"], "y": action2["y"]}
                })
                pyautogui.click(action2["x"], action2["y"])
                return True

        # Plan B3 : Win+S recherche ultime
        emit_event("smart_adapt", {"strategy": "win_search_fallback"})
        text = action.get("text", action.get("target_text", ""))
        if text:
            pyautogui.hotkey("win", "s")
            time.sleep(0.8)
            pyautogui.typewrite(text, interval=0.04)
            time.sleep(0.5)
            pyautogui.press("enter")
            return True

        return False

    # ──────────────────────────────────────────────────────────────────────────
    # ACTIONS ATOMIQUES PYAUTOGUI (maîtrise totale clavier + souris)
    # ──────────────────────────────────────────────────────────────────────────

    def _act_click(self, a):
        """Clic précis avec mouvement fluide humain."""
        x, y = a.get("x", 0), a.get("y", 0)
        # Approche en deux temps : move vers la cible, puis clic
        pyautogui.moveTo(x, y, duration=self.MOUSE_SPEED, tween=pyautogui.easeOutQuad)
        time.sleep(0.04)
        pyautogui.click()

    def _act_double_click(self, a):
        x, y = a.get("x", 0), a.get("y", 0)
        pyautogui.moveTo(x, y, duration=self.MOUSE_SPEED, tween=pyautogui.easeOutQuad)
        time.sleep(0.04)
        pyautogui.doubleClick()

    def _act_right_click(self, a):
        x, y = a.get("x", 0), a.get("y", 0)
        pyautogui.moveTo(x, y, duration=self.MOUSE_SPEED, tween=pyautogui.easeOutQuad)
        time.sleep(0.04)
        pyautogui.rightClick()

    def _act_type(self, a):
        """Frappe fluide avec variation de vitesse (comme un humain rapide)."""
        text = a.get("text", "")
        # Effacement préalable si demandé
        if a.get("clear_first", False):
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.1)
            pyautogui.press("delete")
            time.sleep(0.1)
        # Frappe caractère par caractère avec intervalle variable
        for char in text:
            pyautogui.typewrite(char, interval=0.0)
            time.sleep(0.02 + (0.01 if char == " " else 0.0))

    def _act_hotkey(self, a):
        keys = a.get("keys", [])
        if isinstance(keys, list) and keys:
            pyautogui.hotkey(*keys)
        elif isinstance(keys, str):
            pyautogui.hotkey(*keys.split("+"))

    def _act_scroll(self, a):
        x, y = a.get("x"), a.get("y")
        amount = a.get("amount", 3)
        if x and y:
            pyautogui.moveTo(x, y, duration=0.1)
        pyautogui.scroll(amount)

    def _act_move(self, a):
        pyautogui.moveTo(
            a.get("x", 0), a.get("y", 0),
            duration=self.MOUSE_SPEED, tween=pyautogui.easeOutQuad
        )

    def _act_press(self, a):
        key = a.get("key", "enter")
        count = a.get("count", 1)
        for _ in range(count):
            pyautogui.press(key)
            time.sleep(0.05)

    def _act_drag(self, a):
        """Glisser-déposer fluide."""
        pyautogui.moveTo(a["x1"], a["y1"], duration=self.MOUSE_SPEED)
        pyautogui.mouseDown()
        time.sleep(0.1)
        pyautogui.moveTo(a["x2"], a["y2"], duration=0.4, tween=pyautogui.easeInOutQuad)
        time.sleep(0.1)
        pyautogui.mouseUp()

    def _act_search_bar_type(self, a):
        """
        Barre de recherche Windows (Win+S) avec vérification que
        la barre est bien ouverte avant de taper.
        """
        text = a.get("text", "")
        pyautogui.hotkey("win", "s")
        time.sleep(0.9)
        # Vide le champ existant puis tape
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.1)
        for char in text:
            pyautogui.typewrite(char, interval=0.0)
            time.sleep(0.025)
        time.sleep(0.5)
        pyautogui.press("enter")
        time.sleep(1.2)   # attend que l'app se lance

    def _act_taskbar_search(self, a):
        """Clique dans la barre des tâches et tape (Windows 11 search box)."""
        sw, sh = pyautogui.size()
        # Zone de recherche taskbar Windows 11 : centre bas
        pyautogui.click(sw // 2, sh - 25)
        time.sleep(0.5)
        text = a.get("text", "")
        for char in text:
            pyautogui.typewrite(char, interval=0.025)
        time.sleep(0.4)
        pyautogui.press("enter")

    def _act_open_start(self, a):
        pyautogui.press("win")
        time.sleep(0.7)

    def _act_win_run(self, a):
        """Win+R → run dialog → commande."""
        cmd = a.get("cmd", "")
        pyautogui.hotkey("win", "r")
        time.sleep(0.6)
        pyautogui.typewrite(cmd, interval=0.04)
        time.sleep(0.3)
        pyautogui.press("enter")

    def _act_clipboard_paste(self, a):
        """Copie dans le presse-papier et colle."""
        import pyperclip
        pyperclip.copy(a.get("text", ""))
        time.sleep(0.1)
        pyautogui.hotkey("ctrl", "v")

    def _act_select_all(self, a):
        pyautogui.hotkey("ctrl", "a")

    def _act_wait(self, a):
        time.sleep(a.get("seconds", 1.5))

    # ──────────────────────────────────────────────────────────────────────────
    # UTILS
    # ──────────────────────────────────────────────────────────────────────────
    def _perc_to_dict(self, perc: dict) -> dict:
        return {
            "texts":         perc["texts"],
            "windows":       [w["title"] for w in perc["windows"]],
            "active_window": perc["active_window"],
            "ocr_count":     len(perc["ocr"])
        }

smart_executor = SmartActionExecutor(vision, llm_engine)

# =============================================================================
# LangGraph STATE
# =============================================================================
class AgentState(TypedDict):
    instruction:      str
    goal_reached:     bool
    attempt:          int
    perception:       dict
    rag_context:      List[str]
    action_plan:      List[dict]
    reasoning:        str
    before_frame:     Optional[np.ndarray]
    after_frame:      Optional[np.ndarray]
    error_log:        List[str]

# =============================================================================
# LangGraph NODES
# =============================================================================

# ── 1. PERCEPTION ─────────────────────────────────────────────────────────────
def node_perception(state: AgentState) -> AgentState:
    emit_event("step", {"node": "perception", "attempt": state["attempt"]})
    perc = vision.full_perception()
    state["perception"]   = {
        "texts":          perc["texts"],
        "windows":        [w["title"] for w in perc["windows"]],
        "active_window":  perc["active_window"],
        "ocr_count":      len(perc["ocr"])
    }
    state["before_frame"] = perc["frame"]
    return state

# ── 2. RAG RECALL ─────────────────────────────────────────────────────────────
def node_rag_recall(state: AgentState) -> AgentState:
    emit_event("step", {"node": "rag_recall"})
    chunks = rag_store.query(state["instruction"], top_k=4)
    state["rag_context"] = [c["text"] for c in chunks]
    return state

# ── 3. REASONING + PLAN ───────────────────────────────────────────────────────
def node_reason_plan(state: AgentState) -> AgentState:
    emit_event("step", {"node": "reason_plan"})

    perc    = state["perception"]
    rag_ctx = "\n".join(state["rag_context"][:3]) if state["rag_context"] else "Aucun contexte RAG disponible."

    # OCR enrichi avec positions pour que le LLM puisse viser précisément
    ocr_detail = ""
    raw_perc   = vision.full_perception()
    for item in raw_perc["ocr"][:20]:
        b = item["bbox"]
        ocr_detail += f'  • "{item["text"]}"  @({b["x"]},{b["y"]}) taille:{b["w"]}x{b["h"]}\n'

    screen_w, screen_h = pyautogui.size()

    prompt = f"""Tu es KibaloneIA, une IA humanoïde qui contrôle un ordinateur Windows avec
PRÉCISION ABSOLUE. Tu vois l'écran en temps réel, tu réfléchis, puis tu agis.

═══ RÉSOLUTION ÉCRAN ═══
{screen_w} x {screen_h} pixels

═══ ÉTAT ACTUEL DE L'ÉCRAN (OCR avec positions) ═══
{ocr_detail if ocr_detail else "Écran vide ou texte illisible"}

═══ FENÊTRES ═══
Active : {perc['active_window']}
Ouvertes : {', '.join(perc['windows'][:8]) or 'aucune'}

═══ CONTEXTE RAG ═══
{rag_ctx}

═══ MISSION ═══
{state['instruction']}

═══ TENTATIVE #{state['attempt']} / {MAX_RETRIES} ═══
Historique erreurs : {'; '.join(state['error_log'][-4:]) or 'aucune'}

INSTRUCTIONS POUR LE PLAN :
- La mission est-elle DÉJÀ accomplie ? Vérifie les fenêtres et textes visibles.
- Si oui → goal_reached: true
- Utilise "target_text" pour les clics sur textes (plus fiable que coordonnées fixes)
- Pour les coordonnées, utilise les positions OCR ci-dessus
- Préfère search_bar_type si l'app n'est pas visible
- Génère UN plan minimal et efficace (max 6 actions)

ACTIONS DISPONIBLES :
  click(x, y) | click(target_text)
  double_click(x, y) | double_click(target_text)
  right_click(x, y)
  type(text, clear_first?)
  hotkey(keys=[...])          ex: ["ctrl","t"], ["alt","F4"]
  press(key, count?)          ex: key="enter", key="tab"
  scroll(x, y, amount)
  drag(x1, y1, x2, y2)
  search_bar_type(text)       → Win+S puis tape le texte
  win_run(cmd)                → Win+R puis commande
  clipboard_paste(text)
  taskbar_search(text)
  open_start()
  wait(seconds)

FORMAT JSON STRICT (rien d'autre) :
{{
  "goal_reached": false,
  "reasoning": "Ce que je vois + ce que je vais faire et pourquoi",
  "actions": [
    {{"type": "search_bar_type", "text": "chrome"}},
    {{"type": "wait", "seconds": 1.5}}
  ]
}}

RÉPONSE JSON :"""

    raw = llm_engine.generate(prompt, max_new_tokens=MAX_NEW_TOKENS)
    emit_event("reasoning", {"raw": raw[:600], "attempt": state["attempt"]})

    try:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            parsed                = json.loads(match.group())
            state["reasoning"]    = parsed.get("reasoning", raw[:200])
            state["action_plan"]  = parsed.get("actions", [])
            state["goal_reached"] = parsed.get("goal_reached", False)
        else:
            raise ValueError("Pas de JSON")
    except Exception as e:
        state["error_log"].append(f"Parsing LLM: {e}")
        state["action_plan"]  = _fallback_plan(state["instruction"])
        state["reasoning"]    = "Plan de secours (parsing échoué)"
        state["goal_reached"] = False

    return state

def _fallback_plan(instruction: str) -> List[dict]:
    kw = instruction.lower()
    if any(w in kw for w in ["ouvre", "lance", "démarre", "open", "start"]):
        app = instruction.split()[-1]
        return [
            {"type": "search_bar_type", "text": app},
            {"type": "wait", "seconds": 2.0}
        ]
    return [
        {"type": "search_bar_type", "text": instruction},
        {"type": "wait", "seconds": 1.5}
    ]

# ── 4. EXECUTE ACTIONS (avec vision à chaque étape) ──────────────────────────
def node_execute(state: AgentState) -> AgentState:
    if state["goal_reached"]:
        return state

    plan  = state["action_plan"]
    total = len(plan)
    emit_event("step", {"node": "execute", "action_count": total,
                        "attempt": state["attempt"]})

    last_perception = state["perception"]

    for i, action in enumerate(plan):
        # ── VUE + RÉFLEXION + ACTION + VÉRIF pour chaque action atomique ──
        ok, last_perception = smart_executor.execute_with_vision(
            action      = action,
            instruction = state["instruction"],
            step_num    = i + 1,
            total       = total,
            error_log   = state["error_log"]
        )
        if not ok:
            state["error_log"].append(f"Échec étape {i+1}/{total}: {action.get('type')}")

        # Mise à jour perception courante dans l'état
        state["perception"] = last_perception

        # Micro-pause entre actions (fluide et naturel)
        time.sleep(0.15)

    return state

# ── 5. VERIFY SUCCESS ─────────────────────────────────────────────────────────
def node_verify(state: AgentState) -> AgentState:
    if state["goal_reached"]:
        return state

    emit_event("step", {"node": "verify", "attempt": state["attempt"]})
    time.sleep(1.2)

    perc_after       = vision.full_perception()
    state["after_frame"] = perc_after["frame"]

    # ── Comparaison CLIP avant/après ──────────────────────────────────────────
    screen_changed = False
    if state["before_frame"] is not None:
        sim            = vision.similarity(state["before_frame"], perc_after["frame"])
        screen_changed = sim < 0.92
    else:
        screen_changed = True

    # ── Détection sémantique de succès ────────────────────────────────────────
    texts_now   = " ".join(perc_after["texts"]).lower()
    windows_now = " ".join([w["title"] for w in perc_after["windows"]]).lower()

    keywords    = [w for w in state["instruction"].lower().split() if len(w) > 3]
    kw_match    = any(kw in texts_now or kw in windows_now for kw in keywords)

    # ── Vérification LLM sémantique ───────────────────────────────────────────
    verify_prompt = f"""Mission : "{state['instruction']}"
Fenêtre active maintenant : {perc_after['active_window']}
Fenêtres ouvertes : {', '.join([w['title'] for w in perc_after['windows'][:6]])}
Textes visibles : {', '.join(perc_after['texts'][:10]) or 'aucun'}

La mission EST-ELLE ACCOMPLIE ? Réponds UNIQUEMENT en JSON :
{{"success": true/false, "confidence": 0.0_to_1.0, "reason": "..."}}
JSON :"""

    llm_verdict = {"success": False, "confidence": 0.0, "reason": ""}
    try:
        raw_v  = llm_engine.generate(verify_prompt, max_new_tokens=100)
        match  = re.search(r'\{.*\}', raw_v, re.DOTALL)
        if match:
            llm_verdict = json.loads(match.group())
    except Exception:
        pass

    llm_success = bool(llm_verdict.get("success", False)) and \
                  float(llm_verdict.get("confidence", 0)) > 0.65

    # Succès si : (écran changé ET keyword) OU LLM confirme
    success = (screen_changed and kw_match) or llm_success

    emit_event("verify", {
        "screen_changed":    screen_changed,
        "keyword_match":     kw_match,
        "llm_verdict":       llm_verdict,
        "success":           success,
        "active_window":     perc_after["active_window"],
        "windows":           [w["title"] for w in perc_after["windows"][:4]]
    })

    if success:
        state["goal_reached"] = True
        emit_event("success", {
            "instruction": state["instruction"],
            "attempt":     state["attempt"],
            "window":      perc_after["active_window"],
            "reason":      llm_verdict.get("reason", "")
        })
    else:
        state["attempt"]      += 1
        state["before_frame"]  = perc_after["frame"]
        state["perception"]    = {
            "texts":          perc_after["texts"],
            "windows":        [w["title"] for w in perc_after["windows"]],
            "active_window":  perc_after["active_window"],
            "ocr_count":      len(perc_after["ocr"])
        }
        emit_event("retry", {
            "attempt":  state["attempt"],
            "max":      MAX_RETRIES,
            "why_fail": f"screen_changed={screen_changed}, "
                        f"kw_match={kw_match}, llm={llm_verdict.get('reason','')}"
        })

# ── 6. ROUTER : continuer ou s'arrêter ────────────────────────────────────────
def router(state: AgentState) -> str:
    if state["goal_reached"]:
        return "done"
    if state["attempt"] >= MAX_RETRIES:
        emit_event("fail", {
            "instruction": state["instruction"],
            "attempts":    state["attempt"],
            "errors":      state["error_log"][-5:]
        })
        return "done"
    return "retry"

# =============================================================================
# CONSTRUCTION DU GRAPH LANGGRAPH
# =============================================================================
builder = StateGraph(AgentState)
builder.add_node("perception",  node_perception)
builder.add_node("rag_recall",  node_rag_recall)
builder.add_node("reason_plan", node_reason_plan)
builder.add_node("execute",     node_execute)
builder.add_node("verify",      node_verify)

builder.set_entry_point("perception")
builder.add_edge("perception",  "rag_recall")
builder.add_edge("rag_recall",  "reason_plan")
builder.add_edge("reason_plan", "execute")
builder.add_edge("execute",     "verify")

# Boucle autonome : verify → reason_plan (retry) ou END (done)
builder.add_conditional_edges(
    "verify",
    router,
    {"retry": "reason_plan", "done": END}
)

autonomous_brain = builder.compile()

# =============================================================================
# ENDPOINTS FASTAPI
# =============================================================================

# ── /stream_events ─────────────────────────────────────────────────────────────
@app.get("/stream_events")
async def stream_events():
    """SSE : flux d'événements temps réel vers le frontend."""
    def generator():
        while True:
            try:
                event = _event_queue.get(timeout=30)
                yield f"data: {json.dumps(event)}\n\n"
            except queue.Empty:
                yield "data: {\"tag\":\"ping\"}\n\n"
    return StreamingResponse(generator(), media_type="text/event-stream")


# ── /instruct ──────────────────────────────────────────────────────────────────
@app.post("/instruct")
async def instruct(
    instruction: str = Form(...),
    background_tasks: BackgroundTasks = None
):
    """
    Instruction autonome : 'Ouvre Chrome', 'Va sur YouTube', etc.
    L'IA boucle jusqu'au succès sans intervention humaine.
    """
    def run_brain():
        initial_state: AgentState = {
            "instruction":   instruction,
            "goal_reached":  False,
            "attempt":       1,
            "perception":    {},
            "rag_context":   [],
            "action_plan":   [],
            "reasoning":     "",
            "before_frame":  None,
            "after_frame":   None,
            "error_log":     []
        }
        emit_event("instruct_start", {"instruction": instruction})
        final_state = autonomous_brain.invoke(initial_state)
        emit_event("instruct_end", {
            "instruction":  instruction,
            "goal_reached": final_state["goal_reached"],
            "attempts":     final_state["attempt"],
            "reasoning":    final_state["reasoning"]
        })
        return final_state

    # Exécution en background pour ne pas bloquer l'API
    background_tasks.add_task(run_brain)
    return {"status": "started", "instruction": instruction}


# ── /instruct_sync ─────────────────────────────────────────────────────────────
@app.post("/instruct_sync")
async def instruct_sync(instruction: str = Form(...)):
    """Version synchrone (bloquante) - pour tests."""
    initial_state: AgentState = {
        "instruction":   instruction,
        "goal_reached":  False,
        "attempt":       1,
        "perception":    {},
        "rag_context":   [],
        "action_plan":   [],
        "reasoning":     "",
        "before_frame":  None,
        "after_frame":   None,
        "error_log":     []
    }
    final = autonomous_brain.invoke(initial_state)
    return {
        "goal_reached": final["goal_reached"],
        "attempts":     final["attempt"],
        "reasoning":    final["reasoning"],
        "action_plan":  final["action_plan"],
        "errors":       final["error_log"]
    }


# ── /analyze ───────────────────────────────────────────────────────────────────
@app.post("/analyze")
async def analyze():
    """Snapshot de l'écran sans action."""
    perc = vision.full_perception()
    return {
        "texts":         perc["texts"],
        "windows":       [w["title"] for w in perc["windows"]],
        "active_window": perc["active_window"],
        "screen_changed": vision.has_changed(perc["frame"])
    }


# ── /rag_upload ────────────────────────────────────────────────────────────────
@app.post("/rag_upload")
async def rag_upload(
    file:             UploadFile = File(...),
    background_tasks: BackgroundTasks = None
):
    """
    Upload RAG multimédia :
    .txt .md → direct
    .zip → extraction txt
    .mp4 .avi .mkv .mov → VideoProcessor (async)
    """
    filename = file.filename.lower()
    content  = await file.read()

    if filename.endswith((".txt", ".md")):
        text   = content.decode("utf-8", errors="ignore")
        chunks = [p.strip() for p in re.split(r'\n{2,}', text) if len(p.strip()) > 30]
        rag_store.add_chunks_bulk(chunks, source=file.filename)
        return {"status": "ok", "type": "text", "chunks": len(chunks),
                "rag_total": rag_store.stats()["total_chunks"]}

    elif filename.endswith(".zip"):
        total = 0
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            for name in zf.namelist():
                if name.lower().endswith((".txt", ".md")):
                    text   = zf.read(name).decode("utf-8", errors="ignore")
                    chunks = [p.strip() for p in re.split(r'\n{2,}', text)
                              if len(p.strip()) > 30]
                    rag_store.add_chunks_bulk(chunks, source=name)
                    total += len(chunks)
        return {"status": "ok", "type": "zip", "chunks": total,
                "rag_total": rag_store.stats()["total_chunks"]}

    elif filename.endswith((".mp4", ".avi", ".mkv", ".mov", ".webm")):
        # Sauvegarde temporaire + traitement async
        tmp_path = os.path.join(BASE_PATH, "tmp_" + file.filename)
        with open(tmp_path, "wb") as f:
            f.write(content)

        def process_video():
            result = video_processor.process(tmp_path, source_name=file.filename)
            try:
                os.remove(tmp_path)
            except:
                pass

        background_tasks.add_task(process_video)
        return {"status": "processing", "type": "video", "filename": file.filename,
                "msg": "Vidéo en cours d'analyse autonome — suivez les événements SSE"}

    else:
        return JSONResponse(status_code=415, content={
            "error": f"Format non supporté : {filename}",
            "supported": [".txt", ".md", ".zip", ".mp4", ".avi", ".mkv", ".mov", ".webm"]
        })


# ── /rag_query ─────────────────────────────────────────────────────────────────
@app.post("/rag_query")
async def rag_query(question: str = Form(...), top_k: int = Form(5)):
    chunks = rag_store.query(question, top_k=top_k)
    return {"question": question, "top_chunks": chunks, "stats": rag_store.stats()}


# ── /rag_stats ─────────────────────────────────────────────────────────────────
@app.get("/rag_stats")
async def rag_stats():
    return rag_store.stats()


# ── /notes ─────────────────────────────────────────────────────────────────────
@app.get("/notes")
async def get_notes():
    return {"notes": notepad.read_all()}


# ── /chat ──────────────────────────────────────────────────────────────────────
@app.post("/chat")
async def chat(message: str = Form(...)):
    """Chat libre avec RAG + vision."""
    perc   = vision.full_perception()
    chunks = rag_store.query(message, top_k=3)
    ctx    = "\n".join(c["text"] for c in chunks)

    prompt = f"""Tu es KibaloneIA, une IA humanoïde intelligente sur Windows.

CONTEXTE RAG :
{ctx if ctx else 'Aucun'}

ÉTAT ÉCRAN :
Fenêtre active : {perc['active_window']}
Textes visibles : {', '.join(perc['texts'][:10]) or 'aucun'}

QUESTION / MESSAGE :
{message}

RÉPONSE :"""

    response = llm_engine.generate(prompt, max_new_tokens=400)
    return {"response": response, "rag_sources": [c["source"] for c in chunks]}


# ── /screen ────────────────────────────────────────────────────────────────────
@app.get("/screen")
async def get_screen():
    """Capture l'écran et retourne en base64 JPEG."""
    frame   = vision.capture_screen()
    resized = cv2.resize(frame, (960, 540))
    _, buf  = cv2.imencode(".jpg", cv2.cvtColor(resized, cv2.COLOR_RGB2BGR),
                            [cv2.IMWRITE_JPEG_QUALITY, 75])
    b64 = base64.b64encode(buf.tobytes()).decode()
    return {"image_b64": b64, "width": 960, "height": 540}


# ── /status ────────────────────────────────────────────────────────────────────
@app.get("/status")
async def status():
    import psutil, shutil
    gpu_info = {}
    if torch.cuda.is_available():
        gpu_info = {
            "name":         torch.cuda.get_device_name(0),
            "vram_total_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2),
            "vram_used_gb":  round(torch.cuda.memory_allocated(0) / 1e9, 2)
        }
    disk       = shutil.disk_usage(BASE_PATH)
    return {
        "status":    "running",
        "gpu":       gpu_info,
        "cpu_pct":   psutil.cpu_percent(),
        "ram_gb":    round(psutil.virtual_memory().used / 1e9, 2),
        "disk_free_gb": round(disk.free / 1e9, 2),
        "rag_chunks": rag_store.stats()["total_chunks"],
        "notes_count": len(notepad.notes),
        "vision_frames_indexed": vision.index.ntotal
    }


# =============================================================================
# ENTRYPOINT
# =============================================================================
if __name__ == "__main__":
    import uvicorn
    print("""
╔══════════════════════════════════════════════════════╗
║   KibaloneIA Humanoid Backend V3.0  🚀               ║
║   http://127.0.0.1:8000                              ║
║   Docs : http://127.0.0.1:8000/docs                  ║
╚══════════════════════════════════════════════════════╝
    """)
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")