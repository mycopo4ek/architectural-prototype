import sys
import os
import json
import html
import shutil
from string import Template
from datetime import datetime

import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from stl import mesh

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
                             QListWidget, QListWidgetItem, QTextBrowser, QSplitter,
                             QLabel, QPushButton, QDialog, QFormLayout, QLineEdit,
                             QTextEdit, QFileDialog, QMessageBox, QFrame, QComboBox,
                             QCheckBox, QStyledItemDelegate, QStyle, QStackedWidget,
                             QShortcut)
from PyQt5.QtCore import Qt, QSize, QRect
from PyQt5.QtGui import (QFont, QSurfaceFormat, QPainter, QColor, QPen,
                         QFontMetrics, QKeySequence)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "library.json")

P = dict(
    bg='#F4F1EA', surface='#FFFFFF', surface2='#FAF7F0',
    border='#E7E1D3', border2='#D9D2C0',
    ink='#30343B', muted='#7B7565', faint='#A9A290',
    accent='#4E7A9B', accent_dark='#3D6381', accent_soft='#E9F0F6',
    warm='#A56A38', warm_soft='#F6EBDD',
    danger='#B95D56', danger_soft='#F8E9E7', danger_border='#E4C6C2',
    success='#6F8F7C',
)

STYLES = Template("""
QWidget { font-family: 'Segoe UI'; font-size: 10pt; color: $ink; }
QMainWindow, QDialog { background: $bg; }
QLabel { color: $ink; background: transparent; }
QLabel[role="section"] { color: $muted; font-size: 9pt; font-weight: 700; }
QLabel[role="hint"] { color: $faint; font-size: 9pt; }

QFrame#header { background: $surface; border: none; border-bottom: 1px solid $border; }
QFrame#card { background: $surface; border: 1px solid $border; border-radius: 10px; }

QLabel#logo { background: $accent; color: white; border-radius: 9px; font-size: 15pt; font-weight: 700; }
QLabel#appTitle { font-size: 13pt; font-weight: 700; color: $ink; }
QLabel#appSubtitle { font-size: 9pt; color: $muted; }
QLabel#countChip { background: $accent_soft; color: $accent_dark; border-radius: 12px;
                   padding: 4px 14px; font-size: 9pt; font-weight: 600; }
QLabel#countLabel { color: $faint; font-size: 9pt; }
QLabel#emptyGlyph { font-size: 30pt; color: $border2; }
QLabel#emptyTitle { font-size: 11pt; font-weight: 700; color: $ink; }
QLabel#dialogFile { color: $accent_dark; font-family: Consolas; font-weight: 700; }

QPushButton { background: $surface; color: $ink; border: 1px solid $border2;
              border-radius: 7px; padding: 8px 14px; font-size: 10pt; font-weight: 600; }
QPushButton:hover { background: $surface2; border-color: $faint; }
QPushButton:pressed { background: $bg; }
QPushButton:disabled { color: $faint; background: $surface2; border-color: $border; }
QPushButton[variant="primary"] { background: $accent; color: white; border: none; }
QPushButton[variant="primary"]:hover { background: $accent_dark; }
QPushButton[variant="primary"]:pressed { background: #335470; }
QPushButton[variant="danger"] { background: $surface; color: $danger; border: 1px solid $danger_border; }
QPushButton[variant="danger"]:hover { background: $danger_soft; border-color: $danger; }
QPushButton[variant="danger"]:disabled { color: #CBB3B0; background: $surface2; border-color: $border; }
QPushButton[variant="ghost"] { background: transparent; border: 1px solid $border2;
                               padding: 5px 10px; font-size: 9pt; }
QPushButton[variant="ghost"]:hover { background: $surface2; }

QLineEdit, QTextEdit, QComboBox { background: $surface; border: 1px solid $border2;
                                  border-radius: 7px; padding: 7px 10px; selection-background-color: $accent_soft;
                                  selection-color: $ink; }
QLineEdit:focus, QTextEdit:focus, QComboBox:focus { border-color: $accent; }
QComboBox { padding: 6px 10px; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: $surface; border: 1px solid $border2;
                              selection-background-color: $accent_soft; selection-color: $ink;
                              outline: none; padding: 4px; }
QCheckBox { color: $muted; font-size: 9pt; spacing: 6px; background: transparent; }

QListWidget { background: transparent; border: none; outline: 0; }
QListWidget::item { border: none; }
QTextBrowser { background: transparent; border: none; }

QSplitter::handle { background: transparent; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $border2; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: $faint; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $border2; border-radius: 4px; min-width: 28px; }
QScrollBar::handle:horizontal:hover { background: $faint; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QStatusBar { background: $surface; border-top: 1px solid $border; color: $muted;
             font-size: 9pt; padding: 2px 8px; }
QStatusBar::item { border: none; }
QToolTip { background: $ink; color: $surface; border: none; padding: 4px 8px; }
""").substitute(P)


