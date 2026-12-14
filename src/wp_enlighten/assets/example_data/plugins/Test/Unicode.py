import logging
import random

from PySide6.QtWidgets import QDialog, QPushButton, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QAbstractItemView
from PySide6.QtCore import Qt

from wp_enlighten.util import get_bullet, unwrap

from EnlightenPlugin import EnlightenPluginBase

log = logging.getLogger(__name__)

class TestSelector(QDialog):
    """
    A simplified version of wp_enlighten.network.BLEManager.BLESelector.

    +----------------------------+
    | BLE Spectrometers      [x] |
    +----------------------------+
    | [Connect] [Rescan]         |
    |                            |
    | Signal Label          Used |
    | ***    WP-01234       1d   |
    | *      WP-01228       2wk  |
    | **     WP-01499            |
    +----------------------------+
    """
    def __init__(self, parent, ctl):
        super().__init__(parent)

        self.ctl = ctl

        self.setWindowTitle("Test Selection Dialog")
        self.layout = QVBoxLayout()
        self.setLayout(self.layout)

        try:
            # add horizontal layout with [Connect] and [Rescan] buttons
            button_layout = QHBoxLayout()
            self.bt_connect = QPushButton(text="Connect", parent=self)
            self.bt_rescan = QPushButton(text="Rescan", parent=self)
            for b in [ self.bt_connect, self.bt_rescan ]:
                b.setMinimumWidth(150)
            button_layout.addWidget(self.bt_connect)
            button_layout.addWidget(self.bt_rescan)
            self.layout.addLayout(button_layout)

            # add QTableWidget with RSSI, Label and Last Used columns
            self.table = QTableWidget(1, 3, self)
            self.table.horizontalHeader().setStretchLastSection(True)
            self.layout.addWidget(self.table)

            self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.table.cellClicked.connect(self.cellClicked_callback)
            self.table.selectionModel().selectionChanged.connect(self.selectionChanged_callback)

            #self.bt_connect.clicked.connect(ble_manager.connect_callback)
            #self.bt_rescan.clicked.connect(ble_manager.button_callback)

            self.table.verticalHeader().setVisible(False)
            self.table.horizontalHeader().setVisible(False)
        except:
            log.error("exception constructing table", exc_info=1)

        # @todo move to enlighten.css 
        # self.setStyleSheet("""QTableView::item::selected, QTableView::item::selected:hover { background: darkblue; color: silver }""")

        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)

        self.reset()

    def set_rescan_enabled(self, flag):
        self.bt_rescan.setEnabled(flag)

    def set_connect_enabled(self, flag):
        self.bt_connect.setEnabled(flag)

    def reset(self):
        self.table.clear()
        self.table.setRowCount(1)

        self.table.setItem(0, 0, QTableWidgetItem("Signal"))
        self.table.setItem(0, 1, QTableWidgetItem("Label"))
        self.table.setItem(0, 2, QTableWidgetItem("Last Used"))

        self.label_to_row = {}
        self.row_to_label = {}
        self.selected_label = None

    def cellClicked_callback(self, row, column):
        """ 
        The user clicked a table cell, so highlight the whole row (and cache the
        DeviceID for BLEManager.connect_callback).
        """
        self.selected_label = None

        if row == 0:
            self.table.clearSelection()
            return

        self.table.selectRow(row)
        label = self.row_to_label.get(row, None)
        if label is None:
            log.error(f"row {row} has no label?!")

        self.selected_label = label
        log.debug(f"user selected {label}")

    def selectionChanged_callback(self):
        items = self.table.selectedItems()
        for item in items:
            row = item.row()

            label = self.row_to_label.get(row, None)
            if label is None:
                log.error(f"row {row} has no label?!")

            self.selected_label = label
            log.debug(f"user selected {label}")

    def add_to_table(self, rssi, label):

        # connection strength
        rssi_num_str = f"RSSI {rssi:0.2f}"
        log.debug(f"add_to_table: rssi_num_str {rssi_num_str}")

        rssi_bar_str = self.rssi_to_bars(rssi)
        log.debug(f"rssi_bar_str {rssi_bar_str}")

        log.debug("creating rssi_item")
        rssi_item = QTableWidgetItem(rssi_bar_str)

        log.debug("setting tooltip")
        self.ctl.gui.set_tooltip(rssi_item, rssi_num_str)

        since_used = "never"

        try:
            # new device, so insert new row
            log.debug("inserting row")
            row = self.table.rowCount()
            self.table.insertRow(row)

            log.debug("setting item rssi")
            self.table.setItem(row, 0, rssi_item)
            log.debug("setting item label")
            self.table.setItem(row, 1, QTableWidgetItem(label))
            log.debug("setting item used")
            self.table.setItem(row, 2, QTableWidgetItem(since_used))

            # update mappings
            self.label_to_row[label] = row
            self.row_to_label[row] = label
        except:
            log.error("exception updating QTableWidget", exc_info=1)

        log.debug("add_to_table done")

    def rssi_to_bars(self, rssi):
        cnt = 3 if rssi > -60 else 2 if rssi > -85 else 1
        log.debug(f"rssi_to_bars: cnt {cnt}")
        bullet = "*" # get_bullet()
        log.debug(f"rssi_to_bars: bullet {bullet}")
        return bullet * cnt # 🛜 📶

