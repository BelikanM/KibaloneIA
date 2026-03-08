"""
╔══════════════════════════════════════════════════════════════════════════════╗
║         KibaloneIA — FRONTEND HUMANOÏDE V3.0                                ║
║         PyQt6 · Design Cyberpunk HUD · Temps Réel                           ║
╚══════════════════════════════════════════════════════════════════════════════╝

  pip install PyQt6 PyQt6-Charts requests pyperclip
"""

import sys, json, time, base64, threading, os
from datetime import datetime
from typing import Optional

import requests
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QSplitter, QLabel, QLineEdit, QTextEdit, QPushButton,
    QFileDialog, QProgressBar, QScrollArea, QFrame, QTabWidget,
    QSlider, QCheckBox, QSpinBox, QComboBox, QSizePolicy, QGraphicsDropShadowEffect
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation,
    QEasingCurve, QSize, QRect, QPoint, QPointF
)
from PyQt6.QtGui import (
    QFont, QFontDatabase, QColor, QPainter, QPen, QBrush, QLinearGradient,
    QRadialGradient, QPixmap, QImage, QPalette, QIcon, QMovie,
    QPainterPath, QPolygonF
)

# =============================================================================
# CONFIG
# =============================================================================
API_BASE    = "http://127.0.0.1:8000"
APP_TITLE   = "KibaloneIA — Humanoid Control Center"
VERSION     = "v3.0"

# ── Palette cyberpunk ──────────────────────────────────────────────────────────
C = {
    "bg0":       "#050810",    # fond ultra-sombre
    "bg1":       "#090d1a",    # fond panneaux
    "bg2":       "#0d1226",    # fond cards
    "bg3":       "#111830",    # fond inputs
    "border":    "#1a2540",    # bordures
    "accent1":   "#00f5d4",    # cyan néon
    "accent2":   "#7b2fff",    # violet électrique
    "accent3":   "#ff2d6e",    # rouge danger
    "accent4":   "#ffd60a",    # jaune alerte
    "text_main": "#e8f0ff",    # texte principal
    "text_dim":  "#4a6080",    # texte atténué
    "text_code": "#00f5d4",    # texte code
    "success":   "#00e676",    # vert succès
    "warn":      "#ffd60a",    # orange warn
    "error":     "#ff2d6e",    # rouge erreur
    "node_idle": "#1a2540",
    "node_run":  "#00f5d4",
    "node_ok":   "#00e676",
    "node_err":  "#ff2d6e",
}

STYLESHEET = f"""
/* ── Base ─────────────────────────────────────────────────────────────── */
QMainWindow, QWidget {{
    background: {C['bg0']};
    color: {C['text_main']};
    font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
    font-size: 12px;
}}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: {C['bg1']}; width: 6px; border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: {C['accent2']}; border-radius: 3px; min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: {C['bg1']}; height: 6px; border-radius: 3px;
}}
QScrollBar::handle:horizontal {{
    background: {C['accent1']}; border-radius: 3px;
}}

/* ── Tabs ─────────────────────────────────────────────────────────────── */
QTabWidget::pane {{
    border: 1px solid {C['border']};
    background: {C['bg1']};
    border-radius: 8px;
}}
QTabBar::tab {{
    background: {C['bg2']};
    color: {C['text_dim']};
    padding: 8px 18px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QTabBar::tab:selected {{
    background: {C['bg3']};
    color: {C['accent1']};
    border-bottom: 2px solid {C['accent1']};
}}
QTabBar::tab:hover:!selected {{
    color: {C['text_main']};
    background: {C['bg3']};
}}

/* ── Inputs ───────────────────────────────────────────────────────────── */
QLineEdit, QTextEdit, QSpinBox, QComboBox {{
    background: {C['bg3']};
    border: 1px solid {C['border']};
    border-radius: 6px;
    color: {C['text_main']};
    padding: 8px 12px;
    selection-background-color: {C['accent2']};
}}
QLineEdit:focus, QTextEdit:focus {{
    border: 1px solid {C['accent1']};
    background: #0a1020;
}}
QComboBox::drop-down {{
    border: none;
    padding-right: 8px;
}}
QComboBox::down-arrow {{
    width: 10px; height: 10px;
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid {C['accent1']};
}}
QComboBox QAbstractItemView {{
    background: {C['bg3']};
    border: 1px solid {C['border']};
    color: {C['text_main']};
    selection-background-color: {C['accent2']};
}}

/* ── Boutons ──────────────────────────────────────────────────────────── */
QPushButton {{
    background: {C['bg3']};
    border: 1px solid {C['border']};
    border-radius: 6px;
    color: {C['text_main']};
    padding: 8px 16px;
    font-weight: bold;
    letter-spacing: 0.5px;
}}
QPushButton:hover {{ border-color: {C['accent1']}; color: {C['accent1']}; }}
QPushButton:pressed {{ background: {C['bg2']}; }}
QPushButton#btn_instruct {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {C['accent2']}, stop:1 #3d00e0);
    border: none; color: white;
    font-size: 13px; font-weight: bold;
    padding: 12px 28px; border-radius: 8px;
    letter-spacing: 1px;
}}
QPushButton#btn_instruct:hover {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {C['accent1']}, stop:1 {C['accent2']});
    color: {C['bg0']};
}}
QPushButton#btn_stop {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {C['accent3']}, stop:1 #8b0000);
    border: none; color: white;
    font-size: 11px; font-weight: bold;
    padding: 8px 16px; border-radius: 6px;
}}
QPushButton#btn_upload {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #005f4b, stop:1 #00a878);
    border: none; color: white;
    font-weight: bold; padding: 10px 20px; border-radius: 6px;
}}
QPushButton#btn_upload:hover {{ background: {C['accent1']}; color: {C['bg0']}; }}

/* ── Checkbox ─────────────────────────────────────────────────────────── */
QCheckBox {{
    spacing: 8px;
    color: {C['text_main']};
}}
QCheckBox::indicator {{
    width: 18px; height: 18px;
    border: 2px solid {C['border']};
    border-radius: 4px;
    background: {C['bg3']};
}}
QCheckBox::indicator:checked {{
    background: {C['accent1']};
    border-color: {C['accent1']};
}}

/* ── ProgressBar ──────────────────────────────────────────────────────── */
QProgressBar {{
    background: {C['bg3']};
    border: 1px solid {C['border']};
    border-radius: 4px; height: 8px;
    text-align: center; color: transparent;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {C['accent2']}, stop:1 {C['accent1']});
    border-radius: 4px;
}}

/* ── Labels spéciaux ─────────────────────────────────────────────────── */
QLabel#section_title {{
    color: {C['accent1']};
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 2px;
    text-transform: uppercase;
}}
QLabel#stat_val {{
    color: {C['accent1']};
    font-size: 22px;
    font-weight: bold;
}}
QLabel#stat_lbl {{
    color: {C['text_dim']};
    font-size: 10px;
    letter-spacing: 1px;
}}
"""

# =============================================================================
# WIDGETS CUSTOM
# =============================================================================

class GlowLabel(QLabel):
    """Label avec effet de lueur néon."""
    def __init__(self, text: str, color: str = C['accent1'], size: int = 14,
                 parent=None):
        super().__init__(text, parent)
        self.setFont(QFont("JetBrains Mono", size, QFont.Weight.Bold))
        self.setStyleSheet(f"color: {color}; background: transparent;")
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(16)
        shadow.setColor(QColor(color))
        shadow.setOffset(0, 0)
        self.setGraphicsEffect(shadow)


class NeonCard(QFrame):
    """Card avec bordure néon animée."""
    def __init__(self, title: str = "", accent: str = C['accent1'], parent=None):
        super().__init__(parent)
        self.accent = accent
        self.setStyleSheet(f"""
            QFrame {{
                background: {C['bg2']};
                border: 1px solid {C['border']};
                border-radius: 10px;
            }}
        """)
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(accent))
        shadow.setOffset(0, 0)
        shadow.setEnabled(False)
        self.setGraphicsEffect(shadow)
        self._shadow = shadow

        self.layout_main = QVBoxLayout(self)
        self.layout_main.setContentsMargins(14, 12, 14, 14)
        self.layout_main.setSpacing(8)

        if title:
            lbl = QLabel(title.upper())
            lbl.setObjectName("section_title")
            lbl.setStyleSheet(f"color: {accent}; font-size: 10px; "
                              f"font-weight: bold; letter-spacing: 2px;")
            self.layout_main.addWidget(lbl)

    def set_glow(self, active: bool):
        self._shadow.setEnabled(active)
        if active:
            self.setStyleSheet(f"""
                QFrame {{
                    background: {C['bg2']};
                    border: 1px solid {self.accent};
                    border-radius: 10px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame {{
                    background: {C['bg2']};
                    border: 1px solid {C['border']};
                    border-radius: 10px;
                }}
            """)


