from pathlib import Path

from PySide6.QtCore import (
    Qt,
    QRectF,
    QMarginsF,
    QPointF,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPageLayout,
    QPageSize,
    QPdfWriter,
    QPen,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.paths import PDF


class PlanCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.plan = None
        self.image = QImage()

        self.setMinimumWidth(460)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.MinimumExpanding,
        )

    def set_data(self, plan, image):
        self.plan = plan
        self.image = QImage(str(image))

        self.update_minimum_height()
        self.updateGeometry()
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)

        if self.plan:
            self.update_minimum_height()

    def sheet_size(self, slab_index):
        """
        Возвращает размер конкретного листа.

        Новая версия CuttingPlan хранит размеры в plan.sheets.
        Старый вариант оставлен как запасной для совместимости.
        """
        sheets = getattr(self.plan, "sheets", None)

        if sheets:
            sheet = sheets[slab_index]
            return float(sheet.width), float(sheet.height)

        return (
            float(self.plan.slab_width),
            float(self.plan.slab_height),
        )

    def sheet_name(self):
        """
        Для акрила показываем «Лист», для кварца — «Слеб».
        """
        material_type = getattr(self.plan, "material_type", "")

        if material_type == "acrylic":
            return "Лист"

        return "Слеб"

    def update_minimum_height(self):
        if not self.plan:
            self.setMinimumHeight(380)
            return

        available_width = max(420, self.width() - 40)
        total_height = 18

        for slab_index in range(self.plan.slab_count):
            slab_width, slab_height = self.sheet_size(slab_index)

            if slab_width <= 0 or slab_height <= 0:
                continue

            drawing_height = available_width * slab_height / slab_width
            total_height += drawing_height + 42

        self.setMinimumHeight(max(380, int(total_height) + 10))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#f4f7fb"))

        if not self.plan:
            return

        y = 18
        available_width = self.width() - 40

        for slab_index in range(self.plan.slab_count):
            slab_width, slab_height = self.sheet_size(slab_index)

            if slab_width <= 0 or slab_height <= 0:
                continue

            drawing_height = (
                available_width * slab_height / slab_width
            )

            rect = QRectF(
                20,
                y,
                available_width,
                drawing_height,
            )

            self.draw_slab(
                painter,
                rect,
                slab_index,
            )

            y += rect.height() + 42

    def draw_slab(self, painter, rect, slab_index):
        slab_width, slab_height = self.sheet_size(slab_index)

        if slab_width <= 0 or slab_height <= 0:
            return

        painter.save()

        painter.setPen(QPen(QColor("#26384c"), 1.2))
        painter.setBrush(QColor("white"))
        painter.drawRect(rect)

        if not self.image.isNull():
            source_rect = QRectF(
                0,
                0,
                self.image.width(),
                self.image.height(),
            )

            painter.drawImage(
                rect,
                self.image,
                source_rect,
            )

        scale_x = rect.width() / slab_width
        scale_y = rect.height() / slab_height

        slab_placements = [
            placement
            for placement in self.plan.placements
            if placement.slab == slab_index
        ]

        for placement in slab_placements:
            detail_rect = QRectF(
                rect.left() + placement.x * scale_x,
                rect.top() + placement.y * scale_y,
                placement.w * scale_x,
                placement.h * scale_y,
            )

            painter.fillRect(
                detail_rect,
                QColor(255, 255, 255, 55),
            )

            painter.setPen(
                QPen(
                    QColor("white"),
                    3,
                )
            )
            painter.drawRect(detail_rect)

            painter.setPen(
                QPen(
                    QColor("#26384c"),
                    1,
                )
            )
            painter.drawRect(detail_rect)

            painter.setFont(
                QFont(
                    "Segoe UI",
                    9,
                    QFont.Weight.Bold,
                )
            )

            painter.drawText(
                detail_rect,
                Qt.AlignmentFlag.AlignCenter,
                placement.piece.id,
            )

        painter.setPen(QColor("#26384c"))

        label_rect = QRectF(
            rect.left(),
            rect.bottom() + 4,
            rect.width(),
            24,
        )

        painter.drawText(
            label_rect,
            Qt.AlignmentFlag.AlignLeft,
            (
                f"{self.sheet_name()} {slab_index + 1}: "
                f"{slab_width:g} × {slab_height:g} мм"
            ),
        )

        painter.restore()


class AssemblyCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.plan = None
        self.model = None
        self.image = QImage()

        self.setMinimumSize(430, 380)

    def set_data(self, plan, model, image):
        self.plan = plan
        self.model = model
        self.image = QImage(str(image))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#e9f2fb"))

        if not self.plan:
            return

        pieces = [
            placement.piece
            for placement in self.plan.placements
        ]

        if not pieces:
            return

        points = []

        def corners(piece):
            return [
                piece.origin,
                (
                    piece.origin[0] + piece.u[0] * piece.width,
                    piece.origin[1] + piece.u[1] * piece.width,
                ),
                (
                    piece.origin[0]
                    + piece.u[0] * piece.width
                    + piece.v[0] * piece.depth,
                    piece.origin[1]
                    + piece.u[1] * piece.width
                    + piece.v[1] * piece.depth,
                ),
                (
                    piece.origin[0] + piece.v[0] * piece.depth,
                    piece.origin[1] + piece.v[1] * piece.depth,
                ),
            ]

        for piece in pieces:
            points.extend(corners(piece))

        min_x = min(x for x, y in points)
        max_x = max(x for x, y in points)
        min_y = min(y for x, y in points)
        max_y = max(y for x, y in points)

        scale = min(
            (self.width() - 50) / max(1, max_x - min_x),
            (self.height() - 70) / max(1, max_y - min_y),
        )

        def screen_point(point):
            return QPointF(
                (point[0] - min_x) * scale + 25,
                (point[1] - min_y) * scale + 42,
            )

        placements = {
            placement.piece.id: placement
            for placement in self.plan.placements
        }

        for piece in pieces:
            placement = placements[piece.id]

            polygon = QPolygonF(
                [
                    screen_point(point)
                    for point in corners(piece)
                ]
            )

            path = QPainterPath()
            path.setFillRule(Qt.FillRule.OddEvenFill)
            path.addPolygon(polygon)

            for cutout in piece.cutouts:
                origin = cutout["origin"]
                u = cutout["u"]
                v = cutout["v"]
                width = cutout["width"]
                depth = cutout["depth"]

                cutout_points = [
                    origin,
                    (
                        origin[0] + u[0] * width,
                        origin[1] + u[1] * width,
                    ),
                    (
                        origin[0]
                        + u[0] * width
                        + v[0] * depth,
                        origin[1]
                        + u[1] * width
                        + v[1] * depth,
                    ),
                    (
                        origin[0] + v[0] * depth,
                        origin[1] + v[1] * depth,
                    ),
                ]

                cutout_polygon = QPolygonF(
                    [
                        screen_point(point)
                        for point in cutout_points
                    ]
                )

                path.addPolygon(cutout_polygon)

            painter.save()
            painter.setClipPath(path)

            target_rect = polygon.boundingRect()

            if not self.image.isNull():
                crop = self.image.copy(
                    int(placement.x),
                    int(placement.y),
                    max(1, int(placement.w)),
                    max(1, int(placement.h)),
                )

                if placement.rotated:
                    crop = crop.transformed(
                        QTransform().rotate(-90)
                    )

                painter.drawImage(
                    target_rect,
                    crop,
                )
            else:
                painter.fillPath(
                    path,
                    QColor("#d6b184"),
                )

            painter.restore()

            painter.setPen(
                QPen(
                    QColor("#26384c"),
                    1,
                )
            )
            painter.drawPath(path)

        painter.setPen(
            QPen(
                QColor("#777777"),
                2,
            )
        )

        for origin, vector, depth in self.plan.seams:
            seam_end = (
                origin[0] + vector[0] * depth,
                origin[1] + vector[1] * depth,
            )

            painter.drawLine(
                screen_point(origin),
                screen_point(seam_end),
            )

        painter.setPen(QColor("#26384c"))
        painter.setFont(
            QFont(
                "Segoe UI",
                12,
                QFont.Weight.Bold,
            )
        )
        painter.drawText(
            20,
            25,
            "Собранное изделие",
        )


