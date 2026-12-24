import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
def main():
 app=QApplication(sys.argv); app.setApplicationName("Saphire"); app.setStyle("Fusion")
 window=MainWindow(); window.show(); sys.exit(app.exec())
