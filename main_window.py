from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from Functional.Contecstmenu import show_context_menu
from core.paths import SAVE, SLABS
from models.countertop import dump
from services.cutting import build_plan
from services.projects import load, next_number, save
from ui.base_view import BaseView
from ui.cutting_view import CuttingView
from ui.panels import SidePanel, TopPanel
from ui.styles import STYLE
from ui.viewport import Viewport3D


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.material_path = None
        self.stone_type = "agglomerate"

        self.setWindowTitle("Saphire")
        self.resize(1280, 680)

        self.build()
        self.connect()

        self.setStyleSheet(STYLE)
        self.set_stone_type(self.stone_type)

        self.top.contract_edit.setText(
            str(next_number())
        )

    def build(self):
        central_widget = QWidget()
        central_widget.setObjectName("CentralWidget")
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)

        self.side = SidePanel()
        main_layout.addWidget(self.side)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        self.top = TopPanel()

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        top_row.addWidget(self.top, 1)

        self.stone_button = QPushButton("Кварц")
        self.stone_button.setObjectName("StoneTypeButton")
        self.stone_button.setMinimumWidth(110)

        top_row.addWidget(self.stone_button)

        right_layout.addLayout(top_row)

        self.pages = QStackedWidget()

        self.view = Viewport3D()
        self.base = BaseView()
        self.cutting = CuttingView()

        for page in (
            self.view,
            self.base,
            self.cutting,
        ):
            self.pages.addWidget(page)

        right_layout.addWidget(self.pages)

        main_layout.addWidget(
            right_widget,
            1,
        )

    def set_stone_type(self, stone_type):
        """
        Устанавливает тип материала.

        agglomerate — кварцевый агломерат;
        acrylic — акриловый камень.
        """
        value = str(
            stone_type or ""
        ).strip().lower()

        if value in (
            "acrylic",
            "акрил",
        ):
            self.stone_type = "acrylic"
            self.stone_button.setText("Акрил")
        else:
            self.stone_type = "agglomerate"
            self.stone_button.setText("Кварц")

    def toggle_stone_type(self):
        """
        Переключает материал между кварцем и акрилом.
        """
        if self.stone_type == "agglomerate":
            self.set_stone_type("acrylic")
        else:
            self.set_stone_type("agglomerate")

    def connect(self):
        # Кнопка выбора типа камня
        self.stone_button.clicked.connect(
            self.toggle_stone_type
        )

        # Инструменты боковой панели
        self.side.countertop_button.clicked.connect(
            self.countertop_menu
        )

        self.side.edge_button.toggled.connect(
            self.edge_mode
        )

        self.side.select_button.toggled.connect(
            self.select_mode
        )

        # Верхняя панель
        self.top.save_button.clicked.connect(
            self.save_project
        )

        self.top.open_button.clicked.connect(
            self.open_project
        )

        self.top.database_button.toggled.connect(
            self.base_page
        )

        self.top.material_button.clicked.connect(
            self.choose_material
        )

        # Кнопка раскроя работает как обычная кнопка.
        # Состояние определяется текущей страницей.
        self.top.cutting_button.setCheckable(False)

        self.top.cutting_button.clicked.connect(
            self.open_cutting
        )

        # Сохранение раскроя в PDF
        self.cutting.pdf_button.clicked.connect(
            lambda: self.cutting.save_pdf(
                self.top.contract_edit.text()
            )
        )

        # Изменение модели
        self.view.model_changed.connect(
            self.model_changed
        )

        # Автоматически обновляем названия кнопок
        # при любом переключении страницы.
        self.pages.currentChanged.connect(
            self._sync_page_buttons
        )

        # Устанавливаем правильные названия
        # кнопок сразу после запуска.
        self._sync_page_buttons(
            self.pages.currentIndex()
        )
    def _sync_page_buttons(self, _index=None):
        """
        Обновляет кнопки «База» и «Раскрой»
        в зависимости от открытой страницы.
        """

        current_page = self.pages.currentWidget()

        cutting_is_open = (
            current_page is self.cutting
        )

        base_is_open = (
            current_page is self.base
        )

        # Кнопка раскроя
        if cutting_is_open:
            self.top.cutting_button.setText(
                "Вернуться в 3D"
            )
        else:
            self.top.cutting_button.setText(
                "Раскрой"
            )

        # Кнопка базы
        self.top.database_button.blockSignals(True)

        try:
            self.top.database_button.setChecked(
                base_is_open
            )

            if base_is_open:
                self.top.database_button.setText(
                    "Вернуться в 3D"
                )
            else:
                self.top.database_button.setText(
                    "База"
                )

        finally:
            self.top.database_button.blockSignals(False)

    def model_changed(self):
        self.base.update_from_viewport(
            self.view
        )

    def reset_buttons(self, keep=None):
        for button in (
            self.side.select_button,
            self.side.edge_button,
        ):
            if button != keep:
                button.blockSignals(True)
                button.setChecked(False)
                button.blockSignals(False)

    def show3d(self):
        self.pages.setCurrentWidget(
            self.view
        )

        self.top.database_button.blockSignals(True)
        self.top.database_button.setChecked(False)
        self.top.database_button.setText("База")
        self.top.database_button.blockSignals(False)

    def countertop_menu(self):
        self.show3d()
        self.reset_buttons()
        self.view.set_camera()

        button = self.side.countertop_button

        position = button.mapToGlobal(
            QPoint(
                button.width() + 8,
                0,
            )
        )

        show_context_menu(
            self.view,
            position,
        )

    def edge_mode(self, enabled):
        if enabled:
            self.show3d()
            self.reset_buttons(
                self.side.edge_button
            )

        self.view.set_edge_mode(
            enabled
        )

    def select_mode(self, enabled):
        if enabled:
            self.show3d()
            self.reset_buttons(
                self.side.select_button
            )

        self.view.set_select(
            enabled
        )

    def base_page(self, on):
        if on:
            self.base.update_from_viewport(
                self.view
            )

            self.pages.setCurrentWidget(
                self.base
            )

        else:
            self.pages.setCurrentWidget(
                self.view
            )

    def choose_material(self):
        SLABS.mkdir(
            parents=True,
            exist_ok=True,
        )

        name, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите материал",
            str(SLABS),
            (
                "Изображения "
                "(*.png *.jpg *.jpeg *.bmp *.webp)"
            ),
        )

        if not name:
            return

        self.material_path = Path(name)

        self.top.material_label.setText(
            f"Загружена: {self.material_path.stem}"
        )

        self.view.set_material(
            name
        )

    def open_cutting(self, _checked=False):
        # Если раскрой уже открыт, кнопка
        # возвращает пользователя в 3D.
        if self.pages.currentWidget() is self.cutting:
            self.pages.setCurrentWidget(
                self.view
            )
            return

        if not self.view.countertop:
            QMessageBox.information(
                self,
                "Раскрой",
                "Сначала создайте столешницу.",
            )
            return

        cutouts = self.view.countertop.get(
            "cutouts",
            [],
        )

        has_hob = any(
            cutout.get("kind") == "hob"
            for cutout in cutouts
        )

        if not has_hob:
            QMessageBox.information(
                self,
                "Раскрой",
                "Впишите варочную панель.",
            )
            return

        if (
            not self.material_path
            or not self.material_path.exists()
        ):
            QMessageBox.information(
                self,
                "Раскрой",
                "Сначала выберите материал.",
            )
            return

        try:
            plan = build_plan(
                self.view.countertop,
                material_type=self.stone_type,
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Ошибка раскроя",
                str(error),
            )
            return

        self.cutting.set_data(
            plan,
            self.view.countertop,
            self.material_path,
        )

        self.pages.setCurrentWidget(
            self.cutting
        )

    def payload(self):
        return {
            "application": "Saphire",
            "format_version": 4,
            "contract_number": (
                self.top.contract_edit.text().strip()
            ),
            "material": (
                str(self.material_path)
                if self.material_path
                else None
            ),
            "material_type": self.stone_type,
            "camera": {
                name: getattr(
                    self.view,
                    name,
                )
                for name in (
                    "yaw",
                    "pitch",
                    "zoom",
                    "pan_x",
                    "pan_y",
                )
            },
            "model": dump(
                self.view.countertop
            ),
        }

    def save_project(self):
        def overwrite(path):
            answer = QMessageBox.question(
                self,
                "Перезапись",
                (
                    f"{path.name} уже существует. "
                    "Перезаписать?"
                ),
                (
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No
                ),
            )

            return (
                answer
                == QMessageBox.StandardButton.Yes
            )

        try:
            contract_number = (
                self.top.contract_edit.text().strip()
                or str(next_number())
            )

            self.top.contract_edit.setText(
                contract_number
            )

            path = save(
                contract_number,
                self.payload(),
                overwrite,
            )

            if path:
                QMessageBox.information(
                    self,
                    "Сохранено",
                    f"Проект сохранён:\n{path}",
                )
        except Exception as error:
            QMessageBox.critical(
                self,
                "Ошибка",
                str(error),
            )

    def open_project(self):
        SAVE.mkdir(
            parents=True,
            exist_ok=True,
        )

        name, _ = QFileDialog.getOpenFileName(
            self,
            "Открыть",
            str(SAVE),
            "Проекты (*.txt)",
        )

        if not name:
            return

        try:
            data = load(name)

            self.set_stone_type(
                data.get(
                    "material_type",
                    "agglomerate",
                )
            )

            self.top.contract_edit.setText(
                str(
                    data.get(
                        "contract_number",
                        "",
                    )
                )
            )

            self.view.load_model(
                data.get("model")
            )

            camera = data.get(
                "camera",
                {},
            )

            for name in (
                "yaw",
                "pitch",
                "zoom",
                "pan_x",
                "pan_y",
            ):
                if name in camera:
                    setattr(
                        self.view,
                        name,
                        float(camera[name]),
                    )

            material = data.get(
                "material"
            )

            if (
                material
                and Path(material).exists()
            ):
                self.material_path = Path(
                    material
                )

                self.top.material_label.setText(
                    "Загружена: "
                    f"{self.material_path.stem}"
                )

                self.view.set_material(
                    str(self.material_path)
                )
            else:
                self.material_path = None
                self.top.material_label.setText(
                    "Материал не выбран"
                )

            self.reset_buttons()
            self.view.set_camera()
            self.show3d()
            self.view.update()
            self.model_changed()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Ошибка открытия",
                str(error),
            )