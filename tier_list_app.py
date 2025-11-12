import sys
import json
import os
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QLabel, QFileDialog, QScrollArea, QFrame,
    QGridLayout, QInputDialog, QMessageBox, QSizePolicy
)
from PyQt6.QtGui import QPixmap, QIcon, QFont, QColor
from PyQt6.QtCore import Qt, QSize, QMimeData, QRect
from PyQt6.QtGui import QDrag

# Tier configuration
TIERS = [
    {"name": "S", "color": "#FF6B6B"},  # Red
    {"name": "A", "color": "#FFA94D"},  # Orange
    {"name": "B", "color": "#FFD93D"},  # Yellow
    {"name": "C", "color": "#E0FF4F"},  # Light Yellow
    {"name": "D", "color": "#6BCB77"},  # Light Green
    {"name": "E", "color": "#4D96FF"},  # Blue
]


class TierItem(QFrame):
    """Draggable item that can be text or image"""

    def __init__(self, content_type, content, item_id=None, parent_app=None):
        super().__init__()
        self.content_type = content_type  # 'text' or 'image'
        self.content = content
        self.item_id = item_id or id(self)
        self.parent_app = parent_app
        self.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Raised)
        self.setMinimumSize(70, 70)
        self.setMaximumSize(110, 110)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        layout = QVBoxLayout()
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(0)

        if content_type == 'text':
            label = QLabel(content)
            label.setFont(QFont("Arial", 8, QFont.Weight.Bold))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setWordWrap(True)
            label.setStyleSheet("color: black; background-color: transparent;")
            # Make label expand to fill available space
            label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            layout.addWidget(label)
            self.setStyleSheet("background-color: white; border: 2px solid gray; border-radius: 5px;")
        else:  # image
            pixmap = QPixmap(content)
            if not pixmap.isNull():
                scaled_pixmap = pixmap.scaledToHeight(100, Qt.TransformationMode.SmoothTransformation)
                img_label = QLabel()
                img_label.setPixmap(scaled_pixmap)
                img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                layout.addWidget(img_label)
                self.setStyleSheet("background-color: white; border: 2px solid gray; border-radius: 5px;")
            else:
                error_label = QLabel("Invalid Image")
                layout.addWidget(error_label)
                self.setStyleSheet("background-color: #FFE0E0; border: 2px solid red;")

        self.setLayout(layout)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            drag = QDrag(self)
            mime_data = QMimeData()
            mime_data.setText(str(self.item_id))
            drag.setMimeData(mime_data)

            pixmap = self.grab()
            drag.setPixmap(pixmap)
            drag.setHotSpot(event.pos())

            drag.exec(Qt.DropAction.MoveAction)


class ItemsContainer(QFrame):
    """Container for tier items that accepts drops"""

    def __init__(self, parent_app, tier_row):
        super().__init__()
        self.parent_app = parent_app
        self.tier_row = tier_row
        self.setStyleSheet("background-color: #2a2a2a; border: 2px solid #555; border-radius: 5px;")
        self.setAcceptDrops(True)

        self.items_layout = QHBoxLayout()
        self.items_layout.setContentsMargins(3, 3, 3, 3)
        self.items_layout.setSpacing(3)
        self.items_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)  # Align items to the left
        self.setLayout(self.items_layout)
        self.setMinimumHeight(90)
        self.setMaximumHeight(90)  # Keep row at fixed size

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if event.mimeData().hasText():
            try:
                item_id = int(event.mimeData().text())
                # Find the item in the app's tracking
                if item_id in self.parent_app.all_items_map:
                    item = self.parent_app.all_items_map[item_id]

                    # Get drop position
                    drop_x = event.position().x()

                    # Find the correct insertion index based on drop position
                    insert_index = self.items_layout.count()  # Default: add at end

                    for i in range(self.items_layout.count()):
                        widget = self.items_layout.itemAt(i).widget()
                        if widget and widget != item:  # Don't compare with itself
                            widget_x = widget.pos().x()
                            widget_width = widget.width()
                            # If dropped before the middle of this widget, insert before it
                            if drop_x < widget_x + widget_width / 2:
                                insert_index = i
                                break

                    # Remove from old parent
                    old_parent = item.parent()
                    if old_parent and hasattr(old_parent, 'layout'):
                        old_layout = old_parent.layout()
                        old_layout.removeWidget(item)

                    # Insert at the correct position
                    self.items_layout.insertWidget(insert_index, item)
                    event.acceptProposedAction()
            except Exception as e:
                print(f"Drop error: {e}")


