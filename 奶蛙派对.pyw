import os
import random
import sys
import tempfile
import time
import wave
import winsound
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton,
    QScrollArea, QSizePolicy, QSpinBox, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

local = Path(os.environ["LOCALAPPDATA"])
resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
bundled_laugh_dir = resource_root / "naiwa-media"
local_laugh_dir = local / "DesktopPets" / "Naiwa" / "naiwa-pet"
default_laugh_dir = bundled_laugh_dir if bundled_laugh_dir.is_dir() else local_laugh_dir
laugh_dir = Path(os.environ.get("NAIWA_MEDIA_DIR", default_laugh_dir))
motions = {"站立": range(0, 1), "大笑片段": range(45, 145, 2), "笑倒片段": range(350, 438, 2)}
laugh_frames = sorted((laugh_dir / "frames").glob("*.png"))
if len(laugh_frames) < 438 or not (laugh_dir / "naiwa.wav").is_file():
    raise SystemExit(f"找不到完整的大笑奶蛙素材。请在 {laugh_dir} 放置 frames/ 和 naiwa.wav。")


assets = resource_root / "naiwa-gallery-assets"
catalog = {
    "大笑原版": {"捧腹大笑": None, "站立": None, "大笑片段": None, "笑倒片段": None},
    "搞怪剧场": {
        "抱肚行走": ("studio", "walk"), "举手跳笑": ("studio", "victory"),
        "坐下啃脚趾": ("studio", "sit"), "弯腰大笑": ("studio", "laugh"),
        "趴地吐舌": ("studio", "stretch"), "认真思考": ("studio", "think"),
        "面条乱舞": ("studio", "noodle_dance"), "肚皮打鼓": ("studio", "belly_drum"),
        "麻花扭身": ("studio", "pretzel_twist"), "突然石化": ("studio", "freeze"),
        "戏精假摔": ("studio", "fake_faint"), "大脑加载中": ("studio", "brain_loading"),
        "屁股朝天偷看": ("studio", "play_bow"),
    },
    "桌面日常": {
        "趴地爬行": ("desktop", "crawl"), "趴下准备": ("desktop", "crawl_down"),
        "抬身起来": ("desktop", "crawl_up"), "摸肚子": ("desktop", "idle_belly"),
        "悠闲发呆": ("desktop", "idle_relax"), "放空": ("desktop", "idle_special"),
        "切换姿势": ("desktop", "idle_transition"), "桌面大笑": ("desktop", "laugh"),
        "蹲姿": ("desktop", "squat"), "慢慢蹲下": ("desktop", "squat_down"),
        "从蹲姿站起": ("desktop", "squat_up"),
    },
    "经典动作": {
        "被拎起来": ("classic", "dragged"), "原地发呆": ("classic", "idle"),
        "哈哈大笑": ("classic", "laugh"), "放松一下": ("classic", "relax"),
        "打盹睡觉": ("classic", "sleep"), "悠闲散步": ("classic", "walk"),
        "挥手打招呼": ("classic", "wave"),
    },

}
clips = {}
for group, entries in catalog.items():
    for name, location in entries.items():
        if location is None:
            clips[name] = tuple(laugh_frames[i] for i in motions.get(name, range(1)))
        else:
            frames = tuple(sorted(assets.joinpath(*location).glob("*.webp")))
            if frames:
                clips[name] = frames

alternate_poses = [name for name in clips if name not in catalog["大笑原版"]]
if not alternate_poses:
    alternate_poses = list(motions)


@lru_cache(maxsize=512)
def sprite(path, width, height=0):
    image = QPixmap(str(path))
    if height:
        return image.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
    return image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)


