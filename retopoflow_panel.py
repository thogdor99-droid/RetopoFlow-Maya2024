"""Dockable RetopoFlow interface for Maya 2024."""

from contextlib import contextmanager
from types import SimpleNamespace

from maya import cmds, mel
from PySide2 import QtCore, QtGui, QtWidgets as Qt

from retopoflow import APP_NAME
from retopoflow_scene import clear_stamped_meshes


PANEL_STYLE = """
QWidget#rfPanel { background: #202429; color: #e8eeef; }
QFrame[card="true"] { background: #282e34; border: 1px solid #3b464e; border-radius: 8px; }
QLabel { color: #e8eeef; background: transparent; }
QLabel[muted="true"] { color: #acb9c0; }
QLabel[heading="true"] { font-weight: bold; }
QLabel#rfStatus { color: #adc2c4; }
QPushButton {
    color: #e8eeef; background: #333d45; border: 1px solid #49575f;
    border-radius: 5px; padding: 4px 8px;
}
QPushButton:hover { background: #415158; border-color: #718b91; }
QPushButton:checked { background: #244b49; border-color: #5eb1a7; color: #d8fffa; }
QPushButton:focus { border-color: #66cec0; }
QPushButton:disabled { color: #a4aeb2; background: #2a3036; border-color: #3b464e; }
QPushButton[primary="true"]:enabled {
    background: #70d8c9; border-color: #70d8c9; color: #142a28; font-weight: bold;
}
QPushButton[primary="true"]:hover { background: #92e9dd; }
QCheckBox { color: #e8eeef; spacing: 6px; }
QCheckBox:disabled { color: #a4aeb2; }
QSpinBox, QDoubleSpinBox {
    color: #e8eeef; background: #20262b; border: 1px solid #47565f;
    border-radius: 4px; padding: 2px 5px;
}
QTabWidget::pane { border: 0; }
QTabBar::tab {
    background: #282e34; color: #b5c2c8; padding: 7px 13px;
    border-bottom: 2px solid #3b464e;
}
QTabBar::tab:selected { color: #e6fffc; border-bottom-color: #70d8c9; }
QScrollArea, QWidget[tabBody="true"] { background: #202429; border: 0; }
"""


@contextmanager
def signals_blocked(widget):
    previous = widget.blockSignals(True)
    try:
        yield
    finally:
        widget.blockSignals(previous)