class LogWidget(QTextEdit):
    """Console de logs avec coloration syntaxique."""
    TAG_COLORS = {
        "success":     C['success'],
        "error":       C['error'],
        "warn":        C['warn'],
        "info":        C['accent1'],
        "step":        C['accent2'],
        "action":      "#ff9500",
        "reasoning":   "#c792ea",
        "verify":      "#82aaff",
        "smart_see":   "#89ddff",
        "smart_confirm": "#c3e88d",
        "smart_adapt": C['warn'],
        "retry":       C['accent4'],
        "fail":        C['error'],
        "notepad_write": C['success'],
        "video_proc":  "#ffcb6b",
        "ping":        C['text_dim'],
        "init":        "#80cbc4",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("JetBrains Mono", 10))
        self.setStyleSheet(f"""
            QTextEdit {{
                background: {C['bg0']};
                border: 1px solid {C['border']};
                border-radius: 8px;
                color: {C['text_main']};
                padding: 8px;
                line-height: 1.6;
            }}
        """)
        self._count = 0
        self._max_lines = 2000

    def append_event(self, tag: str, data: dict, ts: str = ""):
        self._count += 1
        if self._count > self._max_lines:
            # Purge des anciennes lignes
            cursor = self.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            cursor.movePosition(cursor.MoveOperation.Down,
                                cursor.MoveMode.KeepAnchor, 200)
            cursor.removeSelectedText()

        color   = self.TAG_COLORS.get(tag, C['text_main'])
        time_s  = ts[11:19] if len(ts) > 11 else datetime.now().strftime("%H:%M:%S")

        if tag == "ping":
            return  # silencieux

        # Formatage conditionnel par type d'événement
        if tag == "step":
            node    = data.get("node", "?")
            attempt = data.get("attempt", "")
            line    = f'[{time_s}] <span style="color:{color}">▶ NODE:{node.upper()}</span>'
            if attempt:
                line += f' <span style="color:{C["text_dim"]}">· tentative #{attempt}</span>'

        elif tag == "reasoning":
            raw  = data.get("raw", "")[:200].replace("<","&lt;")
            line = (f'[{time_s}] <span style="color:{color}">🧠 REASONING</span> '
                    f'<span style="color:{C["text_dim"]}">{raw}…</span>')

        elif tag == "smart_see":
            texts = ", ".join(data.get("texts_sample", [])[:4])
            line  = (f'[{time_s}] <span style="color:{color}">👁 SEE</span> '
                     f'<span style="color:{C["text_dim"]}">win:{data.get("active_window","?")} '
                     f'| {data.get("texts_count",0)} textes | {texts}</span>')

        elif tag == "smart_confirm":
            ok   = data.get("proceed", False)
            icon = "✅" if ok else "⏭"
            line = (f'[{time_s}] <span style="color:{color}">{icon} CONFIRM</span> '
                    f'<span style="color:{C["text_dim"]}">{data.get("reason","")}</span>')

        elif tag == "smart_action_start":
            line = (f'[{time_s}] <span style="color:{color}">⚡ ACTION</span> '
                    f'<b style="color:#ff9500">{data.get("type","?")}</b> '
                    f'<span style="color:{C["text_dim"]}">step {data.get("step","")}'
                    f'/{data.get("total","")}</span>')

        elif tag == "smart_verify_action":
            moved = data.get("screen_moved", False)
            sim   = data.get("clip_sim", 1.0)
            icon  = "✅" if moved else "❌"
            line  = (f'[{time_s}] <span style="color:{color}">{icon} CLIP_SIM={sim:.3f}</span> '
                     f'<span style="color:{C["text_dim"]}">win:{data.get("new_window","?")}</span>')

        elif tag == "smart_adapt":
            line = (f'[{time_s}] <span style="color:{C["warn"]}">🔄 ADAPT</span> '
                    f'<span style="color:{C["text_dim"]}">{data.get("strategy","?")} '
                    f'{data.get("msg","")}</span>')

        elif tag in ("success",):
            line = (f'[{time_s}] <span style="color:{C["success"]}">🎯 SUCCESS</span> '
                    f'<b style="color:{C["success"]}">'
                    f'{data.get("instruction","")}</b> '
                    f'<span style="color:{C["text_dim"]}">in {data.get("attempt","?")} attempt(s)</span>')

        elif tag == "fail":
            line = (f'[{time_s}] <span style="color:{C["error"]}">💀 FAILED</span> '
                    f'<span style="color:{C["error"]}">{data.get("instruction","")}</span>')

        elif tag == "verify":
            ok  = data.get("success", False)
            llm = data.get("llm_verdict", {})
            line = (f'[{time_s}] <span style="color:{color}">🔍 VERIFY</span> '
                    f'<span style="color:{C["text_dim"]}">screen_changed='
                    f'{data.get("screen_changed","?")} | kw_match={data.get("keyword_match","?")} '
                    f'| llm_ok={llm.get("success","?")} conf={llm.get("confidence",0):.2f}</span>')

        elif tag == "notepad_write":
            line = (f'[{time_s}] <span style="color:{C["success"]}">📝 NOTE</span> '
                    f'<b style="color:{C["success"]}">{data.get("title","")}</b>')

        elif tag == "video_proc":
            lvl   = data.get("level","info")
            c_lv  = C["success"] if lvl=="done" else C["warn"] if lvl=="warn" else color
            line  = (f'[{time_s}] <span style="color:{c_lv}">🎬 VIDEO</span> '
                     f'<span style="color:{C["text_dim"]}">{data.get("msg","")}</span>')

        elif tag in ("init",):
            line = (f'[{time_s}] <span style="color:{color}">⚙ INIT</span> '
                    f'<span style="color:{C["text_dim"]}">{data.get("msg","")}</span>')

        elif tag == "instruct_start":
            line = (f'[{time_s}] <span style="color:{C["accent2"]}">🚀 INSTRUCT START</span> '
                    f'<b style="color:{C["accent1"]}">{data.get("instruction","")}</b>')

        elif tag == "instruct_end":
            ok   = data.get("goal_reached", False)
            icon = "✅" if ok else "❌"
            line = (f'[{time_s}] <span style="color:{C["accent2"]}">{icon} INSTRUCT END</span> '
                    f'<span style="color:{C["text_dim"]}">'
                    f'attempts:{data.get("attempts","?")} | '
                    f'reached:{ok}</span>')
        else:
            msg  = json.dumps(data, ensure_ascii=False)[:180].replace("<","&lt;")
            line = (f'[{time_s}] <span style="color:{color}">[{tag.upper()}]</span> '
                    f'<span style="color:{C["text_dim"]}">{msg}</span>')

        self.append(f'<div style="margin:1px 0;">{line}</div>')
        sb = self.verticalScrollBar()
        sb.setValue(sb.maximum())