class CuttingView(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.plan = None
        self.model = None
        self.material = None

        root = QVBoxLayout(self)

        head = QHBoxLayout()

        title = QLabel("Карта раскроя")
        title.setObjectName("CuttingTitle")

        self.info = QLabel()
        self.pdf_button = QPushButton("Сохранить PDF")

        head.addWidget(title)
        head.addWidget(self.info)
        head.addStretch()
        head.addWidget(self.pdf_button)

        root.addLayout(head)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        self.plan_canvas = PlanCanvas()
        scroll.setWidget(self.plan_canvas)

        self.assembly = AssemblyCanvas()

        splitter.addWidget(scroll)
        splitter.addWidget(self.assembly)
        splitter.setSizes([600, 600])

        root.addWidget(splitter)

    def set_data(self, plan, model, material):
        self.plan = plan
        self.model = model
        self.material = Path(material)

        self.info.setText(
            f"Потребуется: {plan.material_text}"
        )

        self.plan_canvas.set_data(
            plan,
            material,
        )

        self.assembly.set_data(
            plan,
            model,
            material,
        )

    def save_pdf(self, contract):
        if not self.plan:
            return

        contract = "".join(
            character
            for character in str(contract).strip()
            if character.isalnum() or character in "-_"
        )

        if not contract:
            QMessageBox.warning(
                self,
                "PDF",
                "Введите номер договора.",
            )
            return

        PDF.mkdir(
            parents=True,
            exist_ok=True,
        )

        path = PDF / f"{contract}.pdf"

        if path.exists():
            answer = QMessageBox.question(
                self,
                "Замена файла",
                f"{path.name} уже существует. Заменить?",
                (
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No
                ),
            )

            if answer != QMessageBox.StandardButton.Yes:
                return

        writer = QPdfWriter(str(path))

        writer.setPageSize(
            QPageSize(
                QPageSize.PageSizeId.A4
            )
        )

        writer.setPageOrientation(
            QPageLayout.Orientation.Landscape
        )

        writer.setPageMargins(
            QMarginsF(10, 10, 10, 10),
            QPageLayout.Unit.Millimeter,
        )

        writer.setResolution(150)

        painter = QPainter(writer)

        page = writer.pageLayout().paintRectPixels(
            writer.resolution()
        )

        slabs = list(
            range(self.plan.slab_count)
        )

        # На одной странице размещаем максимум два листа.
        page_count = (len(slabs) + 1) // 2

        for page_number in range(page_count):
            if page_number:
                writer.newPage()

            painter.setPen(QColor("#1f3044"))
            painter.setFont(
                QFont(
                    "Segoe UI",
                    15,
                    QFont.Weight.Bold,
                )
            )

            painter.drawText(
                page.left(),
                page.top() + 40,
                f"Карта раскроя — договор № {contract}",
            )

            painter.setFont(
                QFont(
                    "Segoe UI",
                    10,
                )
            )

            material_name = (
                self.material.stem
                if self.material
                else "не указан"
            )

            painter.drawText(
                page.left(),
                page.top() + 72,
                (
                    f"Материал: {material_name}   "
                    f"Потребуется: {self.plan.material_text}"
                ),
            )

            top = page.top() + 95
            row_height = (page.height() - 120) / 2

            page_slabs = slabs[
                page_number * 2:
                page_number * 2 + 2
            ]

            for row, slab_index in enumerate(page_slabs):
                slab_width, slab_height = (
                    self.plan_canvas.sheet_size(slab_index)
                )

                if slab_width <= 0 or slab_height <= 0:
                    continue

                slot_left = page.left() + 20
                slot_top = top + row * row_height
                slot_width = page.width() - 40
                slot_height = row_height - 30

                scale = min(
                    slot_width / slab_width,
                    slot_height / slab_height,
                )

                drawing_width = slab_width * scale
                drawing_height = slab_height * scale

                # Центрируем лист внутри выделенной области.
                drawing_x = (
                    slot_left
                    + (slot_width - drawing_width) / 2
                )

                drawing_y = (
                    slot_top
                    + (slot_height - drawing_height) / 2
                )

                slab_rect = QRectF(
                    drawing_x,
                    drawing_y,
                    drawing_width,
                    drawing_height,
                )

                self.plan_canvas.draw_slab(
                    painter,
                    slab_rect,
                    slab_index,
                )

        painter.end()

        QMessageBox.information(
            self,
            "PDF",
            f"Файл сохранён:\n{path}",
        )