class Unicode(EnlightenPluginBase):
    """
    This plugin was an attempt to write specific unicode characters into specific 
    Qt objects so we can see which, if any, crash ENLIGHTEN on specific operating
    systems.

    This was created after discovering that writing 🟢 to BLEManager's BLESelector
    crashed Python, even though • worked fine.

    The end-result of this test was creation of wp_enlighten.ui.EmojiFeature.
    """

    def get_configuration(self):
        self.name = "Unicode Tester"
        self.streaming = False
        self.process_requests = False

        self.labels = [ 
            # these are all okay
            "one", "two", "three",
            "cm⁻¹", "°C",  "ENLIGHTEN™", "ⓘ ", "Bluetooth® LE", 
            "Ångstrom", "Å/cm⁻¹", "Hb (µmol/l Hb)", 

            # MacOS Qt struggles with these, although MacOS Python itself is fine
            "bang",             "💥", 
            "warning",          "⚠️", 
            "fast-forward",     "⏩ ", 
            "christmas",        "🎄", 
            "halloween",        "🎃", 
            "clover",           "☘️", 
            "heart",            "❤️", 
            "party",            "🎉", 
            "thanksgiving",     "🦃", 
            "easter",           "🐰", 
            "green bullet",     "🟢", 
            "wifi",             "🛜 ", 
            "bar chart",        "📶", 
            "peace",            "✌️", 
            "clipboard",        "📋" ]
        self.index = 0
        self.count = len(self.labels)

        self.field(name="Current Line", direction="output", datatype=str, initial=f"{self.index}-of-{len(self.labels)}", tooltip="which line was most-recently displayed")
        self.field(name="Next Line", direction="input", datatype="button", callback=self.next_callback, tooltip="display next line")

        cfu = self.ctl.form.ui
        self.dialog = TestSelector(cfu.controlWidget, ctl=self.ctl)

        self.dialog.show()
        self.dialog.reset()
        self.dialog.set_rescan_enabled(False)
        self.dialog.set_connect_enabled(False)

    def next_callback(self):
        if self.index < 0 or self.index >= len(self.labels):
            log.error("next: invalid index {index}")
        else:
            rssi = random.randint(1, 100)
            label = self.labels[self.index]
            log.debug(f"adding rssi {rssi}, label {label}")
            self.dialog.add_to_table(rssi=rssi, label=label)

        self.index = (self.index + 1) % len(self.labels)
        self.get_widget_from_name("Current Line").setText(f"{self.index}-of-{len(self.labels)}")