class TierRow(QFrame):
    """A single tier row with name and items"""

    def __init__(self, tier_name, tier_color, parent_app, show_label=True):
        super().__init__()
        self.tier_name = tier_name
        self.tier_color = tier_color
        self.parent_app = parent_app
        self.items = []

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Tier label (only show if show_label is True)
        if show_label:
            tier_label = QLabel(tier_name)
            tier_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
            tier_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tier_label.setStyleSheet(f"background-color: {tier_color}; min-width: 55px; border-radius: 5px;")
            layout.addWidget(tier_label)

        # Items container
        self.items_container = ItemsContainer(parent_app, self)
        layout.addWidget(self.items_container, 1)
        self.setLayout(layout)


class TierListApp(QMainWindow):
    """Main tier list application"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tier List Maker")
        self.setGeometry(100, 100, 1400, 1000)

        self.tier_rows = []
        self.all_items_map = {}  # Track all items by ID for drag/drop
        self.standby_row = None  # Reference to the standby row

        self.initUI()

    def create_divider(self):
        """Create a visual divider line"""
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFrameShadow(QFrame.Shadow.Sunken)
        divider.setStyleSheet("color: #555; border: 1px solid #555;")
        divider.setMaximumHeight(2)
        return divider

    def initUI(self):
        """Initialize the UI"""
        main_widget = QWidget()
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Tier list area (tiers S-D only, no E)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout()
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(1)

        # Create tier rows (all 6 tiers: S, A, B, C, D, E)
        for tier in TIERS:
            row = TierRow(tier["name"], tier["color"], self)
            self.tier_rows.append(row)
            scroll_layout.addWidget(row)

        scroll_layout.addStretch()
        scroll_widget.setLayout(scroll_layout)
        scroll.setWidget(scroll_widget)
        main_layout.addWidget(scroll)

        # Divider between tiers and standby
        main_layout.addWidget(self.create_divider())

        # Standby Row (for newly added items) - no label
        self.standby_row = TierRow("STANDBY", "#9B9B9B", self, show_label=False)
        self.standby_row.setMaximumHeight(90)  # Keep standby row at fixed size
        main_layout.addWidget(self.standby_row)

        # Divider between standby and controls
        main_layout.addWidget(self.create_divider())

        # Bottom control panel
        control_layout = QHBoxLayout()
        control_layout.setContentsMargins(10, 10, 10, 10)
        control_layout.setSpacing(5)

        # Add text item
        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Enter text item...")
        self.text_input.setMaximumWidth(250)
        self.text_input.setMaximumHeight(35)
        self.text_input.returnPressed.connect(self.add_text_item)  # Add Enter support
        control_layout.addWidget(self.text_input)

        add_text_btn = QPushButton("Add Text")
        add_text_btn.setMaximumHeight(35)
        add_text_btn.clicked.connect(self.add_text_item)
        control_layout.addWidget(add_text_btn)

        # Add image item
        add_image_btn = QPushButton("Add Image")
        add_image_btn.setMaximumHeight(35)
        add_image_btn.clicked.connect(self.add_image_item)
        control_layout.addWidget(add_image_btn)

        # Clear all
        clear_btn = QPushButton("Clear")
        clear_btn.setMaximumHeight(35)
        clear_btn.clicked.connect(self.clear_all)
        control_layout.addWidget(clear_btn)

        control_layout.addStretch()
        main_layout.addLayout(control_layout)

        # Status bar
        self.statusBar().showMessage("Drag items between tiers or add new items to standby")

        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

    def add_text_item(self):
        """Add a text item to the standby row"""
        text = self.text_input.text().strip()
        if not text:
            QMessageBox.warning(self, "Input Error", "Please enter text for the item")
            return

        if self.standby_row:
            item = TierItem('text', text, parent_app=self)
            self.all_items_map[item.item_id] = item
            self.standby_row.items_container.items_layout.addWidget(item)
            self.standby_row.items.append(item)
            self.text_input.clear()
            print(f"Added text item: {text} (ID: {item.item_id})")

    def add_image_item(self):
        """Add an image item to the standby row"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Image", "", "Image Files (*.png *.jpg *.jpeg *.bmp *.gif)"
        )

        if file_path:
            item = TierItem('image', file_path, parent_app=self)
            self.all_items_map[item.item_id] = item
            if self.standby_row:
                self.standby_row.items_container.items_layout.addWidget(item)
                self.standby_row.items.append(item)
                print(f"Added image item: {file_path} (ID: {item.item_id})")

    def save_tier_list(self):
        """Save the tier list to a JSON file"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Tier List", "", "JSON Files (*.json)"
        )

        if file_path:
            tier_data = []
            # Save regular tiers
            for tier_row in self.tier_rows:
                items_data = []
                for i in range(tier_row.items_container.items_layout.count()):
                    widget = tier_row.items_container.items_layout.itemAt(i).widget()
                    if isinstance(widget, TierItem):
                        items_data.append({
                            "type": widget.content_type,
                            "content": widget.content
                        })
                tier_data.append({
                    "name": tier_row.tier_name,
                    "items": items_data
                })

            # Save standby row
            if self.standby_row:
                items_data = []
                for i in range(self.standby_row.items_container.items_layout.count()):
                    widget = self.standby_row.items_container.items_layout.itemAt(i).widget()
                    if isinstance(widget, TierItem):
                        items_data.append({
                            "type": widget.content_type,
                            "content": widget.content
                        })
                tier_data.append({
                    "name": "STANDBY",
                    "items": items_data
                })

            with open(file_path, 'w') as f:
                json.dump(tier_data, f, indent=2)

            QMessageBox.information(self, "Success", f"Tier list saved to {file_path}!")

    def load_tier_list(self):
        """Load a tier list from a JSON file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Load Tier List", "", "JSON Files (*.json)"
        )

        if file_path:
            try:
                with open(file_path, 'r') as f:
                    tier_data = json.load(f)

                self.clear_all()

                for tier_idx, tier_info in enumerate(tier_data):
                    # Load standby row
                    if tier_info["name"] == "STANDBY":
                        if self.standby_row:
                            for item_data in tier_info["items"]:
                                item = TierItem(item_data["type"], item_data["content"], parent_app=self)
                                self.all_items_map[item.item_id] = item
                                self.standby_row.items_container.items_layout.addWidget(item)
                                self.standby_row.items.append(item)
                    # Load regular tiers
                    elif tier_idx < len(self.tier_rows):
                        tier_row = self.tier_rows[tier_idx]
                        for item_data in tier_info["items"]:
                            item = TierItem(item_data["type"], item_data["content"], parent_app=self)
                            self.all_items_map[item.item_id] = item
                            tier_row.items_container.items_layout.addWidget(item)
                            tier_row.items.append(item)

                QMessageBox.information(self, "Success", "Tier list loaded!")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load tier list: {str(e)}")

    def clear_all(self):
        """Clear all items from all tiers"""
        reply = QMessageBox.question(
            self, "Clear All", "Are you sure you want to clear all items?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Clear regular tiers
            for tier_row in self.tier_rows:
                while tier_row.items_container.items_layout.count():
                    widget = tier_row.items_container.items_layout.takeAt(0)
                    if widget.widget():
                        widget.widget().deleteLater()
                tier_row.items.clear()

            # Clear standby row
            if self.standby_row:
                while self.standby_row.items_container.items_layout.count():
                    widget = self.standby_row.items_container.items_layout.takeAt(0)
                    if widget.widget():
                        widget.widget().deleteLater()
                self.standby_row.items.clear()

            self.all_items_map.clear()


def main():
    app = QApplication(sys.argv)
    window = TierListApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()