def build_panel(backend):
    class RetopoFlowPanel(backend.Win):
        def __init__(self):
            backend.zi_Widget.zi_Windows.Frameless.__init__(self, parent=None)
            self.tips = []
            self.ctx = ""
            self._renderer_panels = {}
            self._reference_shape = None
            self._owns_live = False
            self.setupUi(self)
            self.setObjectName(APP_NAME)
            self.setWindowTitle(APP_NAME)
            self.setStyleSheet("")
            self.menuBar().hide()
            self.statusBar().hide()

            self.opt = backend.Options()
            self.wirefr = SimpleNamespace(
                createSet=lambda: backend.zi_wireframe.Win.createSet(None))
            self.colors = backend.zi_wireframe.OptVar()
            self.build_layout()
            self.load_settings()
            self.hk = backend.Hotkeys(self)
            self.setConnections()
            if self.hintsBtn.isChecked():
                self.setHints()
            if not self.helpBtn.isChecked():
                self.installTips()
            self.refreshColors()
            self.restore_scene_source()

        def build_layout(self):
            old = self.takeCentralWidget()
            old.hide()
            old.setParent(self)
            panel = Qt.QWidget(self)
            panel.setObjectName("rfPanel")
            panel.setStyleSheet(PANEL_STYLE)
            self.setCentralWidget(panel)
            layout = Qt.QVBoxLayout(panel)
            layout.setContentsMargins(12, 12, 12, 10)
            layout.setSpacing(9)

            for widget, label in (
                (self.pickSrcBtn, "Use Selected Mesh"), (self.refBox, "Reference"),
                (self.ziRailLaunchBtn, "Start Rail"), (self.quadBtn, "Quad Draw"),
                (self.strokeBtn, "Stroke"), (self.lineBtn, "Line"),
                (self.squareBtn, "Square"), (self.circleBtn, "Circle"),
                (self.closeStrokeBtn, "Close Stroke"), (self.lockedPinchChk, "Pinch"),
                (self.slidBtn, "Reset"), (self.displayProjBtn, "Preview"),
                (self.reversBridgBtn, "Reverse"), (self.glueBtn, "Glue"),
                (self.lazyBtn, "Lazy Brush"), (self.symmetryBtn, "Symmetry"),
                (self.freezeSymBtn, "Freeze Center"), (self.relaxBrBtn, "Relax"),
                (self.moveBtn, "Move"), (self.tweakBtn, "Tweak"),
                (self.freezeBtn, "Freeze Border"), (self.backfBtn, "Backfaces"),
                (self.viewportBtn, "Wireframe Settings"),
                (self.shaderApplyBtn, "Retopo Overlay"), (self.hudChk, "HUD"),
                (self.hotkeyBtn, "Hotkeys"), (self.helpBtn, "Help"),
                (self.hintsBtn, "Disable Hotkeys"),
            ):
                widget.setText(label)
            self.ziRailLaunchBtn.setProperty("primary", True)
            self.pickSrcBtn.setSizePolicy(Qt.QSizePolicy.Ignored, Qt.QSizePolicy.Fixed)
            self.pickSrcBtn.setMinimumWidth(115)
            self.pickSrcBtn.setToolTip("Use the selected high-resolution mesh as the retopology surface.")
            self.refBox.setToolTip("Make the source mesh unselectable in the viewport.")
            self.ziRailLaunchBtn.setToolTip("Activate the rail drawing tool on the source mesh.")
            self.quadBtn.setToolTip("Switch between RetopoFlow and Maya Quad Draw.")
            self.displayProjBtn.setToolTip("Preview the projection range in the viewport.")
            self.shaderApplyBtn.setToolTip("Toggle the RetopoFlow viewport overlay.")

            surface = self.card(layout, "Source Surface")
            self.row(surface, self.pickSrcBtn, self.refBox)
            for widget in (self.ziRailLaunchBtn, self.quadBtn):
                widget.setMinimumHeight(34)
            self.row(layout, self.ziRailLaunchBtn, self.quadBtn)

            tabs = Qt.QTabWidget()
            tabs.setDocumentMode(True)
            layout.addWidget(tabs, 1)
            draw = self.tab(tabs, "Draw")
            brushes = self.tab(tabs, "Brushes")
            viewport = self.tab(tabs, "Viewport")

            shapes = self.card(draw, "Stroke Shape")
            self.row(shapes, self.strokeBtn, self.lineBtn, self.squareBtn, self.circleBtn)
            self.row(shapes, self.closeStrokeBtn, self.glueBtn)

            topology = self.card(draw, "Patch Topology")
            for axis, spin, down, up, down_key, up_key in (
                ("U spans", self.Uspin, self.dnUBtn, self.upUBtn, self.uLabDn, self.uLabUp),
                ("V spans", self.Vspin, self.dnVBtn, self.upVBtn, self.vLabDn, self.vLabUp),
            ):
                spin.setDecimals(0)
                spin.setMinimum(1)
                down.setText("−")
                up.setText("+")
                down_key.setText("")
                up_key.setText("")
                self.row(topology, Qt.QLabel(axis), down_key, down, spin, up, up_key)
            self.row(topology, Qt.QLabel("Bridge divisions"), self.bridgeSpin, self.reversBridgBtn)
            self.row(topology, self.symmetryBtn, self.freezeSymBtn)

            projection = self.card(draw, "Projection")
            self.row(projection, self.projSlid, self.distanceSpin, self.displayProjBtn)
            self.row(projection, self.lockedPinchChk, self.pinchSlid, self.slidBtn)

            modes = self.card(brushes, "Brush Mode")
            self.row(modes, self.relaxBrBtn, self.moveBtn, self.tweakBtn)
            self.row(modes, self.freezeBtn, self.backfBtn)
            sliders = self.card(brushes, "Brush Settings")
            for label, name, slider in (
                (self.relaxrad_lab, "Relax radius", self.radiusSlid),
                (self.relaxint_lab, "Relax strength", self.forceSlid),
                (self.moverad_lab, "Move radius", self.tweakRadSlid),
            ):
                label.setText(name)
                self.row(sliders, label, slider)
            lazy = self.card(brushes, "Stroke Smoothing")
            self.row(lazy, self.lazyBtn)
            self.lazySpinDist.setPrefix("")
            self.lazySpinStrength.setPrefix("")
            self.row(lazy, Qt.QLabel("Distance"), self.lazySpinDist,
                     Qt.QLabel("Strength"), self.lazySpinStrength)

            display = self.card(viewport, "Display")
            self.row(display, self.shaderApplyBtn, self.hudChk)
            self.row(display, self.viewportBtn)
            palette = self.card(viewport, "Overlay Colors")
            self.color_buttons = []
            for label, attr in (("Surface", "surfColor"), ("Backface", "backfColor"),
                                ("Points", "pointColor"), ("Lines", "lineColor")):
                button = Qt.QPushButton(label)
                key = {"Points": "Point", "Lines": "Line"}.get(label, label) + " Color"
                self.color_buttons.append((button, attr, key))
                button.clicked.connect(
                    lambda checked=False, b=button, a=attr, k=key: self.choose_color(b, a, k))
            for start in (0, 2):
                self.row(palette, *(entry[0] for entry in self.color_buttons[start:start + 2]))

            for tab in (draw, brushes, viewport):
                tab.addStretch()
            about = Qt.QPushButton("About")
            about.setObjectName("retopoflowAboutButton")
            about.clicked.connect(self.show_about)
            self.row(layout, self.hotkeyBtn, self.hintsBtn, self.helpBtn, about)
            self.logLab.setObjectName("rfStatus")
            self.logLab.setWordWrap(True)
            self.row(layout, self.logLab)

        @staticmethod
        def card(layout, title):
            card = Qt.QFrame()
            card.setProperty("card", True)
            group = Qt.QVBoxLayout(card)
            group.setContentsMargins(10, 8, 10, 8)
            group.setSpacing(6)
            heading = Qt.QLabel(title)
            heading.setProperty("heading", True)
            group.addWidget(heading)
            layout.addWidget(card)
            return group

        @staticmethod
        def tab(tabs, title):
            scroll = Qt.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            body = Qt.QWidget()
            body.setProperty("tabBody", True)
            layout = Qt.QVBoxLayout(body)
            layout.setContentsMargins(0, 8, 0, 4)
            layout.setSpacing(8)
            scroll.setWidget(body)
            tabs.addTab(scroll, title)
            return layout

        @staticmethod
        def row(layout, *widgets):
            row = Qt.QHBoxLayout()
            row.setSpacing(5)
            for widget in widgets:
                widget.setStyleSheet("")
                if isinstance(widget, (Qt.QAbstractButton, Qt.QLabel)):
                    widget.setMinimumHeight(24 if widget.minimumHeight() < 34 else 34)
                    widget.setMaximumHeight(16777215)
                    widget.setMaximumWidth(16777215)
                if isinstance(widget, Qt.QPushButton):
                    widget.setIcon(QtGui.QIcon())
                    widget.setMinimumWidth(0 if widget.sizePolicy().horizontalPolicy()
                                           != Qt.QSizePolicy.Ignored else 115)
                    widget.setSizePolicy(widget.sizePolicy().horizontalPolicy(), Qt.QSizePolicy.Fixed)
                row.addWidget(widget, 1 if isinstance(widget, Qt.QSlider) else 0)
                widget.show()
            layout.addLayout(row)

        def load_settings(self):
            self.opt.mergeThreshold = 0.001
            if not cmds.optionVar(exists="ziCutUpdate"):
                cmds.optionVar(iv=("ziCutUpdate", 1))
            for widget, value in (
                (self.lazySpinStrength, self.opt.lazyStrength),
                (self.lazySpinDist, self.opt.lazyDistance),
                (self.distanceSpin, self.opt.distance),
                (self.projSlid, int(round(self.opt.distance * 10))),
                (self.bridgeSpin, self.opt.bdiv), (self.forceSlid, self.opt.intensity),
                (self.tweakRadSlid, self.opt.tweakR), (self.radiusSlid, self.opt.radius),
                (self.Uspin, self.opt.u), (self.Vspin, self.opt.v),
            ):
                widget.setValue(value)
            for widget, value in (
                (self.hudChk, True), (self.backfBtn, self.opt.backfaceBrush),
                (self.lazyBtn, self.opt.lazyActive), (self.freezeBtn, self.opt.freeze),
                (self.hintsBtn, self.opt.hints), (self.helpBtn, self.opt.helpDisplay),
                (self.glueBtn, self.opt.glueActive),
            ):
                widget.setChecked(bool(value))
            self.helpBtn.setText("Enable Help" if self.helpBtn.isChecked() else "Disable Help")
            self.pinchSlid.setEnabled(self.lockedPinchChk.isChecked())

        def restore_scene_source(self):
            for node in cmds.ls(type=backend.__tool__) or []:
                shapes = cmds.listConnections(node + ".ziRailMesh", source=True,
                                              destination=False, shapes=True, type="mesh") or []
                if shapes:
                    shape = cmds.ls(shapes[0], long=True)[0]
                    parents = cmds.listRelatives(shape, parent=True, fullPath=True) or [shape]
                    self.opt.sourceShape = shape
                    short = cmds.ls(parents[0], shortNames=True)[0]
                    self.pickSrcBtn.setText(short)
                    with signals_blocked(self.refBox):
                        self.refBox.setChecked(cmds.getAttr(shape + ".overrideDisplayType") == 2)
                    self.update_source_ui()
                    return
            self.opt.sourceShape = ""
            self.pickSrcBtn.setText("Use Selected Mesh")
            with signals_blocked(self.refBox):
                self.refBox.setChecked(False)
            self.update_source_ui()

        def update_source_ui(self):
            ready = self.has_source()
            for widget in (self.ziRailLaunchBtn, self.quadBtn, self.refBox):
                widget.setEnabled(ready)
            if ready:
                name = self.pickSrcBtn.text()
                self.pickSrcBtn.setToolTip(name + "\nSelect another mesh and click to replace the source.")
                self.console("Source: " + name.rsplit("|", 1)[-1])
            else:
                self.pickSrcBtn.setToolTip("Use the selected high-resolution mesh.")
                self.console("Select a mesh in Maya, then click Use Selected Mesh.")

        def has_source(self):
            return bool(self.opt.sourceShape and cmds.objExists(self.opt.sourceShape))

        def connect(self, node1, attr1, node2, attr2):
            # The engine uses these names for DAG links. PySide also defines them.
            self.linkJob(node1, attr1, node2, attr2, True)

        def disconnect(self, node1, attr1, node2, attr2):
            self.linkJob(node1, attr1, node2, attr2, False)

        def pickSource(self):
            selection = cmds.ls(selection=True, objectsOnly=True, long=True) or []
            if not selection:
                self.console("Select a polygon mesh to use as the source.")
                return
            transform = selection[0]
            if cmds.nodeType(transform) == "mesh":
                transform = cmds.listRelatives(transform, parent=True, fullPath=True)[0]
            if not backend.Mesh(transform).shape():
                self.console("Select a polygon mesh to use as the source.")
                return
            if cmds.ls(selection=True, long=True) != [transform]:
                cmds.select(transform, replace=True)
            super().pickSource()
            self.update_source_ui()

        def launching(self):
            if not self.has_source():
                self.ziRailLaunchBtn.setChecked(False)
                self.update_source_ui()
                return
            super().launching()
            self._owns_live = False
            self.console("Rail is active. Draw on the source surface.")

        def toggleQuadMode(self):
            if not self.has_source():
                self.update_source_ui()
                return

            if "nexQuadDrawCtx" in cmds.currentCtx():
                super().toggleQuadMode()
                self.console(f"{APP_NAME} Rail is active.")
            else:
                target = self.getShapeSelection()
                source = cmds.ls(self.opt.sourceShape, long=True)[0]
                if target and source in (cmds.ls(target, long=True) or []):
                    target = None
                cmds.makeLive(self.pickSrcBtn.text())
                if target:
                    cmds.select(target, replace=True)
                else:
                    cmds.select(clear=True)
                mel.eval("dR_quadDrawTool")
                self.wirefr.createSet()
                if target:
                    cmds.sets(target, edit=True, forceElement=backend.SETNAME)
                cmds.optionVar(stringValue=("ziRail_info1", "QUADDRAW activated"))
                self.console("Quad Draw is active.")
            self._owns_live = "nexQuadDrawCtx" in cmds.currentCtx()

        def setAsReference(self, shape, state):
            super().setAsReference(shape, state)
            self._reference_shape = shape if state == 2 else None

        def clearAllGeoAttributes(self):
            clear_stamped_meshes(cmds, backend.ATTRSNAP)

        def applyViewport(self):
            if self.shaderApplyBtn.isChecked():
                panels = cmds.getPanel(type="modelPanel") or []
                for panel in panels:
                    renderer = cmds.modelEditor(panel, query=True, rendererName=True)
                    override = cmds.modelEditor(panel, query=True, rendererOverrideName=True)
                    if override != "VertextureViewport":
                        self._renderer_panels[panel] = (renderer, override or "")
                        cmds.modelEditor(panel, edit=True, rendererName="vp2Renderer",
                                         rendererOverrideName="VertextureViewport")
                shape = self.getShapeSelection()
                if shape:
                    self.setStamp(shape)
                    self.setShading(shape, True)
                self.console("Retopo overlay enabled.")
            else:
                self.restore_renderers()
                self.clearAllGeoAttributes()
                self.console("Retopo overlay disabled.")

        def restore_renderers(self):
            panels = set(cmds.getPanel(type="modelPanel") or [])
            for panel, (renderer, override) in self._renderer_panels.items():
                if panel in panels and cmds.modelEditor(
                        panel, query=True, rendererOverrideName=True) == "VertextureViewport":
                    cmds.modelEditor(panel, edit=True, rendererName=renderer,
                                     rendererOverrideName=override)
            self._renderer_panels.clear()

        def show_about(self):
            dialog = self.findChild(Qt.QDialog, "RetopoFlowAbout")
            if dialog is None:
                dialog = Qt.QDialog(self)
                dialog.setObjectName("RetopoFlowAbout")
                dialog.setWindowTitle(f"About {APP_NAME}")
                layout = Qt.QVBoxLayout(dialog)
                layout.addWidget(Qt.QLabel(
                    f"<b>{APP_NAME}</b><p>Maya 2024 · Windows</p>"
                ))
                buttons = Qt.QDialogButtonBox(Qt.QDialogButtonBox.Close)
                buttons.rejected.connect(dialog.close)
                layout.addWidget(buttons)
            dialog.show()
            dialog.raise_()
            dialog.activateWindow()
            return dialog

        def displayHotkeys(self):
            previous = set(Qt.QApplication.topLevelWidgets())
            try:
                super().displayHotkeys()
            except AttributeError as error:
                # The engine calls its theme helper on a standard Qt dialog.
                if error.name != "restoreTheme" or not isinstance(error.obj, Qt.QDialog):
                    raise
            engine_title = f"{backend.__tool__} HotKeys Manager"
            for dialog in set(Qt.QApplication.topLevelWidgets()) - previous:
                if isinstance(dialog, Qt.QDialog) and dialog.windowTitle() == engine_title:
                    dialog.setWindowTitle(f"{APP_NAME} Hotkeys")
                    break

        def setViewport(self):
            self.loadPlugin()
            window = backend.zi_wireframe.main(dockable=False, show=False)
            window.setWindowTitle(f"{APP_NAME} Wireframe Settings")
            window.setObjectName("RetopoFlowWireframeSettings")
            logo_action = window.bar.actions()[0]
            logo_action.setVisible(False)
            title = Qt.QLabel(APP_NAME)
            window.bar.insertWidget(logo_action, title)
            window.butAbout.clicked.disconnect()
            window.butAbout.clicked.connect(self.show_about)
            window.show(dockable=False)
            return window

        def release_scene(self):
            if self.shaderApplyBtn.isChecked():
                self.shaderApplyBtn.setChecked(False)
                self.applyViewport()
            if self._reference_shape:
                self.refBox.setChecked(False)
                self._reference_shape = None
            if self._owns_live and "nexQuadDrawCtx" in cmds.currentCtx():
                cmds.makeLive(none=True)
                if cmds.objExists(backend.SETNAME):
                    cmds.delete(backend.SETNAME)
            self._owns_live = False

        def event(self, event):
            return Qt.QMainWindow.event(self, event)

        def changeDistanceSlider(self):
            self.displayProjBtn.setChecked(True)
            with signals_blocked(self.distanceSpin):
                self.distanceSpin.setValue(self.projSlid.value() / 10.0)
            self.changeDistance()

        def changeDistance(self):
            with signals_blocked(self.projSlid):
                self.projSlid.setValue(int(round(self.distanceSpin.value() * 10)))
            super().changeDistance()

        def resetPinch(self):
            if self.pinchSlid.value():
                self.pinchSlid.setValue(0)
            else:
                self.setPinch(0)

        def spansArrow(self, spin, step):
            spin.setValue(spin.value() + step)
            spin.editingFinished.emit()

        def slidValue(self, widget):
            if widget is not self.tweakRadSlid:
                super().slidValue(widget)

        def refreshColors(self):
            for button, attr, _ in self.color_buttons:
                self.show_color(button, self.read_color(attr))

        def read_color(self, attr):
            channels = getattr(self.colors, attr)
            return QtGui.QColor.fromRgbF(*(min(1.0, max(0.0, x)) for x in channels))

        @staticmethod
        def show_color(button, color):
            swatch = QtGui.QPixmap(16, 12)
            swatch.fill(color)
            button.setIcon(QtGui.QIcon(swatch))

        def choose_color(self, button, attr, key):
            color = Qt.QColorDialog.getColor(self.read_color(attr), self, button.text())
            if color.isValid():
                channels = zip(backend.zi_wireframe.kColors[key], color.getRgbF()[:3])
                cmds.optionVar(floatValue=list(channels))
                self.show_color(button, color)
                cmds.refresh(currentView=True, force=True)

        def desinstallTips(self):
            super().desinstallTips()
            self.tips.clear()

        def console(self, *messages):
            if messages:
                self.logLab.setText(" · ".join(map(str, messages)))

    return RetopoFlowPanel()