class PipelineVisuWidget(QWidget):
    """
    Visualisation du pipeline LangGraph en temps réel.
    Affiche les nœuds avec état (idle / running / ok / error).
    """
    NODES = [
        ("perception",  "👁",  "VOIR"),
        ("rag_recall",  "📚",  "RAG"),
        ("reason_plan", "🧠",  "PLAN"),
        ("execute",     "⚡",  "AGIR"),
        ("verify",      "🔍",  "CHECK"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(90)
        self.node_states = {n[0]: "idle" for n in self.NODES}
        self.setStyleSheet("background: transparent;")

    def set_node(self, node_id: str, state: str):
        """state: idle | running | ok | error"""
        if node_id in self.node_states:
            self.node_states[node_id] = state
            self.update()

    def reset_all(self):
        self.node_states = {n[0]: "idle" for n in self.NODES}
        self.update()

    def paintEvent(self, event):
        p   = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w   = self.width()
        h   = self.height()
        n   = len(self.NODES)
        bw  = min(80, (w - 40) // n)
        bh  = 60
        gap = (w - n * bw) // (n + 1)
        y0  = (h - bh) // 2

        STATE_COLORS = {
            "idle":    QColor(C['node_idle']),
            "running": QColor(C['node_run']),
            "ok":      QColor(C['node_ok']),
            "error":   QColor(C['node_err']),
        }

        for i, (nid, icon, label) in enumerate(self.NODES):
            x     = gap + i * (bw + gap)
            state = self.node_states[nid]
            col   = STATE_COLORS.get(state, STATE_COLORS["idle"])

            # Flèche de connexion
            if i > 0:
                px  = gap + (i-1) * (bw + gap) + bw
                cx  = x
                mid = y0 + bh // 2
                pen = QPen(QColor(C['border']), 1.5)
                pen.setStyle(Qt.PenStyle.DashLine)
                p.setPen(pen)
                p.drawLine(px + 4, mid, cx - 4, mid)
                # Flèche
                arr = QPolygonF([
                    QPointF(cx - 4, mid - 4),
                    QPointF(cx + 2, mid),
                    QPointF(cx - 4, mid + 4),
                ])
                p.setBrush(QBrush(QColor(C['border'])))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawPolygon(arr)

            # Fond du nœud
            if state == "running":
                grad = QRadialGradient(x + bw//2, y0 + bh//2, bw)
                grad.setColorAt(0, col.lighter(130))
                grad.setColorAt(1, QColor(C['bg2']))
                p.setBrush(QBrush(grad))
            else:
                p.setBrush(QBrush(QColor(C['bg2'])))

            # Bordure
            border_col = col if state != "idle" else QColor(C['border'])
            p.setPen(QPen(border_col, 2 if state != "idle" else 1))

            path = QPainterPath()
            path.addRoundedRect(x, y0, bw, bh, 8, 8)
            p.drawPath(path)

            # Glow si running
            if state == "running":
                glow_pen = QPen(col, 1)
                glow_pen.setStyle(Qt.PenStyle.SolidLine)
                for gw in range(3, 8):
                    alpha = int(120 * (1 - gw/8))
                    gc = QColor(col)
                    gc.setAlpha(alpha)
                    p.setPen(QPen(gc, gw))
                    p.drawPath(path)
                p.setPen(QPen(border_col, 2))

            # Icône
            p.setFont(QFont("Segoe UI Emoji", 14))
            p.setPen(QPen(QColor(C['text_main'])))
            icon_rect = QRect(x, y0 + 6, bw, 26)
            p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, icon)

            # Label
            p.setFont(QFont("JetBrains Mono", 7, QFont.Weight.Bold))
            p.setPen(QPen(col if state != "idle" else QColor(C['text_dim'])))
            lbl_rect = QRect(x, y0 + bh - 20, bw, 16)
            p.drawText(lbl_rect, Qt.AlignmentFlag.AlignCenter, label)

        p.end()


class StatBadge(QFrame):
    """Badge de statistique avec valeur et label."""
    def __init__(self, label: str, value: str = "—",
                 accent: str = C['accent1'], parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QFrame {{
                background: {C['bg3']};
                border: 1px solid {C['border']};
                border-radius: 8px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(2)

        self.val_lbl = QLabel(value)
        self.val_lbl.setObjectName("stat_val")
        self.val_lbl.setStyleSheet(
            f"color: {accent}; font-size: 18px; font-weight: bold; "
            f"background: transparent; border: none;"
        )
        self.val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl = QLabel(label.upper())
        lbl.setObjectName("stat_lbl")
        lbl.setStyleSheet(
            f"color: {C['text_dim']}; font-size: 9px; "
            f"letter-spacing: 1px; background: transparent; border: none;"
        )
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lay.addWidget(self.val_lbl)
        lay.addWidget(lbl)

    def set_value(self, v: str):
        self.val_lbl.setText(str(v))

    def set_color(self, c: str):
        self.val_lbl.setStyleSheet(
            f"color: {c}; font-size: 18px; font-weight: bold; "
            f"background: transparent; border: none;"
        )


class ToggleSwitch(QCheckBox):
    """Toggle switch style moderne."""
    def __init__(self, label: str, default: bool = True, parent=None):
        super().__init__(label, parent)
        self.setChecked(default)
        self.setStyleSheet(f"""
            QCheckBox {{
                spacing: 8px; color: {C['text_main']};
                font-size: 11px;
            }}
            QCheckBox::indicator {{
                width: 36px; height: 18px;
                border-radius: 9px;
                border: 1px solid {C['border']};
                background: {C['bg3']};
            }}
            QCheckBox::indicator:checked {{
                background: {C['accent1']};
                border-color: {C['accent1']};
            }}
        """)


class ScreenViewer(QLabel):
    """Viewer de l'écran capturé en temps réel."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(240)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.setStyleSheet(f"""
            QLabel {{
                background: {C['bg0']};
                border: 1px solid {C['border']};
                border-radius: 8px;
                color: {C['text_dim']};
            }}
        """)
        self.setText("⬛  Écran non capturé\nCliquez sur REFRESH SCREEN")

    def set_frame_b64(self, b64: str):
        data   = base64.b64decode(b64)
        img    = QImage.fromData(data)
        pix    = QPixmap.fromImage(img)
        scaled = pix.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.setPixmap(scaled)


# =============================================================================
# THREADS
# =============================================================================

class SSEThread(QThread):
    """Lit le flux SSE du backend et émet les événements."""
    event_received = pyqtSignal(str, dict, str)  # tag, data, ts
    connection_changed = pyqtSignal(bool)

    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url
        self._running = True

    def run(self):
        while self._running:
            try:
                resp = requests.get(
                    f"{self.base_url}/stream_events",
                    stream=True, timeout=60
                )
                self.connection_changed.emit(True)
                for line in resp.iter_lines(decode_unicode=True):
                    if not self._running:
                        break
                    if line.startswith("data:"):
                        raw = line[5:].strip()
                        try:
                            obj = json.loads(raw)
                            self.event_received.emit(
                                obj.get("tag", ""),
                                obj.get("data", {}),
                                obj.get("ts", "")
                            )
                        except Exception:
                            pass
            except Exception:
                self.connection_changed.emit(False)
                time.sleep(3)

    def stop(self):
        self._running = False
        self.quit()


class ApiThread(QThread):
    """Thread générique pour appels API non-bloquants."""
    result   = pyqtSignal(dict)
    error    = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, method: str, url: str, **kwargs):
        super().__init__()
        self.method = method
        self.url    = url
        self.kwargs = kwargs

    def run(self):
        try:
            fn   = getattr(requests, self.method)
            resp = fn(self.url, timeout=120, **self.kwargs)
            self.result.emit(resp.json())
        except Exception as e:
            self.error.emit(str(e))
        finally:
            self.finished.emit()


class StatusPoller(QThread):
    """Polls /status toutes les 3s."""
    status_updated = pyqtSignal(dict)

    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url
        self._running = True

    def run(self):
        while self._running:
            try:
                r = requests.get(f"{self.base_url}/status", timeout=5)
                self.status_updated.emit(r.json())
            except Exception:
                pass
            time.sleep(3)

    def stop(self):
        self._running = False
        self.quit()


class ScreenPoller(QThread):
    """Polls /screen à intervalle configurable."""
    frame_ready = pyqtSignal(str)

    def __init__(self, base_url: str, interval: float = 2.0):
        super().__init__()
        self.base_url = base_url
        self.interval = interval
        self._running = True
        self.active   = False

    def run(self):
        while self._running:
            if self.active:
                try:
                    r = requests.get(f"{self.base_url}/screen", timeout=8)
                    data = r.json()
                    if "image_b64" in data:
                        self.frame_ready.emit(data["image_b64"])
                except Exception:
                    pass
            time.sleep(self.interval)

    def stop(self):
        self._running = False
        self.quit()


# =============================================================================
# FENÊTRE PRINCIPALE
# =============================================================================

class KibaloneUI(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"  {APP_TITLE}  {VERSION}")
        self.setMinimumSize(1400, 900)
        self.resize(1600, 980)

        # ── Icon & palette ────────────────────────────────────────────────────
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor(C['bg0']))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(C['text_main']))
        self.setPalette(palette)
        self.setStyleSheet(STYLESHEET)

        # ── State ─────────────────────────────────────────────────────────────
        self.connected    = False
        self._chat_hist   = []
        self._rag_pending = False
        self._active_threads: list = []

        # ── Build UI ──────────────────────────────────────────────────────────
        self._build_ui()

        # ── Background workers ────────────────────────────────────────────────
        self._sse      = SSEThread(API_BASE)
        self._sse.event_received.connect(self._on_sse_event)
        self._sse.connection_changed.connect(self._on_connection)
        self._sse.start()

        self._status_poller = StatusPoller(API_BASE)
        self._status_poller.status_updated.connect(self._on_status)
        self._status_poller.start()

        self._screen_poller = ScreenPoller(API_BASE)
        self._screen_poller.frame_ready.connect(self.screen_viewer.set_frame_b64)
        self._screen_poller.start()

        # ── Titre animé ───────────────────────────────────────────────────────
        self._blink = True
        self._blink_timer = QTimer()
        self._blink_timer.timeout.connect(self._tick_blink)
        self._blink_timer.start(800)

    # =========================================================================
    # BUILD UI
    # =========================================================================

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root    = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(10, 6, 10, 10)
        body.setSpacing(8)

        # ── Colonne gauche (écran + pipeline + commande) ──────────────────────
        left = QVBoxLayout()
        left.setSpacing(8)
        left.addWidget(self._build_screen_panel())
        left.addWidget(self._build_pipeline_panel())
        left.addWidget(self._build_instruct_panel())
        left.setStretch(0, 5)
        left.setStretch(1, 1)
        left.setStretch(2, 0)

        # ── Colonne centre (logs) ─────────────────────────────────────────────
        center = QVBoxLayout()
        center.setSpacing(8)
        center.addWidget(self._build_logs_panel())

        # ── Colonne droite (tabs: chat / RAG / notes / status) ────────────────
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(self._build_right_tabs())

        body.addLayout(left,   stretch=40)
        body.addLayout(center, stretch=32)
        body.addLayout(right,  stretch=28)

        root.addLayout(body)

    # ── HEADER ────────────────────────────────────────────────────────────────
    def _build_header(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(56)
        bar.setStyleSheet(f"""
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 {C['bg0']}, stop:0.5 #080c1e, stop:1 {C['bg0']});
            border-bottom: 1px solid {C['border']};
        """)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(20, 0, 20, 0)

        # Logo
        logo = GlowLabel("◈ KIBALONEÍA", C['accent1'], 16)
        ver  = QLabel(VERSION)
        ver.setStyleSheet(f"color: {C['text_dim']}; font-size: 10px;")

        # Status dot
        self.dot_lbl = QLabel("● OFFLINE")
        self.dot_lbl.setStyleSheet(
            f"color: {C['error']}; font-size: 11px; font-weight: bold;"
        )

        # Barre de recherche rapide (instruct rapide depuis le header)
        self.header_input = QLineEdit()
        self.header_input.setPlaceholderText(
            "Instruction rapide… ex: Ouvre Chrome"
        )
        self.header_input.setFixedWidth(360)
        self.header_input.setFixedHeight(32)
        self.header_input.returnPressed.connect(self._on_header_instruct)

        btn_go = QPushButton("⚡ GO")
        btn_go.setFixedHeight(32)
        btn_go.setObjectName("btn_instruct")
        btn_go.clicked.connect(self._on_header_instruct)

        self.stop_btn_hdr = QPushButton("■ STOP")
        self.stop_btn_hdr.setFixedHeight(32)
        self.stop_btn_hdr.setObjectName("btn_stop")
        self.stop_btn_hdr.setVisible(False)

        # Clock
        self.clock_lbl = QLabel()
        self.clock_lbl.setStyleSheet(
            f"color: {C['text_dim']}; font-size: 11px; min-width: 80px;"
        )
        clock_timer = QTimer(self)
        clock_timer.timeout.connect(self._update_clock)
        clock_timer.start(1000)
        self._update_clock()

        lay.addWidget(logo)
        lay.addSpacing(8)
        lay.addWidget(ver)
        lay.addSpacing(20)
        lay.addWidget(self.dot_lbl)
        lay.addStretch()
        lay.addWidget(self.header_input)
        lay.addSpacing(6)
        lay.addWidget(btn_go)
        lay.addSpacing(4)
        lay.addWidget(self.stop_btn_hdr)
        lay.addStretch()
        lay.addWidget(self.clock_lbl)

        return bar

    # ── SCREEN PANEL ──────────────────────────────────────────────────────────
    def _build_screen_panel(self) -> NeonCard:
        card = NeonCard("📡  Écran Temps Réel", C['accent1'])

        top = QHBoxLayout()
        self.screen_toggle = ToggleSwitch("Live capture", default=False)
        self.screen_toggle.stateChanged.connect(self._toggle_screen)
        self.screen_fps_spin = QSpinBox()
        self.screen_fps_spin.setRange(1, 10)
        self.screen_fps_spin.setValue(2)
        self.screen_fps_spin.setFixedWidth(60)
        self.screen_fps_spin.setPrefix("FPS: ")
        self.screen_fps_spin.valueChanged.connect(
            lambda v: setattr(self._screen_poller, 'interval', 1.0/v)
        )

        btn_snap = QPushButton("📸 Snapshot")
        btn_snap.setFixedHeight(28)
        btn_snap.clicked.connect(self._take_snapshot)

        self.screen_info = QLabel("960×540 · JPEG")
        self.screen_info.setStyleSheet(f"color: {C['text_dim']}; font-size: 10px;")

        top.addWidget(self.screen_toggle)
        top.addSpacing(12)
        top.addWidget(self.screen_fps_spin)
        top.addSpacing(12)
        top.addWidget(btn_snap)
        top.addStretch()
        top.addWidget(self.screen_info)
        card.layout_main.addLayout(top)

        self.screen_viewer = ScreenViewer()
        card.layout_main.addWidget(self.screen_viewer)
        return card

    # ── PIPELINE PANEL ────────────────────────────────────────────────────────
    def _build_pipeline_panel(self) -> NeonCard:
        card = NeonCard("🔗  Pipeline LangGraph", C['accent2'])
        self.pipeline_widget = PipelineVisuWidget()
        card.layout_main.addWidget(self.pipeline_widget)

        self.attempt_bar = QProgressBar()
        self.attempt_bar.setRange(0, 12)
        self.attempt_bar.setValue(0)
        self.attempt_bar.setFixedHeight(6)
        card.layout_main.addWidget(self.attempt_bar)

        self.pipeline_status = QLabel("En attente d'instruction…")
        self.pipeline_status.setStyleSheet(
            f"color: {C['text_dim']}; font-size: 10px;"
        )
        card.layout_main.addWidget(self.pipeline_status)
        return card

    # ── INSTRUCT PANEL ────────────────────────────────────────────────────────
    def _build_instruct_panel(self) -> NeonCard:
        card = NeonCard("⚡  Instruction Autonome", C['accent2'])

        self.instruct_input = QLineEdit()
        self.instruct_input.setPlaceholderText(
            "ex: Ouvre Chrome · Tape youtube.com · Prends un screenshot…"
        )
        self.instruct_input.setFixedHeight(42)
        self.instruct_input.setStyleSheet(
            f"font-size: 13px; padding: 8px 14px;"
        )
        self.instruct_input.returnPressed.connect(self._send_instruct)

        btns = QHBoxLayout()
        btn_go   = QPushButton("⚡  EXÉCUTER")
        btn_go.setObjectName("btn_instruct")
        btn_go.setFixedHeight(42)
        btn_go.clicked.connect(self._send_instruct)

        self.btn_stop = QPushButton("■ STOP")
        self.btn_stop.setObjectName("btn_stop")
        self.btn_stop.setFixedHeight(42)
        self.btn_stop.setFixedWidth(90)
        self.btn_stop.setEnabled(False)

        btn_analyze = QPushButton("🔍 Analyser écran")
        btn_analyze.setFixedHeight(42)
        btn_analyze.clicked.connect(self._analyze_screen)

        btns.addWidget(btn_go, stretch=4)
        btns.addSpacing(6)
        btns.addWidget(btn_analyze, stretch=2)
        btns.addSpacing(6)
        btns.addWidget(self.btn_stop, stretch=1)

        card.layout_main.addWidget(self.instruct_input)
        card.layout_main.addLayout(btns)
        return card

    # ── LOGS PANEL ────────────────────────────────────────────────────────────
    def _build_logs_panel(self) -> NeonCard:
        card = NeonCard("🖥  Logs Temps Réel", C['accent2'])
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        tools = QHBoxLayout()
        self.log_filter = QComboBox()
        self.log_filter.addItems([
            "Tous", "Actions", "Vision", "Reasoning",
            "Verify", "RAG", "Erreurs"
        ])
        self.log_filter.setFixedWidth(130)

        btn_clear = QPushButton("🗑 Vider")
        btn_clear.setFixedHeight(26)
        btn_clear.clicked.connect(lambda: self.log_widget.clear())

        btn_copy = QPushButton("📋 Copier")
        btn_copy.setFixedHeight(26)
        btn_copy.clicked.connect(
            lambda: QApplication.clipboard().setText(self.log_widget.toPlainText())
        )

        self.auto_scroll_chk = ToggleSwitch("Auto-scroll", True)

        tools.addWidget(self.log_filter)
        tools.addSpacing(8)
        tools.addWidget(self.auto_scroll_chk)
        tools.addStretch()
        tools.addWidget(btn_copy)
        tools.addSpacing(4)
        tools.addWidget(btn_clear)
        card.layout_main.addLayout(tools)

        self.log_widget = LogWidget()
        card.layout_main.addWidget(self.log_widget)
        return card

    # ── RIGHT TABS ────────────────────────────────────────────────────────────
    def _build_right_tabs(self) -> QTabWidget:
        tabs = QTabWidget()
        tabs.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        tabs.addTab(self._build_chat_tab(),   "💬 Chat")
        tabs.addTab(self._build_rag_tab(),    "📚 RAG")
        tabs.addTab(self._build_notes_tab(),  "📝 Notes")
        tabs.addTab(self._build_status_tab(), "📊 Status")
        tabs.addTab(self._build_settings_tab(), "⚙ Config")
        return tabs

    # ── TAB : CHAT ────────────────────────────────────────────────────────────
    def _build_chat_tab(self) -> QWidget:
        w   = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        # Historique messages
        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        self.chat_area.setStyleSheet(f"""
            QTextEdit {{
                background: {C['bg0']};
                border: 1px solid {C['border']};
                border-radius: 8px;
                padding: 10px;
                font-size: 12px;
            }}
        """)

        # Input
        msg_row = QHBoxLayout()
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Posez une question à KibaloneIA…")
        self.chat_input.setFixedHeight(38)
        self.chat_input.returnPressed.connect(self._send_chat)

        btn_send = QPushButton("Envoyer →")
        btn_send.setFixedHeight(38)
        btn_send.setObjectName("btn_instruct")
        btn_send.clicked.connect(self._send_chat)

        msg_row.addWidget(self.chat_input)
        msg_row.addSpacing(6)
        msg_row.addWidget(btn_send)

        btn_clear_chat = QPushButton("🗑 Vider historique")
        btn_clear_chat.setFixedHeight(26)
        btn_clear_chat.clicked.connect(lambda: self.chat_area.clear())

        lay.addWidget(self.chat_area)
        lay.addLayout(msg_row)
        lay.addWidget(btn_clear_chat)
        return w

    # ── TAB : RAG ─────────────────────────────────────────────────────────────
    def _build_rag_tab(self) -> QWidget:
        w   = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        # Stats RAG
        stats_row = QHBoxLayout()
        self.rag_chunks_badge   = StatBadge("Chunks",    "0",  C['accent1'])
        self.rag_sources_badge  = StatBadge("Sources",   "0",  C['accent2'])
        self.rag_clusters_badge = StatBadge("Clusters",  "0",  C['accent4'])
        stats_row.addWidget(self.rag_chunks_badge)
        stats_row.addWidget(self.rag_sources_badge)
        stats_row.addWidget(self.rag_clusters_badge)
        lay.addLayout(stats_row)

        # Upload
        upload_card = NeonCard("📤  Upload Tutos / Docs / Vidéos", C['success'])
        ul          = upload_card.layout_main

        self.rag_upload_lbl = QLabel("Aucun fichier sélectionné")
        self.rag_upload_lbl.setStyleSheet(
            f"color: {C['text_dim']}; font-size: 11px; "
            f"border: 1px dashed {C['border']}; border-radius: 6px; padding: 10px;"
        )
        self.rag_upload_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rag_upload_lbl.setMinimumHeight(50)

        btn_choose = QPushButton("📁 Choisir Fichier(s)")
        btn_choose.setObjectName("btn_upload")
        btn_choose.setFixedHeight(36)
        btn_choose.clicked.connect(self._choose_rag_files)

        self.btn_upload_go = QPushButton("⬆  Uploader dans RAG")
        self.btn_upload_go.setObjectName("btn_upload")
        self.btn_upload_go.setFixedHeight(36)
        self.btn_upload_go.setEnabled(False)
        self.btn_upload_go.clicked.connect(self._upload_rag)

        self.upload_progress = QProgressBar()
        self.upload_progress.setVisible(False)
        self.upload_progress.setRange(0, 0)  # indéterminé

        ul.addWidget(self.rag_upload_lbl)
        ul.addWidget(btn_choose)
        ul.addWidget(self.btn_upload_go)
        ul.addWidget(self.upload_progress)
        lay.addWidget(upload_card)

        # Recherche RAG
        search_card = NeonCard("🔎  Recherche RAG", C['accent1'])
        sl          = search_card.layout_main

        q_row = QHBoxLayout()
        self.rag_search_input = QLineEdit()
        self.rag_search_input.setPlaceholderText("Question ou mot-clé…")
        self.rag_search_input.returnPressed.connect(self._rag_search)
        self.rag_topk = QSpinBox()
        self.rag_topk.setRange(1, 10)
        self.rag_topk.setValue(3)
        self.rag_topk.setFixedWidth(60)
        self.rag_topk.setPrefix("top:")
        btn_rag_search = QPushButton("Rechercher")
        btn_rag_search.setFixedHeight(32)
        btn_rag_search.clicked.connect(self._rag_search)
        q_row.addWidget(self.rag_search_input)
        q_row.addWidget(self.rag_topk)
        q_row.addWidget(btn_rag_search)
        sl.addLayout(q_row)

        self.rag_results = QTextEdit()
        self.rag_results.setReadOnly(True)
        self.rag_results.setMaximumHeight(180)
        self.rag_results.setStyleSheet(f"""
            QTextEdit {{
                background: {C['bg0']}; border: 1px solid {C['border']};
                border-radius: 6px; padding: 8px; font-size: 11px;
                color: {C['text_dim']};
            }}
        """)
        sl.addWidget(self.rag_results)
        lay.addWidget(search_card)

        # Clusters
        self.clusters_area = QTextEdit()
        self.clusters_area.setReadOnly(True)
        self.clusters_area.setMaximumHeight(100)
        self.clusters_area.setPlaceholderText("Clusters sklearn apparaîtront ici…")
        self.clusters_area.setStyleSheet(f"""
            QTextEdit {{
                background: {C['bg0']}; border: 1px solid {C['border']};
                border-radius: 6px; padding: 8px; font-size: 11px;
            }}
        """)
        btn_refresh_rag = QPushButton("🔄 Actualiser stats RAG")
        btn_refresh_rag.clicked.connect(self._refresh_rag_stats)
        lay.addWidget(self.clusters_area)
        lay.addWidget(btn_refresh_rag)
        lay.addStretch()
        return w

    # ── TAB : NOTES ───────────────────────────────────────────────────────────
    def _build_notes_tab(self) -> QWidget:
        w   = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        top = QHBoxLayout()
        self.notes_count_lbl = QLabel("0 notes")
        self.notes_count_lbl.setStyleSheet(
            f"color: {C['accent1']}; font-size: 13px; font-weight: bold;"
        )
        btn_refresh = QPushButton("🔄 Actualiser")
        btn_refresh.setFixedHeight(28)
        btn_refresh.clicked.connect(self._load_notes)
        top.addWidget(self.notes_count_lbl)
        top.addStretch()
        top.addWidget(btn_refresh)
        lay.addLayout(top)

        self.notes_area = QTextEdit()
        self.notes_area.setReadOnly(True)
        self.notes_area.setStyleSheet(f"""
            QTextEdit {{
                background: {C['bg0']};
                border: 1px solid {C['border']};
                border-radius: 8px; padding: 12px;
                font-size: 11px;
                color: {C['text_main']};
            }}
        """)
        lay.addWidget(self.notes_area)
        return w

    # ── TAB : STATUS ──────────────────────────────────────────────────────────
    def _build_status_tab(self) -> QWidget:
        w   = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        # GPU stats
        gpu_card = NeonCard("🖥  GPU / VRAM", C['accent1'])
        glay     = gpu_card.layout_main
        g_row    = QHBoxLayout()
        self.badge_gpu_name  = StatBadge("GPU",       "—",   C['accent1'])
        self.badge_vram_used = StatBadge("VRAM Used", "—GB", C['accent2'])
        self.badge_vram_tot  = StatBadge("VRAM Total","—GB", C['text_dim'])
        g_row.addWidget(self.badge_gpu_name)
        g_row.addWidget(self.badge_vram_used)
        g_row.addWidget(self.badge_vram_tot)
        glay.addLayout(g_row)
        self.vram_bar = QProgressBar()
        self.vram_bar.setRange(0, 100)
        self.vram_bar.setValue(0)
        glay.addWidget(self.vram_bar)
        lay.addWidget(gpu_card)

        # CPU / RAM
        sys_card = NeonCard("⚙  Système", C['accent2'])
        slay     = sys_card.layout_main
        s_row    = QHBoxLayout()
        self.badge_cpu  = StatBadge("CPU",     "—%",  C['accent2'])
        self.badge_ram  = StatBadge("RAM",     "—GB", C['accent1'])
        self.badge_disk = StatBadge("Disk Free","—GB",C['text_dim'])
        s_row.addWidget(self.badge_cpu)
        s_row.addWidget(self.badge_ram)
        s_row.addWidget(self.badge_disk)
        slay.addLayout(s_row)
        lay.addWidget(sys_card)

        # IA State
        ia_card = NeonCard("🤖  État IA", C['success'])
        ilay    = ia_card.layout_main
        i_row   = QHBoxLayout()
        self.badge_rag_n  = StatBadge("Chunks RAG", "0",   C['success'])
        self.badge_notes  = StatBadge("Notes IA",   "0",   C['accent4'])
        self.badge_frames = StatBadge("Frames FAISS","0",  C['accent1'])
        i_row.addWidget(self.badge_rag_n)
        i_row.addWidget(self.badge_notes)
        i_row.addWidget(self.badge_frames)
        ilay.addLayout(i_row)
        lay.addWidget(ia_card)

        btn_refresh_status = QPushButton("🔄 Actualiser maintenant")
        btn_refresh_status.setFixedHeight(32)
        btn_refresh_status.clicked.connect(self._force_refresh_status)
        lay.addWidget(btn_refresh_status)

        # Raw JSON
        self.status_raw = QTextEdit()
        self.status_raw.setReadOnly(True)
        self.status_raw.setMaximumHeight(120)
        self.status_raw.setStyleSheet(f"""
            QTextEdit {{
                background: {C['bg0']}; border: 1px solid {C['border']};
                border-radius: 6px; padding: 8px;
                font-size: 10px; color: {C['text_dim']};
            }}
        """)
        lay.addWidget(self.status_raw)
        lay.addStretch()
        return w

    # ── TAB : SETTINGS ────────────────────────────────────────────────────────
    def _build_settings_tab(self) -> QWidget:
        w   = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(14)

        # Booleans / Toggles
        bool_card = NeonCard("🔧  Options Comportement", C['accent2'])
        bl        = bool_card.layout_main

        self.tog_sse_log    = ToggleSwitch("Afficher événements SSE dans logs",  True)
        self.tog_llm_confirm= ToggleSwitch("LLM confirmation avant chaque action", True)
        self.tog_clip_verify= ToggleSwitch("Vérification CLIP après chaque action", True)
        self.tog_fallback   = ToggleSwitch("Activer stratégies de repli automatiques", True)
        self.tog_rag_inject = ToggleSwitch("Injection auto RAG après notes IA",   True)
        self.tog_screen_live= ToggleSwitch("Capture live activée par défaut",     False)

        for tog in [self.tog_sse_log, self.tog_llm_confirm,
                    self.tog_clip_verify, self.tog_fallback,
                    self.tog_rag_inject, self.tog_screen_live]:
            bl.addWidget(tog)
        lay.addWidget(bool_card)

        # API config
        api_card = NeonCard("🌐  Connexion Backend", C['accent1'])
        al       = api_card.layout_main

        url_row = QHBoxLayout()
        url_row.addWidget(QLabel("URL API :"))
        self.api_url_input = QLineEdit(API_BASE)
        self.api_url_input.setFixedHeight(32)
        btn_reconnect = QPushButton("↩ Reconnecter")
        btn_reconnect.setFixedHeight(32)
        btn_reconnect.clicked.connect(self._reconnect)
        url_row.addWidget(self.api_url_input)
        url_row.addWidget(btn_reconnect)
        al.addLayout(url_row)
        lay.addWidget(api_card)

        # Génération
        gen_card = NeonCard("⚗  Génération LLM", C['accent4'])
        gl       = gen_card.layout_main
        temp_row = QHBoxLayout()
        temp_row.addWidget(QLabel("Température :"))
        self.temp_slider = QSlider(Qt.Orientation.Horizontal)
        self.temp_slider.setRange(0, 100)
        self.temp_slider.setValue(30)
        self.temp_lbl = QLabel("0.30")
        self.temp_lbl.setFixedWidth(36)
        self.temp_slider.valueChanged.connect(
            lambda v: self.temp_lbl.setText(f"{v/100:.2f}")
        )
        temp_row.addWidget(self.temp_slider)
        temp_row.addWidget(self.temp_lbl)
        gl.addLayout(temp_row)

        tok_row = QHBoxLayout()
        tok_row.addWidget(QLabel("Max tokens :"))
        self.max_tok = QSpinBox()
        self.max_tok.setRange(64, 2048)
        self.max_tok.setValue(512)
        self.max_tok.setSingleStep(64)
        tok_row.addWidget(self.max_tok)
        tok_row.addStretch()
        gl.addLayout(tok_row)
        lay.addWidget(gen_card)

        lay.addStretch()
        return w

    # =========================================================================
    # ÉVÉNEMENTS SSE
    # =========================================================================

    def _on_sse_event(self, tag: str, data: dict, ts: str):
        # Log universel
        self.log_widget.append_event(tag, data, ts)

        # Pipeline visualisation
        if tag == "step":
            node = data.get("node", "")
            # Marque le nœud précédent comme ok
            NODES_ORDER = ["perception","rag_recall","reason_plan","execute","verify"]
            idx = NODES_ORDER.index(node) if node in NODES_ORDER else -1
            if idx >= 0:
                if idx > 0:
                    self.pipeline_widget.set_node(NODES_ORDER[idx-1], "ok")
                self.pipeline_widget.set_node(node, "running")
                self.pipeline_status.setText(f"⚡ {node.upper()}…")
                self.pipeline_status.setStyleSheet(
                    f"color: {C['accent1']}; font-size: 11px;"
                )

        elif tag == "success":
            self.pipeline_widget.set_node("verify", "ok")
            self.pipeline_status.setText(
                f"✅ {data.get('instruction','')[:60]}"
            )
            self.pipeline_status.setStyleSheet(
                f"color: {C['success']}; font-size: 11px;"
            )
            self.attempt_bar.setValue(0)
            self._set_running(False)

        elif tag == "fail":
            self.pipeline_widget.set_node("verify", "error")
            self.pipeline_status.setText("❌ ÉCHEC — " + data.get("instruction","")[:50])
            self.pipeline_status.setStyleSheet(
                f"color: {C['error']}; font-size: 11px;"
            )
            self._set_running(False)

        elif tag == "retry":
            attempt = data.get("attempt", 0)
            self.attempt_bar.setValue(attempt)
            self.pipeline_widget.set_node("reason_plan", "idle")
            self.pipeline_widget.set_node("execute", "idle")
            self.pipeline_widget.set_node("verify",  "idle")

        elif tag == "instruct_start":
            self.pipeline_widget.reset_all()
            self.attempt_bar.setValue(0)
            self._set_running(True)
            self.pipeline_status.setText(
                f"🚀 {data.get('instruction','')[:60]}"
            )

        elif tag == "instruct_end":
            self._set_running(False)

        elif tag == "notepad_write":
            self._load_notes_auto()

    def _on_connection(self, ok: bool):
        self.connected = ok
        if ok:
            self.dot_lbl.setText("● ONLINE")
            self.dot_lbl.setStyleSheet(
                f"color: {C['success']}; font-size: 11px; font-weight: bold;"
            )
        else:
            self.dot_lbl.setText("● OFFLINE")
            self.dot_lbl.setStyleSheet(
                f"color: {C['error']}; font-size: 11px; font-weight: bold;"
            )

    def _on_status(self, data: dict):
        gpu   = data.get("gpu", {})
        gname = gpu.get("name", "—")
        vused = gpu.get("vram_used_gb", 0)
        vtot  = gpu.get("vram_total_gb", 1)
        cpu   = data.get("cpu_pct", 0)
        ram   = data.get("ram_gb", 0)
        disk  = data.get("disk_free_gb", 0)
        rags  = data.get("rag_chunks", 0)
        notes = data.get("notes_count", 0)
        frames= data.get("vision_frames_indexed", 0)

        # GPU
        short_name = gname.split()[-1] if gname != "—" else "—"
        self.badge_gpu_name.set_value(short_name)
        self.badge_vram_used.set_value(f"{vused:.1f}")
        self.badge_vram_tot.set_value(f"{vtot:.1f}")
        pct_vram = int(vused / max(vtot, 0.1) * 100)
        self.vram_bar.setValue(pct_vram)
        if pct_vram > 85:
            self.badge_vram_used.set_color(C['error'])
        elif pct_vram > 65:
            self.badge_vram_used.set_color(C['warn'])
        else:
            self.badge_vram_used.set_color(C['accent1'])

        # CPU / RAM
        self.badge_cpu.set_value(f"{cpu:.0f}%")
        self.badge_ram.set_value(f"{ram:.1f}")
        self.badge_disk.set_value(f"{disk:.0f}")

        # IA
        self.badge_rag_n.set_value(str(rags))
        self.badge_notes.set_value(str(notes))
        self.badge_frames.set_value(str(frames))

        # Status badge stats RAG aussi
        self.rag_chunks_badge.set_value(str(rags))

        self.status_raw.setText(
            json.dumps(data, indent=2, ensure_ascii=False)
        )

    # =========================================================================
    # ACTIONS UTILISATEUR
    # =========================================================================

    def _send_instruct(self):
        text = self.instruct_input.text().strip()
        if not text:
            return
        self.instruct_input.clear()
        self._post_instruct(text)

    def _on_header_instruct(self):
        text = self.header_input.text().strip()
        if not text:
            return
        self.header_input.clear()
        self._post_instruct(text)

    def _post_instruct(self, text: str):
        self.log_widget.append_event("instruct_start", {"instruction": text})
        t = ApiThread("post", f"{API_BASE}/instruct",
                      data={"instruction": text})
        t.result.connect(lambda _: None)
        t.error.connect(lambda e: self.log_widget.append_event(
            "error", {"msg": f"API error: {e}"}
        ))
        t.start()
        self._active_threads.append(t)
        self._set_running(True)

    def _analyze_screen(self):
        t = ApiThread("post", f"{API_BASE}/analyze")
        t.result.connect(self._on_analyze_result)
        t.error.connect(lambda e: self.log_widget.append_event(
            "error", {"msg": e}
        ))
        t.start()
        self._active_threads.append(t)

    def _on_analyze_result(self, data: dict):
        texts = ", ".join(data.get("texts", [])[:10]) or "aucun"
        wins  = ", ".join(data.get("windows", [])[:6]) or "aucune"
        self.log_widget.append_event("smart_see", {
            "active_window": data.get("active_window", "?"),
            "texts_count":   len(data.get("texts", [])),
            "texts_sample":  data.get("texts", [])[:6]
        })

    def _send_chat(self):
        msg = self.chat_input.text().strip()
        if not msg:
            return
        self.chat_input.clear()
        self._append_chat("👤 Vous", msg, C['accent2'])

        t = ApiThread("post", f"{API_BASE}/chat", data={"message": msg})
        t.result.connect(self._on_chat_result)
        t.error.connect(lambda e: self._append_chat("❌ Erreur", e, C['error']))
        t.start()
        self._active_threads.append(t)

    def _on_chat_result(self, data: dict):
        response = data.get("response", "")
        sources  = data.get("rag_sources", [])
        src_txt  = f"\n<i style='color:{C['text_dim']}'>Sources RAG: " \
                   f"{', '.join(sources[:3]) or 'aucune'}</i>" if sources else ""
        self._append_chat("🤖 KibaloneIA", response + src_txt, C['accent1'])

    def _append_chat(self, who: str, msg: str, color: str):
        ts   = datetime.now().strftime("%H:%M:%S")
        self.chat_area.append(
            f'<div style="margin:8px 0;">'
            f'<span style="color:{color}; font-weight:bold;">{who}</span>'
            f'<span style="color:{C["text_dim"]}; font-size:10px;"> [{ts}]</span>'
            f'<br>'
            f'<span style="color:{C["text_main"]}; line-height:1.6;">{msg}</span>'
            f'</div>'
            f'<hr style="border:1px solid {C["border"]}; margin:4px 0;">'
        )
        self.chat_area.verticalScrollBar().setValue(
            self.chat_area.verticalScrollBar().maximum()
        )

    def _choose_rag_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Choisir fichier(s) pour RAG",
            os.path.expanduser("~"),
            "Fichiers supportés (*.txt *.md *.zip *.mp4 *.avi *.mkv *.mov *.webm)"
            ";;Texte (*.txt *.md);;ZIP (*.zip);;Vidéo (*.mp4 *.avi *.mkv *.mov)"
        )
        if files:
            self._rag_pending_files = files
            names = ", ".join(os.path.basename(f) for f in files[:3])
            if len(files) > 3:
                names += f" +{len(files)-3} autres"
            self.rag_upload_lbl.setText(f"📄 {names}")
            self.rag_upload_lbl.setStyleSheet(
                f"color: {C['success']}; font-size: 11px; "
                f"border: 1px solid {C['success']}; border-radius: 6px; padding: 10px;"
            )
            self.btn_upload_go.setEnabled(True)
        else:
            self._rag_pending_files = []

    def _upload_rag(self):
        if not hasattr(self, '_rag_pending_files') or not self._rag_pending_files:
            return
        self.upload_progress.setVisible(True)
        self.btn_upload_go.setEnabled(False)
        files = self._rag_pending_files.copy()
        self._upload_next(files, 0)

    def _upload_next(self, files: list, idx: int):
        if idx >= len(files):
            self.upload_progress.setVisible(False)
            self.btn_upload_go.setEnabled(True)
            self._refresh_rag_stats()
            return

        fpath = files[idx]
        fname = os.path.basename(fpath)
        self.log_widget.append_event("info", {
            "msg": f"Upload RAG [{idx+1}/{len(files)}]: {fname}"
        })

        def do_upload():
            try:
                with open(fpath, "rb") as f:
                    data = f.read()
                r = requests.post(
                    f"{API_BASE}/rag_upload",
                    files={"file": (fname, data)},
                    timeout=120
                )
                return r.json()
            except Exception as e:
                return {"error": str(e)}

        def on_done(result):
            if "error" in result:
                self.log_widget.append_event("error", result)
            else:
                self.log_widget.append_event("success", {
                    "msg": f"RAG: {fname} uploadé — {result.get('chunks',0)} chunks"
                })
            self._upload_next(files, idx + 1)

        class UploadThread(QThread):
            done = pyqtSignal(dict)
            def run(self_t):
                self_t.done.emit(do_upload())

        t = UploadThread()
        t.done.connect(on_done)
        t.start()
        self._active_threads.append(t)

    def _rag_search(self):
        q    = self.rag_search_input.text().strip()
        topk = self.rag_topk.value()
        if not q:
            return
        t = ApiThread("post", f"{API_BASE}/rag_query",
                      data={"question": q, "top_k": str(topk)})
        t.result.connect(self._on_rag_search_result)
        t.error.connect(lambda e: self.rag_results.setPlainText(f"Erreur: {e}"))
        t.start()
        self._active_threads.append(t)

    def _on_rag_search_result(self, data: dict):
        chunks = data.get("top_chunks", [])
        if not chunks:
            self.rag_results.setHtml(
                f'<span style="color:{C["text_dim"]}">Aucun résultat.</span>'
            )
            return
        html = ""
        for i, c in enumerate(chunks, 1):
            src   = c.get("source", "?")
            cl    = c.get("cluster", "?")
            score = c.get("score", 0)
            txt   = c.get("text", "")[:300].replace("<", "&lt;")
            col   = C['accent1'] if i == 1 else C['text_dim']
            html += (
                f'<div style="margin:6px 0; padding:6px; '
                f'border-left: 3px solid {col};">'
                f'<span style="color:{col}; font-size:10px; font-weight:bold;">'
                f'#{i} · src:{src} · cluster:{cl} · score:{score:.3f}</span><br>'
                f'<span style="color:{C["text_main"]}; font-size:11px;">{txt}…</span>'
                f'</div>'
            )
        self.rag_results.setHtml(html)

    def _refresh_rag_stats(self):
        t = ApiThread("get", f"{API_BASE}/rag_stats")
        t.result.connect(self._on_rag_stats)
        t.error.connect(lambda e: None)
        t.start()
        self._active_threads.append(t)

    def _on_rag_stats(self, data: dict):
        chunks   = data.get("total_chunks", 0)
        sources  = data.get("sources", [])
        clusters = data.get("clusters", {})

        self.rag_chunks_badge.set_value(str(chunks))
        self.rag_sources_badge.set_value(str(len(sources)))
        self.rag_clusters_badge.set_value(str(len(clusters)))
        self.badge_rag_n.set_value(str(chunks))

        cl_html = ""
        for k, v in sorted(clusters.items(), key=lambda x: -x[1]):
            bar_w = int(v / max(chunks, 1) * 120)
            cl_html += (
                f'<span style="color:{C["accent2"]}">cluster {k}</span> '
                f'<span style="color:{C["text_dim"]}">({v})</span>  '
            )
        self.clusters_area.setHtml(
            f'<div style="font-size:11px;">'
            f'<b style="color:{C["accent1"]}">Clusters sklearn KMeans :</b><br>'
            f'{cl_html or "Aucun cluster encore."}</div>'
        )

    def _load_notes(self):
        t = ApiThread("get", f"{API_BASE}/notes")
        t.result.connect(self._on_notes)
        t.error.connect(lambda e: None)
        t.start()
        self._active_threads.append(t)

    def _load_notes_auto(self):
        t = ApiThread("get", f"{API_BASE}/notes")
        t.result.connect(self._on_notes)
        t.error.connect(lambda e: None)
        t.start()
        self._active_threads.append(t)

    def _on_notes(self, data: dict):
        notes = data.get("notes", [])
        self.notes_count_lbl.setText(f"{len(notes)} notes IA")
        html  = ""
        for note in reversed(notes):
            ts  = note.get("timestamp", "")[:16]
            src = note.get("source", "?")
            tit = note.get("title", "Sans titre")
            cnt = note.get("content", "")[:500].replace("<", "&lt;")
            html += (
                f'<div style="margin:10px 0; padding:10px; '
                f'border: 1px solid {C["border"]}; '
                f'border-radius: 6px; background:{C["bg2"]};">'
                f'<span style="color:{C["accent1"]}; font-weight:bold;">{tit}</span>'
                f'<span style="color:{C["text_dim"]}; font-size:10px;"> — {src} · {ts}</span><br>'
                f'<span style="color:{C["text_main"]}; font-size:11px; '
                f'line-height:1.7;">{cnt}…</span>'
                f'</div>'
            )
        self.notes_area.setHtml(html or '<span style="color:gray">Pas encore de notes.</span>')

    def _take_snapshot(self):
        t = ApiThread("get", f"{API_BASE}/screen")
        def on_snap(data):
            b64 = data.get("image_b64", "")
            if b64:
                self.screen_viewer.set_frame_b64(b64)
                self.screen_info.setText(
                    f"{data.get('width','?')}×{data.get('height','?')} · JPEG"
                )
        t.result.connect(on_snap)
        t.error.connect(lambda e: None)
        t.start()
        self._active_threads.append(t)

    def _toggle_screen(self, state: int):
        active = bool(state)
        self._screen_poller.active = active

    def _force_refresh_status(self):
        t = ApiThread("get", f"{API_BASE}/status")
        t.result.connect(self._on_status)
        t.error.connect(lambda e: None)
        t.start()
        self._active_threads.append(t)

    def _reconnect(self):
        global API_BASE
        API_BASE = self.api_url_input.text().strip()
        self._sse.stop()
        self._sse = SSEThread(API_BASE)
        self._sse.event_received.connect(self._on_sse_event)
        self._sse.connection_changed.connect(self._on_connection)
        self._sse.start()
        self.log_widget.append_event("info", {"msg": f"Reconnexion → {API_BASE}"})

    def _set_running(self, running: bool):
        self.btn_stop.setEnabled(running)
        if running:
            self.pipeline_status.setStyleSheet(
                f"color: {C['accent1']}; font-size: 11px;"
            )
        else:
            pass

    # =========================================================================
    # UTILITAIRES
    # =========================================================================

    def _update_clock(self):
        self.clock_lbl.setText(datetime.now().strftime("%H:%M:%S"))

    def _tick_blink(self):
        self._blink = not self._blink
        if self.connected:
            col = C['success'] if self._blink else "#007744"
            self.dot_lbl.setStyleSheet(
                f"color: {col}; font-size: 11px; font-weight: bold;"
            )

    def closeEvent(self, event):
        self._sse.stop()
        self._status_poller.stop()
        self._screen_poller.stop()
        for t in self._active_threads:
            try:
                t.quit()
            except Exception:
                pass
        event.accept()


# =============================================================================
# ENTRY POINT
# =============================================================================

def _pick_mono_font() -> str:
    """
    Détecte la meilleure police monospace disponible sur Windows.
    PyQt6 : QFontDatabase n'a plus de constructeur — on utilise les méthodes statiques.
    """
    candidates = [
        "JetBrains Mono", "Fira Code", "Cascadia Code", "Cascadia Mono",
        "Consolas", "Courier New", "Lucida Console", "Courier"
    ]
    available = QFontDatabase.families()   # méthode statique PyQt6
    for c in candidates:
        if c in available:
            return c
    return "Courier New"


def main():
    # Nécessaire AVANT QApplication pour éviter l'erreur DPI (non-bloquante)
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setApplicationName("KibaloneIA")

    mono_font = _pick_mono_font()

    # Patch stylesheet : remplace la famille de police par celle trouvée
    patched_ss = STYLESHEET.replace(
        "'JetBrains Mono', 'Fira Code', 'Consolas', monospace",
        f"'{mono_font}', monospace"
    )
    app.setStyleSheet(patched_ss)
    app.setFont(QFont(mono_font, 11))

    win = KibaloneUI()
    win.show()

    # Chargement initial
    QTimer.singleShot(1500, win._refresh_rag_stats)
    QTimer.singleShot(2000, win._load_notes)
    QTimer.singleShot(2500, win._force_refresh_status)
    QTimer.singleShot(3000, win._take_snapshot)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()