def plural(n, one, few, many):
    n = abs(n) % 100
    d = n % 10
    if 10 < n < 20: return many
    if d == 1: return one
    if 2 <= d <= 4: return few
    return many


def fmt_dt(iso, fmt="%d.%m.%Y"):
    try:
        return datetime.fromisoformat(iso).strftime(fmt)
    except Exception:
        return "—"


def section_label(text):
    lbl = QLabel(text)
    lbl.setProperty("role", "section")
    return lbl


class ModelItemDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(10, 64)

    def paint(self, painter, option, index):
        model = index.data(Qt.UserRole)
        if not model:
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        r = option.rect.adjusted(6, 3, -6, -3)
        selected = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)

        if selected:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(P['accent_soft']))
            painter.drawRoundedRect(r, 8, 8)
            painter.setBrush(QColor(P['accent']))
            painter.drawRoundedRect(QRect(r.left(), r.top() + 10, 3, r.height() - 20), 1.5, 1.5)
        elif hover:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(P['surface2']))
            painter.drawRoundedRect(r, 8, 8)

        w, o = 10, 4
        gx = r.left() + 14
        gy = r.top() + (r.height() - (w + o)) // 2
        pen = QPen(QColor(P['accent'] if selected else P['faint']))
        pen.setWidthF(1.4)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(gx, gy + o, w, w)
        painter.drawRect(gx + o, gy, w, w)
        painter.drawLine(gx, gy + o, gx + o, gy)
        painter.drawLine(gx + w, gy + o, gx + w + o, gy)
        painter.drawLine(gx, gy + o + w, gx + o, gy + w)
        painter.drawLine(gx + w, gy + o + w, gx + w + o, gy + w)

        text_x = r.left() + 42
        date_str = fmt_dt(model.get('created_at', ''), "%d.%m.%y")
        date_font = QFont('Segoe UI', 9)
        dw = QFontMetrics(date_font).horizontalAdvance(date_str)

        name_font = QFont('Segoe UI', 10, QFont.DemiBold)
        fm_name = QFontMetrics(name_font)
        avail = r.width() - 42 - dw - 26
        name = fm_name.elidedText(model['name'], Qt.ElideRight, max(avail, 40))
        painter.setFont(name_font)
        painter.setPen(QColor(P['ink']))
        painter.drawText(QRect(text_x, r.top() + 9, max(avail, 40), 20),
                         Qt.AlignLeft | Qt.AlignVCenter, name)

        painter.setFont(date_font)
        painter.setPen(QColor(P['warm']))
        painter.drawText(QRect(r.right() - dw - 12, r.top() + 9, dw, 20),
                         Qt.AlignRight | Qt.AlignVCenter, date_str)

        desc_font = QFont('Segoe UI', 9)
        fm_desc = QFontMetrics(desc_font)
        desc = fm_desc.elidedText(model.get('short_desc', ''), Qt.ElideRight, r.width() - 56)
        painter.setFont(desc_font)
        painter.setPen(QColor(P['muted']))
        painter.drawText(QRect(text_x, r.top() + 31, r.width() - 56, 18),
                         Qt.AlignLeft | Qt.AlignVCenter, desc)
        painter.restore()