class PreviewCard(QToolButton):
    def __init__(self, name, frames):
        super().__init__()
        self.frames = frames
        self.poster = frames[min(len(frames)-1, len(frames)*3//4)]
        self.setText(name)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(140, 112))
        self.setMinimumSize(146, 158)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("点击添加" + name)
        self.setIcon(QIcon(sprite(self.poster, 140, 112)))

    def preview(self, now):
        if self.underMouse() or self.hasFocus():
            frame = self.frames[int(now * 9) % len(self.frames)]
            self.setIcon(QIcon(sprite(frame, 140, 112)))
        else:
            self.setIcon(QIcon(sprite(self.poster, 140, 112)))


class Frog(QLabel):
    def __init__(self, party, kind, width, slot=None):
        super().__init__()
        self.party, self.kind, self.width_px = party, kind, width
        self.setAccessibleName(kind)
        self.slot = slot
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if slot is not None:
            self.setFixedSize(slot.size())
        self.started = None
        self.follow_performance = False
        self.hold_last = False
        self.drag_offset = None
        self.phase = random.randrange(8)
        self.prev = None
        self.frame_override = None
        self.travel_x, self.travel_y = random.choice((-1, 1)), random.choice((-1, 1))
        self.travel_fraction = QPoint(0, 0)
        self.setWindowFlags(
            Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("双击互动 · 拖动摆放 · 右键添加更多")
        self.render(time.monotonic())

    def render(self, now):
        frame = self.frame_override
        if frame is None and self.started is not None:
            elapsed = max(0, now - self.started)
            if self.follow_performance:
                index = performance_index(elapsed)
            else:
                index = int(elapsed * 30)
            if index < len(laugh_frames):
                frame = laugh_frames[index]
            else:
                self.started = None
                if self.hold_last:
                    frame = self.frame_override = laugh_frames[-1]
        if frame is None:
            clip = clips[self.kind]
            frame = clip[(int(now * 12) + self.phase) % len(clip)]
        if self.slot is None:
            key = (frame, self.width_px, 0)
        else:
            width = max(1, min(self.width_px, self.width() - 16))
            height = max(1, self.height() - 16)
            key = (frame, width, height)
        if key != self.prev:
            self.setPixmap(sprite(*key))
            if self.slot is None:
                self.adjustSize()
            self.prev = key

    def activate(self, play_sound=True):
        self.frame_override = None
        self.hold_last = False
        self.follow_performance = False
        self.started = time.monotonic()
        if play_sound:
            self.party.play_manual_laugh()

    def roam(self):
        if self.drag_offset is not None or self.underMouse() or self.party.menu_open:
            return
        area = self.screen().availableGeometry()
        x, y = self.x(), self.y()
        max_x = max(area.left(), area.right() - self.width() + 1)
        max_y = max(area.top(), area.bottom() - self.height() + 1)
        if x <= area.left():
            self.travel_x = 1
        elif x >= max_x:
            self.travel_x = -1
        if y <= area.top():
            self.travel_y = 1
        elif y >= max_y:
            self.travel_y = -1
        offset = self.travel_fraction
        offset += QPoint(3 * self.travel_x, self.travel_y)
        next_x = x + offset.x() // 2
        next_y = y + offset.y() // 2
        self.travel_fraction = QPoint(offset.x() % 2, offset.y() % 2)
        self.move(min(max_x, max(area.left(), next_x)), min(max_y, max(area.top(), next_y)))


    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.activate()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None:
            if self.slot is not None:
                self.slot = None
                self.setMinimumSize(0, 0)
                self.setMaximumSize(16777215, 16777215)
                self.prev = None
                self.render(time.monotonic())
                self.drag_offset = self.rect().center()
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        self.drag_offset = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        more = menu.addMenu("添加更多奶蛙")
        for group, entries in catalog.items():
            section = more.addMenu(group)
            for kind in entries:
                if kind in clips:
                    section.addAction(kind, lambda kind=kind: self.party.add(kind))
        menu.addAction("播放大笑", lambda: self.activate())
        menu.addAction("打开奶蛙派对", self.party.show_panel)
        menu.addAction("收起这只", lambda: self.party.remove(self))
        self.party.menu_open = True
        try:
            menu.exec(event.globalPos())
        finally:
            self.party.menu_open = False


def grid_slots(area, count):
    columns = max(1, round((count * area.width() / area.height()) ** 0.5))
    rows = (count + columns - 1) // columns
    base, extra = divmod(count, rows)
    for row in range(rows):
        row_count = base + (row < extra)
        top = round(row * area.height() / rows)
        bottom = round((row + 1) * area.height() / rows)
        for col in range(row_count):
            left = round(col * area.width() / row_count)
            right = round((col + 1) * area.width() / row_count)
            yield QRect(area.left() + left, area.top() + top, right - left, bottom - top)


GAZE_LAST_FRAME = 40
GAZE_DURATION = 4.2
INTRO_DURATION = 5.65
LAUGH_AUDIO = laugh_dir / "naiwa.wav"
# The first audible laugh in the original recording starts at 1.76 seconds.
LAUGH_LEAD_IN = 1.76
with wave.open(str(LAUGH_AUDIO), "rb") as source:
    LAUGH_DURATION = source.getnframes() / source.getframerate() - LAUGH_LEAD_IN
PERFORMANCE_END = GAZE_DURATION + LAUGH_DURATION
INTRO_BEATS = (
    (GAZE_DURATION, 2, "分成 2 只"),
    (4.65, 4, "展开到 4 只"),
    (5.15, 2, "切回 2 只"),
    (INTRO_DURATION, None, "铺满屏幕"),
)


def intro_count(elapsed, total):
    _, count, label = next(beat for beat in reversed(INTRO_BEATS) if elapsed >= beat[0])
    return total if count is None else min(count, total), label


def performance_index(elapsed):
    first_frame = round(LAUGH_LEAD_IN * 30)
    remaining = len(laugh_frames) - first_frame
    return first_frame + int(min(1, max(0, elapsed) / LAUGH_DURATION) * remaining)


def performance_frame(elapsed):
    index = performance_index(elapsed - GAZE_DURATION)
    return laugh_frames[min(len(laugh_frames) - 1, index)]


def gaze_frame(elapsed):
    index = 0 if elapsed < 1.1 else min(GAZE_LAST_FRAME, round((elapsed - 1.1) * 22))
    return laugh_frames[index]


def hero_slot(area):
    box = QRect(0, 0, round(area.width() * 0.62), round(area.height() * 0.78))
    box.moveCenter(area.center())
    return box


class StagePreview(QWidget):
    def __init__(self, party):
        super().__init__()
        self.party = party
        self.started = None
        self.setMinimumHeight(225)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.poses = [clips[name] for name in alternate_poses]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)

    def replay(self):
        self.started = time.monotonic()
        self.timer.start(50)
        self.advance()

    def advance(self):
        if not self.isVisible() or self.window().isMinimized():
            self.timer.stop()
            self.started = None
            self.party.phase.setText("桌面布局预览")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        screen = self.party.screen().availableGeometry()
        room = self.rect().adjusted(9, 6, -9, -6)
        size = screen.size().scaled(room.size(), Qt.AspectRatioMode.KeepAspectRatio)
        desktop = QRect(QPoint(), size)
        desktop.moveCenter(room.center())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#193c35"))
        painter.drawRoundedRect(desktop, 12, 12)
        if desktop.height() < 20:
            return
        field = desktop.adjusted(5, 5, -5, -11)
        cells = list(grid_slots(field, self.party.count.value()))
        elapsed = None if self.started is None else time.monotonic() - self.started
        final = elapsed is None or elapsed >= PERFORMANCE_END
        if elapsed is not None and elapsed >= PERFORMANCE_END + 1.5:
            self.timer.stop()
            self.started = None
        hero = elapsed is not None and elapsed < GAZE_DURATION
        if hero:
            phase = "大奶蛙盯着你"
            cells = [hero_slot(field)]
        elif final:
            phase = "各自换动作"
        elif elapsed < INTRO_DURATION:
            count, phase = intro_count(elapsed, len(cells))
            cells.sort(key=lambda cell: (cell.center() - field.center()).manhattanLength())
            cells = cells[:count]
        else:
            phase = "同步大笑"
        label = "桌面布局预览" if self.started is None else phase
        if self.party.phase.text() != label:
            self.party.phase.setText(label)
        for i, cell in enumerate(cells):
            if hero:
                frame = gaze_frame(elapsed)
                target = cell.width() - 5
            else:
                if final:
                    frames = self.poses[i % len(self.poses)]
                    index = len(frames) // 3 if self.started is None else int(elapsed * 10) % len(frames)
                    frame = frames[index]
                else:
                    frame = performance_frame(elapsed)
                ratio = desktop.width() / screen.width()
                target = min(cell.width() - 5, round(self.party.width_choice.value() * ratio))
            pixmap = sprite(frame, max(1, target), max(1, cell.height() - 4))
            painter.drawPixmap(cell.center().x() - pixmap.width() // 2,
                               cell.center().y() - pixmap.height() // 2, pixmap)
        painter.setBrush(QColor("#2a5447"))
        painter.drawRoundedRect(QRect(desktop.left()+5, desktop.bottom()-7,
                                     desktop.width()-10, 4), 2, 2)


class Party(QWidget):
    kinds = list(clips)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("奶蛙派对")
        self.resize(960, 650)
        self.setMinimumSize(725, 510)
        self.setStyleSheet("""
            QWidget { background: #f8f5eb; color: #26332b; font: 14px "Microsoft YaHei UI"; }
            QLabel#title { font-size: 36px; font-weight: 700; }
            QLabel#subtitle, QLabel#status { color: #525f50; }
            QTabWidget::pane { border: 0; }
            QTabBar::tab { padding: 10px 16px; margin-right: 4px; color: #465649; }
            QTabBar::tab:selected { color: #24523c; font-weight: 700; border-bottom: 3px solid #24523c; }
            QFrame#settings { background: #eeecdc; border: 1px solid #dadcca; border-radius: 14px; }
            QFrame#settings QLabel, QFrame#settings QCheckBox { background: transparent; }
            QLabel#section { font-size: 17px; font-weight: 700; }
            QPushButton#primary { min-height: 24px; }
            QScrollArea { border: 0; }
            QScrollBar:vertical { background: #ebe8da; width: 9px; border-radius: 4px; }
            QScrollBar::handle:vertical { background: #a6ad90; min-height: 24px; border-radius: 4px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
            QToolButton, QPushButton, QSpinBox, QComboBox {
                background: #fffdf5; border: 1px solid #dcdcca; border-radius: 12px; padding: 8px;
            }
            QPushButton#primary { background: #24523c; color: white; border-color: #24523c; font-weight: 700; }
            QToolButton:hover { background: #f1ebc9; border-color: #8c976d; }
            QPushButton:hover, QComboBox:hover { border-color: #768966; }
            QToolButton:focus, QPushButton:focus, QComboBox:focus, QSpinBox:focus { border: 2px solid #517a52; }
        """)
        self.frogs = []
        self.menu_open = False
        self.opening = []
        self.intro = None
        self.hero = None
        self.performance_started = None
        self.party_audio = None
        self.settings = QSettings("NaiwaParty", "Desktop")
        self.transition = QComboBox()
        self.transition.setAccessibleName("换动作方式")
        self.transition.addItems(["从左到右", "从上到下", "从中间向外", "整屏同时换"])
        self.transition.setCurrentText(self.settings.value("transition", "从左到右", str))
        self.transition.currentTextChanged.connect(
            lambda mode: self.settings.setValue("transition", mode)
        )
        self.cards = {}
        self.count = QSpinBox()
        self.count.setRange(1, 60)
        self.count.setValue(24)
        self.width_choice = QSpinBox()
        self.width_choice.setRange(120, 360)
        self.width_choice.setValue(240)
        self.width_choice.setSuffix(" px")
        self.width_choice.valueChanged.connect(self.resize_frogs)
        self.motion = QCheckBox("单只奶蛙走动")
        self.motion.setChecked(True)
        self.sound = QCheckBox("大笑声音")
        self.sound.setChecked(True)
        self.sound.toggled.connect(self.on_sound_changed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(12)
        title = QLabel("奶蛙派对")
        title.setObjectName("title")
        layout.addWidget(title)
        self.tabs = QTabWidget()
        stage = QWidget()
        stage_layout = QVBoxLayout(stage)
        stage_layout.setContentsMargins(0, 12, 0, 0)
        split = QHBoxLayout()
        split.setSpacing(18)
        left = QVBoxLayout()
        heading = QLabel("桌面预览")
        heading.setObjectName("section")
        left.addWidget(heading)
        self.stage_preview = StagePreview(self)
        left.addWidget(self.stage_preview, 1)
        transport = QHBoxLayout()
        self.button(transport, "播放预览", self.stage_preview.replay)
        self.phase = QLabel("桌面布局预览")
        transport.addWidget(self.phase)
        transport.addStretch()
        left.addLayout(transport)
        split.addLayout(left, 1)

        settings_panel = QFrame()
        settings_panel.setObjectName("settings")
        settings_panel.setFixedWidth(236)
        settings_layout = QVBoxLayout(settings_panel)
        settings_layout.setContentsMargins(14, 14, 14, 14)
        settings_heading = QLabel("启动设置")
        settings_heading.setObjectName("section")
        settings_layout.addWidget(settings_heading)
        form = QFormLayout()
        form.addRow("数量", self.count)
        form.addRow("最大宽度", self.width_choice)
        form.addRow("换动作", self.transition)
        settings_layout.addLayout(form)
        settings_layout.addWidget(self.sound)
        settings_layout.addWidget(self.motion)
        settings_layout.addStretch()
        launch = QPushButton("一键启动")
        launch.setObjectName("primary")
        launch.clicked.connect(self.launch_laugh)
        settings_layout.addWidget(launch)
        split.addWidget(settings_panel)
        stage_layout.addLayout(split, 1)
        self.count.valueChanged.connect(self.stage_preview.update)
        self.width_choice.valueChanged.connect(self.stage_preview.update)
        self.tabs.addTab(stage, "派对控制")

        library = QWidget()
        library_layout = QVBoxLayout(library)
        library_layout.setContentsMargins(0, 12, 0, 0)
        bar = QHBoxLayout()
        self.filter = QComboBox()
        self.filter.setAccessibleName("动作分类")
        self.filter.addItems(["全部动作", *catalog])
        self.filter.currentTextChanged.connect(self.update_cards)
        bar.addWidget(self.filter)
        bar.addStretch()
        self.button(bar, "铺满所选动作", self.fill)
        library_layout.addLayout(bar)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.gallery = QWidget()
        self.grid = QGridLayout(self.gallery)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.grid.setContentsMargins(0, 0, 6, 0)
        self.grid.setSpacing(10)
        scroll.setWidget(self.gallery)
        library_layout.addWidget(scroll, 1)
        for kind, frames in clips.items():
            card = PreviewCard(kind, frames)
            card.clicked.connect(lambda checked=False, kind=kind: self.add(kind))
            self.cards[kind] = card
        self.update_cards()
        self.tabs.addTab(library, "手动选角")
        layout.addWidget(self.tabs, 1)
        actions = QHBoxLayout()
        self.button(actions, "全部大笑", self.laugh_all)
        self.button(actions, "全部收起", self.clear)
        actions.addStretch()
        layout.addLayout(actions)
        self.status = QLabel()
        self.status.setObjectName("status")
        layout.addWidget(self.status)
        self.refresh_status()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)
        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self.preview_cards)
        self.preview_timer.start(110)

    def update_cards(self):
        group = self.filter.currentText()
        kinds = self.kinds if group == "全部动作" else [kind for kind in catalog[group] if kind in clips]
        for card in self.cards.values():
            self.grid.removeWidget(card)
            card.hide()
        columns = 4 if self.width() >= 780 else 3
        for i, kind in enumerate(kinds):
            card = self.cards[kind]
            self.grid.addWidget(card, i // columns, i % columns)
            card.show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.cards:
            self.update_cards()

    def preview_cards(self):
        if not self.isVisible() or self.isMinimized():
            return
        now = time.monotonic()
        for card in self.cards.values():
            if card.isVisible() and not card.visibleRegion().isEmpty():
                card.preview(now)

    def button(self, row, label, action):
        button = QPushButton(label)
        button.clicked.connect(action)
        row.addWidget(button)
        return button

    def refresh_status(self):
        self.status.setText(f"桌面上有 {len(self.frogs)} 只奶蛙")

    def show_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def add(self, kind, slot=None, visible=True):
        if len(self.frogs) >= 60:
            self.status.setText("已放置 60 只。收起几只后可以继续添加。")
            return
        frog = Frog(self, kind, self.width_choice.value(), slot)
        if slot is None:
            area = self.screen().availableGeometry()
            x = random.randint(area.left(), max(area.left(), area.right() - frog.width()))
            y = random.randint(area.top(), max(area.top(), area.bottom() - frog.height()))
        else:
            x, y = slot.x(), slot.y()
        frog.move(x, y)
        self.frogs.append(frog)
        if visible:
            frog.show()
        self.refresh_status()
        return frog

    def launch_laugh(self):
        self.clear()
        if self.sound.isChecked():
            self.prepare_party_audio()
        self.populate(["捧腹大笑"], visible=False)
        area = self.screen().availableGeometry()
        center = area.center()
        lineup = sorted(self.frogs, key=lambda frog:
                        (frog.geometry().center() - center).manhattanLength())
        spotlight = hero_slot(area)
        self.hero = Frog(self, "站立", spotlight.width(), spotlight)
        self.hero.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hero.setWindowFlag(Qt.WindowType.WindowTransparentForInput, True)
        self.hero.move(spotlight.topLeft())
        self.intro = (time.monotonic(), lineup)
        self.advance_intro(time.monotonic())
        self.showMinimized()

    def dismiss_hero(self):
        if self.hero is not None:
            self.hero.close()
            self.hero.deleteLater()
            self.hero = None

    def advance_intro(self, now):
        started, lineup = self.intro
        elapsed = now - started
        if elapsed < GAZE_DURATION:
            self.hero.frame_override = gaze_frame(elapsed)
            self.hero.render(now)
            if not self.hero.isVisible():
                self.hero.show()
            return
        self.dismiss_hero()
        if self.performance_started is None:
            self.performance_started = now
            if self.sound.isChecked():
                self.play_laugh(self.prepare_party_audio())
        count, _ = intro_count(elapsed, len(lineup))
        frame = performance_frame(GAZE_DURATION + now - self.performance_started)
        for i, frog in enumerate(lineup):
            if i >= count:
                frog.hide()
                continue
            frog.frame_override = frame
            frog.render(now)
            if not frog.isVisible():
                frog.show()
        if elapsed >= INTRO_DURATION:
            self.intro = None
            self.begin_group_laugh(lineup)

    def begin_group_laugh(self, lineup):
        for frog in lineup:
            frog.frame_override = None
            frog.follow_performance = True
            frog.hold_last = True
            frog.started = self.performance_started
        poses = alternate_poses[:]
        random.shuffle(poses)
        delays = self.transition_delays(lineup)
        end = self.performance_started + LAUGH_DURATION
        self.opening = [
            (end + delay, frog, poses[i % len(poses)])
            for i, (frog, delay) in enumerate(zip(lineup, delays))
        ]

    def transition_delays(self, lineup):
        mode = self.transition.currentText()
        bounds = self.screen().availableGeometry()
        centers = [frog.geometry().center() for frog in lineup]
        if not centers:
            return []
        if mode == "从左到右":
            ranks = [p.x() for p in centers]
        elif mode == "从上到下":
            ranks = [p.y() for p in centers]
        elif mode == "从中间向外":
            ranks = [round(((p.x()-bounds.center().x()) / bounds.width()) ** 2
                           + ((p.y()-bounds.center().y()) / bounds.height()) ** 2, 3)
                     for p in centers]
        else:
            return [0] * len(centers)
        low, high = min(ranks), max(ranks)
        return [1.1 * (rank - low) / max(high - low, 0.001) for rank in ranks]

    def finish_opening(self, now):
        pending = []
        for when, frog, kind in self.opening:
            if when > now:
                pending.append((when, frog, kind))
            else:
                frog.kind = kind
                frog.hold_last = False
                frog.frame_override = None
                frog.started = None
                frog.setAccessibleName(kind)
        self.opening = pending

    def resize_frogs(self, width):
        now = time.monotonic()
        for frog in self.frogs:
            frog.width_px = width
            frog.prev = None
            frog.render(now)
            area = frog.screen().availableGeometry()
            frog.move(
                max(area.left(), min(frog.x(), area.right() - frog.width() + 1)),
                max(area.top(), min(frog.y(), area.bottom() - frog.height() + 1)),
            )

    def prepare_party_audio(self):
        if self.party_audio is None:
            self.party_audio = tempfile.TemporaryDirectory(prefix="naiwa-party-audio-")
            path = Path(self.party_audio.name) / "laugh.wav"
            with wave.open(str(LAUGH_AUDIO), "rb") as source:
                source.setpos(round(LAUGH_LEAD_IN * source.getframerate()))
                with wave.open(str(path), "wb") as output:
                    output.setparams(source.getparams())
                    output.writeframes(source.readframes(source.getnframes()))
        return Path(self.party_audio.name) / "laugh.wav"

    def play_laugh(self, path=LAUGH_AUDIO):
        if self.sound.isChecked():
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)

    def play_manual_laugh(self):
        if self.performance_started is None or time.monotonic() >= self.performance_started + LAUGH_DURATION:
            self.play_laugh()

    def on_sound_changed(self, enabled):
        if not enabled:
            winsound.PlaySound(None, 0)

    def remove(self, frog):
        self.frogs.remove(frog)
        if self.intro is not None and frog in self.intro[1]:
            self.intro[1].remove(frog)
        self.opening = [pending for pending in self.opening if pending[1] is not frog]
        frog.close()
        frog.deleteLater()
        self.refresh_status()

    def fill(self):
        self.clear()
        group = self.filter.currentText()
        kinds = self.kinds if group == "全部动作" else [kind for kind in catalog[group] if kind in clips]
        if kinds:
            self.populate(kinds)

    def populate(self, kinds, visible=True):
        area = self.screen().availableGeometry()
        for i, slot in enumerate(grid_slots(area, self.count.value())):
            self.add(kinds[i % len(kinds)], slot, visible=visible)

    def laugh_all(self):
        for i, frog in enumerate(self.frogs):
            frog.activate(i == 0)

    def clear(self):
        self.dismiss_hero()
        self.performance_started = None
        self.intro = None
        self.opening.clear()
        for frog in self.frogs[:]:
            self.remove(frog)
        winsound.PlaySound(None, 0)

    def tick(self):
        now = time.monotonic()
        if self.intro is not None:
            self.advance_intro(now)
        if self.opening and now >= min(when for when, _, _ in self.opening):
            self.finish_opening(now)
        for frog in self.frogs:
            if not frog.isVisible():
                continue
            frog.render(now)
            if self.motion.isChecked() and frog.slot is None:
                frog.roam()

    def closeEvent(self, event):
        self.clear()
        if self.party_audio is not None:
            self.party_audio.cleanup()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    party = Party()
    party.show()
    if "--laugh" in sys.argv:
        QTimer.singleShot(250, party.launch_laugh)
    sys.exit(app.exec())
