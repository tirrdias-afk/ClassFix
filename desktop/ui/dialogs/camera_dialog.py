"""Суретке түсіру терезесі: компьютердің камерасы арқылы сынған заттың фотосын алу."""
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtMultimedia import QCamera, QImageCapture, QMediaCaptureSession, QMediaDevices
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout

from ui.theme import themed_text
from ui.widgets import MessageLabel


def image_to_jpeg(image: QImage, max_side: int = 1600) -> bytes:
    """Суретті JPEG байттарына айналдыру (үлкен болса — кішірейтеміз)."""
    if max(image.width(), image.height()) > max_side:
        image = image.scaled(max_side, max_side, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buf, "JPG", 85)
    return bytes(data)


class CameraDialog(QDialog):
    """Камерадан сурет түсіріп, JPEG байттарын self.photo-ға сақтайды."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Суретке түсіру")
        self.setMinimumSize(720, 600)
        self.photo: bytes | None = None
        self.camera = None

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Суретке түсіру", decorate=True)
        self.message = MessageLabel()

        # 0 — камера көрінісі, 1 — түсірілген сурет
        self.stack = QStackedWidget()
        self.video = QVideoWidget()
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self.video)
        self.stack.addWidget(self.preview)

        self.shoot_btn = QPushButton("📸  Түсіру")
        self.shoot_btn.clicked.connect(self.shoot)
        self.retake_btn = QPushButton("🔄  Қайта түсіру")
        self.retake_btn.setObjectName("secondary")
        self.retake_btn.clicked.connect(self.retake)
        self.use_btn = QPushButton("✔  Қолдану")
        self.use_btn.clicked.connect(self.accept)
        cancel = QPushButton("Болдырмау")
        cancel.setObjectName("secondary")
        cancel.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addWidget(cancel)
        row.addStretch()
        for b in (self.retake_btn, self.shoot_btn, self.use_btn):
            row.addWidget(b)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.addWidget(heading)
        layout.addWidget(self.message)
        layout.addWidget(self.stack, 1)
        layout.addLayout(row)

        self.start_camera()
        self.retake()

    def start_camera(self):
        device = QMediaDevices.defaultVideoInput()
        if device.isNull():
            self.message.show_error("Камера табылмады. «Файлдан таңдау» батырмасын пайдаланыңыз.")
            self.shoot_btn.setEnabled(False)
            return
        self.camera = QCamera(device)
        self.capture = QImageCapture()
        self.session = QMediaCaptureSession()
        self.session.setCamera(self.camera)
        self.session.setImageCapture(self.capture)
        self.session.setVideoOutput(self.video)
        self.capture.imageCaptured.connect(self.on_captured)
        self.capture.errorOccurred.connect(lambda *_: self.message.show_error("Суретке түсіру мүмкін болмады"))
        self.camera.errorOccurred.connect(lambda *_: self.message.show_error("Камера қатесі: камера бос емес не рұқсат жоқ"))
        self.camera.start()

    def shoot(self):
        if self.camera and self.capture.isReadyForCapture():
            self.capture.capture()
        else:
            self.message.show_error("Камера әлі дайын емес, бір сәт күтіңіз")

    def on_captured(self, _id: int, image: QImage):
        self.photo = image_to_jpeg(image)
        self.preview.setPixmap(QPixmap.fromImage(image).scaled(
            self.stack.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.stack.setCurrentIndex(1)
        self.shoot_btn.hide()
        self.retake_btn.show()
        self.use_btn.show()
        self.message.show_success("Сурет түсірілді. «Қолдану» басыңыз немесе қайта түсіріңіз.")

    def retake(self):
        self.photo = None
        self.stack.setCurrentIndex(0)
        self.shoot_btn.show()
        self.retake_btn.hide()
        self.use_btn.hide()

    def done(self, result: int):
        if self.camera:
            self.camera.stop()  # камераны міндетті түрде өшіреміз
        super().done(result)