class AddModelDialog(QDialog):
    def __init__(self, file_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Новая модель")
        self.resize(460, 380)

        layout = QFormLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.file_label = QLabel(os.path.basename(file_path))
        self.file_label.setObjectName("dialogFile")
        layout.addRow("Файл:", self.file_label)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Например: Жилой дом на Ленина")
        layout.addRow("Название:", self.name_input)

        self.short_desc_input = QLineEdit()
        self.short_desc_input.setPlaceholderText("Кратко для списка (1 строка)")
        layout.addRow("Краткое описание:", self.short_desc_input)

        self.full_desc_input = QTextEdit()
        self.full_desc_input.setPlaceholderText("Подробно: высота, материалы, год постройки…")
        self.full_desc_input.setMinimumHeight(90)
        layout.addRow("Полное описание:", self.full_desc_input)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Сохранить")
        save_btn.setProperty("variant", "primary")
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addRow(btn_layout)

    def get_data(self):
        return {
            "name": self.name_input.text().strip() or "Без названия",
            "short_desc": self.short_desc_input.text().strip() or "Нет описания",
            "full_desc": self.full_desc_input.toPlainText().strip() or "Подробное описание отсутствует.",
        }


class LibraryApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Библиотека архитектурных сооружений")
        self.resize(1240, 740)
        self.setMinimumSize(980, 620)

        self.models_db = self.load_db()
        self.current_model_id = None
        self.current_mesh_item = None
        self.current_wireframe = None
        self.view_distance = 15

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        content = QHBoxLayout()
        content.setContentsMargins(12, 12, 12, 12)
        main_splitter = QSplitter(Qt.Horizontal)
        main_splitter.setHandleWidth(10)
        main_splitter.addWidget(self._build_left_panel())
        main_splitter.addWidget(self._build_right_panel())
        main_splitter.setSizes([340, 880])
        main_splitter.setStretchFactor(1, 1)
        content.addWidget(main_splitter)
        root.addLayout(content, 1)

        self.statusBar().showMessage("Готово")

        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self.search_input.setFocus())
        QShortcut(QKeySequence(Qt.Key_Escape), self.search_input,
                  activated=lambda: self.search_input.clear())
        QShortcut(QKeySequence(Qt.Key_Delete), self.model_list, activated=self.delete_model)

        self.refresh_list()

    def _build_header(self):
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(64)
        lay = QHBoxLayout(header)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(12)

        logo = QLabel("⌂")
        logo.setObjectName("logo")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        t = QLabel("Библиотека архитектурных сооружений")
        t.setObjectName("appTitle")
        s = QLabel("Учёт и 3D-просмотр моделей · научно-исследовательская работа")
        s.setObjectName("appSubtitle")
        titles.addWidget(t)
        titles.addWidget(s)
        lay.addLayout(titles)
        lay.addStretch()

        self.count_chip = QLabel("0 моделей")
        self.count_chip.setObjectName("countChip")
        lay.addWidget(self.count_chip)
        return header

    def _build_left_panel(self):
        card = QFrame()
        card.setObjectName("card")
        card.setMinimumWidth(300)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.addWidget(section_label("СПИСОК МОДЕЛЕЙ"))
        head.addStretch()
        self.count_label = QLabel("0")
        self.count_label.setObjectName("countLabel")
        head.addWidget(self.count_label)
        lay.addLayout(head)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Поиск по названию или описанию…  (Ctrl+F)")
        self.search_input.textChanged.connect(self.refresh_list)
        lay.addWidget(self.search_input)

        sort_row = QHBoxLayout()
        sort_row.setSpacing(8)
        sort_lbl = QLabel("Сортировка:")
        sort_lbl.setProperty("role", "hint")
        sort_row.addWidget(sort_lbl)
        self.sort_combo = QComboBox()
        self.sort_combo.addItems([
            "По названию (А→Я)", "По названию (Я→А)",
            "Сначала новые", "Сначала старые",
            "По ID (возрастание)", "По ID (убывание)",
        ])
        self.sort_combo.currentIndexChanged.connect(self.refresh_list)
        sort_row.addWidget(self.sort_combo, 1)
        lay.addLayout(sort_row)

        self.model_list = QListWidget()
        self.model_list.setItemDelegate(ModelItemDelegate(self.model_list))
        self.model_list.setUniformItemSizes(True)
        self.model_list.setMouseTracking(True)
        self.model_list.viewport().setMouseTracking(True)
        self.model_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.model_list.currentItemChanged.connect(self.on_model_selected)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.model_list)
        self.stack.addWidget(self._build_empty_page())
        lay.addWidget(self.stack, 1)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        self.add_btn = QPushButton("＋  Добавить")
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.clicked.connect(self.add_new_model)
        self.del_btn = QPushButton("Удалить")
        self.del_btn.setProperty("variant", "danger")
        self.del_btn.setEnabled(False)
        self.del_btn.clicked.connect(self.delete_model)
        btns.addWidget(self.add_btn, 1)
        btns.addWidget(self.del_btn)
        lay.addLayout(btns)
        return card

    def _build_empty_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(8)
        glyph = QLabel("⌂")
        glyph.setObjectName("emptyGlyph")
        glyph.setAlignment(Qt.AlignCenter)
        self.empty_title = QLabel("Библиотека пуста")
        self.empty_title.setObjectName("emptyTitle")
        self.empty_title.setAlignment(Qt.AlignCenter)
        self.empty_hint = QLabel("Добавьте первую STL-модель здания")
        self.empty_hint.setProperty("role", "hint")
        self.empty_hint.setAlignment(Qt.AlignCenter)
        btn = QPushButton("＋  Добавить модель")
        btn.setProperty("variant", "primary")
        btn.clicked.connect(self.add_new_model)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(btn)
        row.addStretch()
        lay.addWidget(glyph)
        lay.addWidget(self.empty_title)
        lay.addWidget(self.empty_hint)
        lay.addSpacing(8)
        lay.addLayout(row)
        return page

    def _build_right_panel(self):
        panel = QWidget()
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(10)

        desc_card = QFrame()
        desc_card.setObjectName("card")
        desc_card.setMinimumHeight(150)
        dlay = QVBoxLayout(desc_card)
        dlay.setContentsMargins(16, 12, 16, 12)
        dlay.setSpacing(8)
        dlay.addWidget(section_label("ОПИСАНИЕ"))
        self.info_browser = QTextBrowser()
        dlay.addWidget(self.info_browser, 1)
        splitter.addWidget(desc_card)

        viewer_card = QFrame()
        viewer_card.setObjectName("card")
        viewer_card.setMinimumHeight(260)
        vlay = QVBoxLayout(viewer_card)
        vlay.setContentsMargins(12, 10, 12, 12)
        vlay.setSpacing(8)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        toolbar.addWidget(section_label("3D-ПРОСМОТР"))
        toolbar.addStretch()
        hint = QLabel("ЛКМ — вращение · колесо — масштаб")
        hint.setProperty("role", "hint")
        toolbar.addWidget(hint)
        self.edges_check = QCheckBox("Каркас")
        self.edges_check.setChecked(True)
        self.edges_check.stateChanged.connect(self._toggle_edges)
        toolbar.addWidget(self.edges_check)
        reset_btn = QPushButton("Сбросить вид")
        reset_btn.setProperty("variant", "ghost")
        reset_btn.clicked.connect(self._reset_view)
        toolbar.addWidget(reset_btn)
        vlay.addLayout(toolbar)

        self.viewer = gl.GLViewWidget()
        fmt = QSurfaceFormat()
        fmt.setSamples(4)
        self.viewer.setFormat(fmt)
        self.viewer.setBackgroundColor(237, 239, 242)
        self.viewer.setCameraPosition(distance=15, elevation=20, azimuth=45)
        vlay.addWidget(self.viewer, 1)
        splitter.addWidget(viewer_card)

        splitter.setSizes([210, 480])
        splitter.setStretchFactor(1, 1)
        lay.addWidget(splitter)
        return panel

    def load_db(self):
        if os.path.exists(DB_FILE):
            try:
                with open(DB_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                changed = False
                for m in data:
                    if "created_at" not in m:
                        m["created_at"] = datetime.now().isoformat(timespec="seconds")
                        changed = True
                    if "<br>" in m.get("full_desc", ""):
                        m["full_desc"] = m["full_desc"].replace("<br>", "\n")
                        changed = True
                if changed:
                    with open(DB_FILE, "w", encoding="utf-8") as f:
                        json.dump(data, f, ensure_ascii=False, indent=4)
                return data
            except Exception as e:
                print("Ошибка чтения базы:", e)
                try:
                    shutil.copy2(DB_FILE, DB_FILE + ".bak")
                except Exception:
                    pass
        return []

    def save_db(self):
        try:
            with open(DB_FILE, "w", encoding="utf-8") as f:
                json.dump(self.models_db, f, ensure_ascii=False, indent=4)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить базу: {e}")

    def refresh_list(self):
        selected_id = None
        cur = self.model_list.currentItem()
        if cur:
            selected_id = cur.data(Qt.UserRole)['id']

        self.model_list.blockSignals(True)
        self.model_list.clear()

        query = self.search_input.text().strip().lower()
        models = [m for m in self.models_db
                  if not query
                  or query in m['name'].lower()
                  or query in m.get('short_desc', '').lower()]

        idx = self.sort_combo.currentIndex()
        if idx == 0:
            models.sort(key=lambda m: m['name'].lower())
        elif idx == 1:
            models.sort(key=lambda m: m['name'].lower(), reverse=True)
        elif idx == 2:
            models.sort(key=lambda m: m.get('created_at', ''), reverse=True)
        elif idx == 3:
            models.sort(key=lambda m: m.get('created_at', ''))
        elif idx == 4:
            models.sort(key=lambda m: m.get('id', 0))
        elif idx == 5:
            models.sort(key=lambda m: m.get('id', 0), reverse=True)

        new_sel = None
        for m in models:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, m)
            self.model_list.addItem(item)
            if m['id'] == selected_id:
                new_sel = item
        self.model_list.blockSignals(False)

        total = len(self.models_db)
        self.count_chip.setText(f"{total} {plural(total, 'модель', 'модели', 'моделей')}")
        self.count_label.setText(f"{len(models)} из {total}" if query else str(total))

        if not self.models_db:
            self.empty_title.setText("Библиотека пуста")
            self.empty_hint.setText("Добавьте первую STL-модель здания")
            self.stack.setCurrentIndex(1)
            self.show_placeholder()
        elif not models:
            self.empty_title.setText("Ничего не найдено")
            self.empty_hint.setText(f"По запросу «{self.search_input.text().strip()}» совпадений нет")
            self.stack.setCurrentIndex(1)
            self.show_placeholder()
        else:
            self.stack.setCurrentIndex(0)
            if new_sel:
                self.model_list.setCurrentItem(new_sel)
            else:
                self.show_placeholder()

    def select_by_id(self, model_id):
        for i in range(self.model_list.count()):
            item = self.model_list.item(i)
            if item.data(Qt.UserRole)['id'] == model_id:
                self.model_list.setCurrentItem(item)
                return True
        return False

    def on_model_selected(self, current, previous):
        if current is None:
            self.show_placeholder()
            return
        m = current.data(Qt.UserRole)
        self.del_btn.setEnabled(True)
        if m['id'] == self.current_model_id:
            return
        self.current_model_id = m['id']

        err = self.load_3d_model(m['file_path'])

        name = html.escape(m['name'])
        desc = html.escape(m.get('full_desc', '')).replace("\n", "<br>")
        date = fmt_dt(m.get('created_at', ''), "%d.%m.%Y в %H:%M")
        fname = html.escape(m['file_path'])
        html_text = (
            f"<h2 style='color:{P['ink']}; margin:0 0 4px 0;'>{name}</h2>"
            f"<p style='color:{P['muted']}; font-size:9pt; margin:0 0 10px 0;'>"
            f"Добавлено: {date} &nbsp;·&nbsp; Файл: "
            f"<span style='font-family:Consolas; color:{P['accent_dark']};'>{fname}</span></p>"
            f"<p style='line-height:1.6; color:{P['ink']};'>{desc}</p>"
        )
        if err:
            html_text += f"<p style='color:{P['danger']};'>⚠ {html.escape(err)}</p>"
        self.info_browser.setHtml(html_text)

    def show_placeholder(self):
        self.current_model_id = None
        self.del_btn.setEnabled(False)
        self.clear_viewer()
        self.info_browser.setHtml(
            f"<p style='color:{P['faint']}; margin-top:20px;' align='center'>"
            f"Выберите модель из списка слева</p>")
        self.statusBar().showMessage("Готово")

    def clear_viewer(self):
        while self.viewer.items:
            self.viewer.removeItem(self.viewer.items[0])
        self.current_mesh_item = None
        self.current_wireframe = None

    @staticmethod
    def _model_face_colors(verts, faces):
        v0 = verts[faces[:, 0]]
        v1 = verts[faces[:, 1]]
        v2 = verts[faces[:, 2]]
        n = np.cross(v1 - v0, v2 - v0)
        length = np.linalg.norm(n, axis=1)
        length[length == 0] = 1.0
        n = n / length[:, None]

        key = np.array([0.35, -0.55, 0.75])
        key /= np.linalg.norm(key)
        fill = np.array([-0.60, 0.45, 0.25])
        fill /= np.linalg.norm(fill)

        d = 0.9 * np.abs(n @ key) + 0.1 * np.abs(n @ fill)
        t = 0.15 + 0.85 * np.clip(d, 0.0, 1.0)

        shadow = np.array([0.42, 0.40, 0.36])
        lit = np.array([0.94, 0.92, 0.88])
        rgb = shadow + (lit - shadow) * t[:, None]

        colors = np.ones((len(faces), 4), dtype=np.float32)
        colors[:, :3] = rgb
        return colors

    def load_3d_model(self, file_path):
        self.clear_viewer()
        full_path = os.path.join(BASE_DIR, file_path)
        if not os.path.exists(full_path):
            msg = f"Файл не найден: {file_path}"
            self.statusBar().showMessage("⚠ " + msg)
            return msg
        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            self.statusBar().showMessage(f"Загрузка {os.path.basename(full_path)}…")
            QApplication.processEvents()

            stl_mesh = mesh.Mesh.from_file(full_path)
            points = stl_mesh.points.reshape(-1, 3)
            if len(points) == 0:
                raise ValueError("Модель не содержит геометрии")

            center = (points.min(axis=0) + points.max(axis=0)) / 2.0
            points = points - center

            if len(points) > 1200000:
                verts = points.astype(np.float32)
                faces = np.arange(len(points), dtype=np.int32).reshape(-1, 3)
            else:
                verts, inverse = np.unique(points, axis=0, return_inverse=True)
                faces = inverse.reshape(-1, 3)

            face_colors = self._model_face_colors(verts, faces)
            md = gl.MeshData(vertexes=verts, faces=faces, faceColors=face_colors)

            max_size = float((verts.max(axis=0) - verts.min(axis=0)).max()) or 1.0
            z_min = float(verts[:, 2].min())

            grid = gl.GLGridItem()
            gs = max_size / 10.0
            grid.scale(gs, gs, 1)
            grid.translate(0, 0, z_min)
            grid.setColor((188, 184, 172, 130))
            self.viewer.addItem(grid)

            axes = gl.GLAxisItem()
            axes.setSize(x=max_size * 0.35, y=max_size * 0.35, z=max_size * 0.35)
            axes.translate(-max_size * 0.6, -max_size * 0.6, z_min)
            self.viewer.addItem(axes)

            self.current_mesh_item = gl.GLMeshItem(
                meshdata=md, smooth=False,
                shader=None, glOptions='opaque')
            self.viewer.addItem(self.current_mesh_item)

            dense = len(faces) > 60000
            self.edges_check.blockSignals(True)
            self.edges_check.setChecked(not dense)
            self.edges_check.setEnabled(not dense)
            self.edges_check.blockSignals(False)

            self.current_wireframe = gl.GLMeshItem(
                meshdata=md, smooth=False,
                drawFaces=False, drawEdges=True,
                edgeColor=(0.24, 0.29, 0.35, 0.32),
                glOptions='translucent')
            self.current_wireframe.setVisible(not dense)
            self.viewer.addItem(self.current_wireframe)

            self.view_distance = max_size * 2.2
            self.viewer.setCameraPosition(distance=self.view_distance, elevation=28, azimuth=45)

            v = f"{len(verts):,}".replace(",", " ")
            f_ = f"{len(faces):,}".replace(",", " ")
            note = "  ·  каркас выкл (много полигонов)" if dense else ""
            self.statusBar().showMessage(
                f"{os.path.basename(full_path)}  ·  вершин: {v}  ·  полигонов: {f_}{note}")
            return None
        except Exception as e:
            msg = f"Ошибка загрузки модели: {e}"
            self.statusBar().showMessage("⚠ " + msg)
            return msg
        finally:
            QApplication.restoreOverrideCursor()

    def _toggle_edges(self, state):
        if self.current_wireframe:
            self.current_wireframe.setVisible(bool(state))

    def _reset_view(self):
        self.viewer.opts['center'] = pg.Vector(0, 0, 0)
        if self.current_mesh_item:
            self.viewer.setCameraPosition(distance=self.view_distance, elevation=28, azimuth=45)
        else:
            self.viewer.setCameraPosition(distance=15, elevation=20, azimuth=45)

    def add_new_model(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Выберите 3D-модель", "", "3D-модель STL (*.stl)")
        if not file_path:
            return
        dialog = AddModelDialog(file_path, self)
        if dialog.exec_() != QDialog.Accepted:
            return
        data = dialog.get_data()

        filename = os.path.basename(file_path)
        base, ext = os.path.splitext(filename)
        candidate = filename
        n = 1
        src_norm = os.path.normcase(os.path.abspath(file_path))
        while True:
            dest = os.path.join(BASE_DIR, candidate)
            if os.path.normcase(dest) == src_norm or not os.path.exists(dest):
                break
            candidate = f"{base}_{n}{ext}"
            n += 1
        dest_path = os.path.join(BASE_DIR, candidate)

        if os.path.normcase(os.path.abspath(file_path)) != os.path.normcase(dest_path):
            try:
                shutil.copy2(file_path, dest_path)
            except Exception as e:
                QMessageBox.warning(self, "Ошибка", f"Не удалось скопировать файл: {e}")
                return

        new_id = max((m.get('id', 0) for m in self.models_db), default=0) + 1
        self.models_db.append({
            "id": new_id,
            "name": data["name"],
            "short_desc": data["short_desc"],
            "full_desc": data["full_desc"],
            "file_path": candidate,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        })
        self.save_db()
        self.search_input.clear()
        self.refresh_list()
        self.select_by_id(new_id)
        self.statusBar().showMessage(f"Модель добавлена: {data['name']}")

    def delete_model(self):
        cur = self.model_list.currentItem()
        if cur is None:
            return
        m = cur.data(Qt.UserRole)
        reply = QMessageBox.question(
            self, "Подтверждение удаления",
            f"Удалить модель «{m['name']}» из библиотеки?\n\nЭто действие нельзя отменить.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return

        self.models_db = [x for x in self.models_db if x['id'] != m['id']]
        self.save_db()

        if not any(x['file_path'] == m['file_path'] for x in self.models_db):
            fp = os.path.join(BASE_DIR, m['file_path'])
            if os.path.exists(fp):
                try:
                    os.remove(fp)
                except Exception as e:
                    print(f"Не удалось удалить файл: {e}")

        self.current_model_id = None
        self.refresh_list()
        self.statusBar().showMessage(f"Модель удалена: {m['name']}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLES)
    window = LibraryApp()
    window.show()
    sys.exit(app.exec_())