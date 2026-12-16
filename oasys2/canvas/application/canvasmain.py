import os
import io
import platform
import pickle
import tempfile
import logging
import concurrent.futures
import types
from typing import Optional
from xml.etree import ElementTree
from contextlib import contextmanager
from datetime import datetime, timedelta
import importlib_resources
import importlib_metadata

from AnyQt.QtWidgets import (
    QWidget, QMenu, QAction, QDialog, QMessageBox, QFileDialog,
    QHBoxLayout, QLineEdit, QPushButton, QCheckBox, QVBoxLayout, QLabel,
    QFormLayout, QComboBox, QApplication, QInputDialog
)
from AnyQt.QtGui import (
    QKeySequence, QIcon
)
from AnyQt.QtCore import Qt ,QSettings, QEvent, QStandardPaths, \
    pyqtSlot as Slot, pyqtSignal as Signal

from orangecanvas.application.settings import FormLayout
from orangecanvas.scheme import readwrite
from orangecanvas.application import (
    canvasmain, welcomedialog, schemeinfo, settings
)
from orangecanvas.gui.utils import (
    message_critical, message_warning, message_information
)
from orangecanvas.utils.settings import QSettings_readArray

from orangecanvas import config

import oasys2.canvas.application.addons as addons
import oasys2.canvas.application.internal_libraries as internal_libraries
import oasys2.canvas.scheme.readwrite as oasys_readwrite

from oasys2.canvas.application.internal_libraries import InternalLibrariesManagerDialog
from oasys2.canvas.application.addons import AddonManagerDialog, have_install_permissions

from oasys2.widget.workflow import widgetsscheme
from oasys2.canvas.config import OasysConfig, Releases
from oasys2.canvas.util.canvas_util import ShowWaitDialog
from urllib.request import urlopen

class OASYSUserSettings(settings.UserSettingsDialog):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # find an hide the "Show welcome screen" check box
        showwelcome = self.findChild(QCheckBox, name="show-welcome-screen")
        if showwelcome is not None:
            showwelcome.hide()

        generaltab = self.widget(0)
        outputtab  = self.widget(2)

        outputtab = QWidget()
        self.addTab(outputtab, self.tr("OASYS"),
                    toolTip="Settings related to OASYS")
        form = FormLayout()
        outputtab.setLayout(form)

        box2 = QWidget(self, objectName="working-directory-container")
        layout = QVBoxLayout()
        self.default_wd_label = QLabel(widgetsscheme.check_working_directory(QSettings().value("output/default-working-directory", "", type=str)))
        pb = QPushButton("Change ...")
        pb.clicked.connect(self.change_working_directory)

        layout.addWidget(self.default_wd_label)
        layout.addWidget(pb)
        box2.setLayout(layout)

        box0 = QWidget(self)

        layout0 = QVBoxLayout()
        layout0.setContentsMargins(0, 0, 0, 0)
        self.combo_ai_assistant = QComboBox()
        self.combo_ai_assistant.addItems([self.tr("No"),  self.tr("Yes")])
        self.combo_ai_assistant.setCurrentIndex(QSettings().value("oasys/ai_assistant_enabled", 0, int))
        self.combo_ai_assistant.currentIndexChanged.connect(self.change_ai_assistant)

        layout0.addWidget(self.combo_ai_assistant)
        box0.setLayout(layout0)

        cb_change_title = QCheckBox(
            self.tr("Add Numeral on New/Duplicate"),
            objectName="add-numeral-on-new-duplicate",
            toolTip=self.tr("Enable adding Numeral on New/Duplicate")
        )
        self.bind(cb_change_title, "checked", "oasys/change_title_on_new_duplicate")

        box3 = QWidget(self)

        layout3 = QVBoxLayout()
        layout3.setContentsMargins(0, 0, 0, 0)
        self.combo_automatic_save = QComboBox()
        self.combo_automatic_save.addItems([self.tr("Never"),
                                  self.tr("5 min"),
                                  self.tr("10 min"),
                                  self.tr("30 min"),
                                  self.tr("60 min")])

        self.combo_automatic_save.setCurrentIndex(QSettings().value("output/automatic-save-minutes", 0, int))
        self.combo_automatic_save.currentIndexChanged.connect(self.change_automatic_save)

        layout3.addWidget(self.combo_automatic_save)
        box3.setLayout(layout3)

        box8 = QWidget(self)

        layout8 = QVBoxLayout()
        layout8.setContentsMargins(0, 0, 0, 0)

        self.combo_show_effective_source_size = QComboBox()
        self.combo_show_effective_source_size.addItems([self.tr("No"), self.tr("Yes")])
        self.combo_show_effective_source_size.setCurrentIndex(QSettings().value("output/show-effective-source-size", 0, int))
        self.combo_show_effective_source_size.currentIndexChanged.connect(self.change_show_effective_source_size)

        layout8.addWidget(self.combo_show_effective_source_size)
        box8.setLayout(layout8)

        box5 = QWidget(self)

        layout5 = QVBoxLayout()
        layout5.setContentsMargins(0, 0, 0, 0)

        self.combo_default_cm_shadow = QComboBox()
        self.combo_default_cm_shadow.addItems([self.tr("gray"), self.tr("reversed gray"), self.tr("temperature")])
        self.combo_default_cm_shadow.setCurrentText(QSettings().value("output/shadow-default-colormap", "temperature", str))
        self.combo_default_cm_shadow.currentIndexChanged.connect(self.change_default_cm_shadow)

        layout5.addWidget(self.combo_default_cm_shadow)
        box5.setLayout(layout5)

        box6 = QWidget(self)

        layout6 = QVBoxLayout()
        layout6.setContentsMargins(0, 0, 0, 0)

        self.combo_default_cm_srw = QComboBox()
        self.combo_default_cm_srw.addItems([self.tr("gray"), self.tr("reversed gray"), self.tr("temperature")])
        self.combo_default_cm_srw.setCurrentText(QSettings().value("output/srw-default-colormap", "gray", str))
        self.combo_default_cm_srw.currentIndexChanged.connect(self.change_default_cm_srw)

        layout6.addWidget(self.combo_default_cm_srw)
        box6.setLayout(layout6)

        box7 = QWidget(self)

        layout7 = QVBoxLayout()
        layout7.setContentsMargins(0, 0, 0, 0)

        self.combo_default_pm_srw = QComboBox()
        self.combo_default_pm_srw.addItems([self.tr("Element by Element (Wofry)"), self.tr("Element by Element (Native)"), self.tr("Whole Beamline (Native)")])
        self.combo_default_pm_srw.setCurrentIndex(QSettings().value("output/srw-default-propagation-mode", 1, int))
        self.combo_default_pm_srw.currentIndexChanged.connect(self.change_default_pm_srw)

        layout7.addWidget(self.combo_default_pm_srw)
        box7.setLayout(layout7)

        for i in range(generaltab.layout().count()):
            widget = generaltab.layout().itemAt(i).widget()

            if not widget is None and widget.objectName() == "startup-group":
                cb_update = QCheckBox(self.tr("No auto-update inner libraries"), self, objectName="no-update-inner-libraries")
                self.bind(cb_update, "checked", "startup/no-update-inner-libraries")
                widget.layout().addWidget(cb_update)

        layout: QFormLayout = generaltab.layout()
        label: QLabel = layout.itemAt(0, QFormLayout.ItemRole.LabelRole).widget()

        if label.text() == "Nodes": index = 0
        else:                       index = 1
        result = layout.takeRow(index)
        nodes  = result.fieldItem.widget()
        nodes.layout().addWidget(cb_change_title)

        generaltab.layout().insertRow(0, result.labelItem.widget(), nodes)

        generaltab.layout().insertRow(
            0, self.tr("Automatically save every"), box3)

        outputtab.layout().insertRow(
            0, self.tr("SRW: Default Propagation Mode"), box7)

        outputtab.layout().insertRow(
            0, self.tr("SRW: Default Colormap"), box6)

        outputtab.layout().insertRow(
            0, self.tr("Shadow4: Default Colormap"), box5)

        outputtab.layout().insertRow(
            0, self.tr("Shadow4: Show Effective Source Size"), box8)

        outputtab.layout().insertRow(
            0, self.tr("AI Assistant Enabled"), box0)

        outputtab.layout().insertRow(
            0, self.tr("Default working directory"), box2)


    def change_ai_assistant(self):
        QSettings().setValue("oasys/ai_assistant_enabled", self.combo_ai_assistant.currentIndex())

    def change_automatic_save(self):
        QSettings().setValue("output/automatic-save-minutes", self.combo_automatic_save.currentIndex())
        
    def change_show_effective_source_size(self):
        QSettings().setValue("output/show-effective-source-size", self.combo_show_effective_source_size.currentIndex())

    def change_default_cm_shadow(self):
        QSettings().setValue("output/shadow-default-colormap", self.combo_default_cm_shadow.currentText())

    def change_default_cm_srw(self):
        QSettings().setValue("output/srw-default-colormap", self.combo_default_cm_srw.currentText())

    def change_default_pm_srw(self):
        QSettings().setValue("output/srw-default-propagation-mode", self.combo_default_pm_srw.currentIndex())

    def change_working_directory(self):
        cur_wd = widgetsscheme.check_working_directory(QSettings().value("output/default-working-directory", os.path.expanduser("~/Oasys2"), type=str))
        new_wd = QFileDialog.getExistingDirectory(self, "Set working directory", cur_wd)
        if new_wd:
            new_wd = widgetsscheme.check_working_directory(new_wd)
            QSettings().setValue("output/default-working-directory", new_wd)
            self.default_wd_label.setText(new_wd)

class OASYSSchemeInfoDialog(schemeinfo.SchemeInfoDialog):
    def __init__(self, parent=None, existing_scheme=False, **kwargs):
        super().__init__(parent, **kwargs)

        # removing last row
        self.layout().itemAt(1).widget().setVisible(False)

        # Insert a 'Working Directory' row in the editor form.
        layout = self.editor.layout()

        self.working_dir_edit = QWidget(self)
        self.working_dir_edit.setLayout(QHBoxLayout())
        self.working_dir_edit.layout().setContentsMargins(0, 0, 0, 0)

        settings = QSettings()

        self.working_dir_line = QLineEdit(self)
        self.working_dir_line.setReadOnly(True)

        cur_wd = widgetsscheme.check_working_directory(settings.value("output/default-working-directory", "", type=str) or os.path.expanduser("~/Oasys2"))

        self.working_dir_line.setText(cur_wd)
        pb = QPushButton("Change ...")
        pb.clicked.connect(self.__change_working_directory)

        self.working_dir_edit.layout().addWidget(self.working_dir_line)
        self.working_dir_edit.layout().addWidget(pb)

        layout.insertRow(2, self.tr("Working directory"), self.working_dir_edit)

        label = QLabel("")

        richText = "<html><head><meta name=\"qrichtext\" content=\"1\" /></head>" + \
                       "<body style=\" white-space: pre-wrap; " + \
                       "font-size:9pt; font-weight:400; font-style:normal; text-decoration:none;\">" + \
                       "<p style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; " +\
                       "margin-right:0px; -qt-block-indent:0; text-indent:0px; font-size:12pt;\">&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;(effective for ShadowOui only)</p>" "</body></html>"

        label.setText(richText)

        # Fix the widget tab order.
        item = layout.itemAt(1, QFormLayout.FieldRole)
        if item.widget() is not None:
            QWidget.setTabOrder(self.working_dir_line, pb)

    def setScheme(self, scheme):
        super().setScheme(scheme)
        self.working_dir_line.setText(scheme.working_directory)

    def __change_working_directory(self):
        cur_wd = widgetsscheme.check_working_directory(self.working_dir_line.text())
        new_wd = widgetsscheme.check_working_directory(QFileDialog.getExistingDirectory(self, self.tr("Set working directory"), cur_wd))
        if new_wd: self.working_dir_line.setText(new_wd)

    def title(self):
        return self.editor.title()

    def description(self):
        return self.editor.description()

    def workingDirectory(self):
        return self.working_dir_line.text()

def addons_cache_dir():
    cachedir = os.path.join(config.cache_dir(), "addons-cache")
    os.makedirs(cachedir, exist_ok=True)
    return cachedir


def addons_cache_path():
    cachedir = addons_cache_dir()
    cachename = "items-cache.pickle"
    return os.path.join(cachedir, cachename)


def _mktemp(dir, prefix, suffix=None, delete=False):
    return tempfile.NamedTemporaryFile(
        prefix=prefix, suffix=suffix, dir=dir, delete=False)


@contextmanager
def atomicupdate(filepath):
    dirname, basename = os.path.split(filepath)

    if not basename:
        raise ValueError("must name a file")

    basename, ext = os.path.splitext(basename)

    f = _mktemp(dirname, prefix=basename + "-", suffix=ext, delete=False)
    tempfilename = f.name

    try:
        stat = os.stat(filepath)
    except FileNotFoundError:
        os.chmod(tempfilename, 0o644)
    else:
        # Copy user, group and access flags
        if platform.system() != 'Windows':
            os.chown(tempfilename, stat.st_uid, stat.st_gid)
        os.chmod(tempfilename, stat.st_mode)

    try:
        yield f
    except BaseException:
        f.close()
        os.remove(tempfilename)
        raise
    else:
        f.close()

    try:
        os.replace(tempfilename, filepath)
    except OSError:
        os.remove(tempfilename)
        raise

def store_pypi_packages(items):
    with atomicupdate(addons_cache_path()) as f:
        pickle.dump(items, f)

def load_pypi_packages():
    try:
        with open(addons_cache_path(), "rb") as f:
            try:
                items = pickle.load(f)
            except Exception:
                items = []
    except OSError:
        items = []
    return items

def load_pypi_internal_libraries():
    return internal_libraries.list_available_internal_libraries()

def resource_path(path):
    ref = importlib_resources.files(__name__) / path
    with importlib_resources.as_file(ref) as resource_path: return str(resource_path)

from oasys2.canvas.util.external_command import run_command
from orangecanvas.document import commands
from orangecanvas.document.schemeedit import uniquify, nodes_top_left, remove_copy_number, UsageStatistics, UndoCommand

def paste(*args, **kwargs):
    self        = args[0]
    nodedups    = args[1]
    linkdups    = args[2]
    pos         = args[3]
    commandname = kwargs.get("commandname", None)

    scheme = self.scheme()
    if scheme is None: return

    change_title = QSettings().value("oasys/change_title_on_new_duplicate", True, type=bool)

    # find unique names for new nodes
    if change_title:
        allnames = {node.title for node in scheme.nodes}
        for nodedup in nodedups:
            nodedup.title = uniquify(
                remove_copy_number(nodedup.title), allnames,
                pattern="{item} ({_})", start=1
            )
            allnames.add(nodedup.title)

    if pos is not None:
        # top left of nodedups brect
        origin = nodes_top_left(nodedups)
        delta = pos - origin
        # move nodedups to be relative to pos
        for nodedup in nodedups:
            nodedup.position = (
                nodedup.position[0] + delta.x(),
                nodedup.position[1] + delta.y(),
            )
    if commandname is None: commandname = self.tr("Paste")

    # create nodes, links
    command = UndoCommand(commandname)

    macrocommands = []
    for nodedup in nodedups:
        macrocommands.append(commands.AddNodeCommand(scheme, nodedup, parent=command))
    for linkdup in linkdups:
        macrocommands.append(commands.AddLinkCommand(scheme, linkdup, parent=command))

    statistics = self.usageStatistics()
    statistics.begin_action(UsageStatistics.Duplicate)
    self._SchemeEditWidget__undoStack.push(command)
    scene = self._SchemeEditWidget__scene

    # deselect selected
    selected = self.scene().selectedItems()
    for item in selected: item.setSelected(False)

    # select pasted
    for node in nodedups:
        item = scene.item_for_node(node)
        item.setSelected(True)


class OASYSMainWindow(canvasmain.CanvasMainWindow):
    automatic_save = Signal()

    def __init__(self, parent=None, no_update=False, **kwargs):
        super().__init__(parent, **kwargs)

        # replace the paste method with our new one, where the dupoicate do not add a progressive number
        self.scheme_widget._SchemeEditWidget__paste = types.MethodType(paste, self.scheme_widget)

        self.is_main = True
        self.menu_registry = None

        self.last_scheme_directory = QSettings().value("output/default-working-directory",
                                                        QStandardPaths.standardLocations(QStandardPaths.StandardLocation.DocumentsLocation)[0], type=str)

        settings = QSettings()
        updateperiod = settings.value("oasys/addon-update-check-period", defaultValue=1, type=int)
        try:            timestamp = os.stat(addons_cache_path()).st_mtime
        except OSError: timestamp = 0

        lastdelta = datetime.now() - datetime.fromtimestamp(timestamp)
        self._log = logging.getLogger(__name__)
        self._log.info("Time from last update %s (%s)", lastdelta, timestamp)
        check = updateperiod >= 0 and abs(lastdelta) > timedelta(minutes=updateperiod)

        self.__executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.__pypi_addons_f = None
        self.__pypi_addons = None
        self.__updatable = 0

        self.__pypi_internal_libraries = None
        self.__internal_library_to_update = None
        self.__internal_library_updatable = 0
        self.__internal_library_to_install = None
        self.__internal_library_installable = 0

        # AUTOMATIC UPDATE OF THE INTERNAL LIBRARIES
        if not no_update: self.__set_pypi_internal_libraries(load_pypi_internal_libraries())

        if check:
            f = self.__executor.submit(addons.list_available_versions)
            f.add_done_callback(addons.method_queued(self.__set_pypi_addons_f, (object,)))
            self.__pypi_addons_f = f
        else:
            try:
                items = load_pypi_packages()
            except Exception:
                pass
            else:
                self.__set_pypi_addons(items)

        self.automatic_save.connect(self.automatic_save_scheme)

        # PUT OLD CODE HERE IN CASE OF ROLLBACK

        for menu in self.menuBar().children():
            if menu.objectName() == "file-menu":
                file_menu = menu
                break

        self.open_and_freeze_action.setText("Open Remote")
        self.open_and_freeze_action.setToolTip("Open a new remote workflow ")
        self.open_and_freeze_action.triggered.disconnect(self.open_and_freeze_scheme)
        self.open_and_freeze_action.triggered.connect(self._open_remote_scheme)

        self.open_action.triggered.disconnect(self.open_scheme)
        self.open_action.triggered.connect(self._open_scheme)

        self.new_action.triggered.disconnect(self.new_workflow_window)
        self.new_action.triggered.connect(self._new_scheme)

        self.reload_last_action.triggered.disconnect(self.reload_last)
        self.reload_last_action.triggered.connect(self._reload_last)

        if platform.system() == "Darwin":
            self.new_instance_action = \
                QAction(self.tr("New OASYS instance"), self,
                        objectName="new-oasys-instance",
                        toolTip=self.tr("Run a new OASYS2 instance"),
                        triggered=self._new_instance,
                        icon=canvasmain.load_styled_svg_icon("Open.svg")
                        )

            file_menu.addSeparator()
            file_menu.addAction(self.new_instance_action)

    def set_secondary(self):
        self.is_main = False

    def restore(self):
        super(OASYSMainWindow, self).restore()

        default_dir = QSettings().value("output/default-working-directory",
                                        QStandardPaths.standardLocations(QStandardPaths.StandardLocation.DocumentsLocation)[0], type=str)
        self.last_scheme_directory = QSettings().value("last-scheme-dir", default_dir, type=str)
        if not os.path.exists(self.last_scheme_directory): self.last_scheme_directory = default_dir

    @Slot(object)
    def __set_pypi_addons_f(self, f):
        if f.exception():
            err = f.exception()
            self._log.error("Error querying PyPi",
                            exc_info=(type(err), err, None))
        else:
            self.__set_pypi_addons(f.result())
            store_pypi_packages(self.__pypi_addons)

    def __set_pypi_addons(self, items):
            self.__pypi_addons = items
            self._log.debug("Got pypi packages: %r", self.__pypi_addons)
            items = addons.installable_items(
                self.__pypi_addons,
                [ep.dist for ep in OasysConfig.addon_entry_points()])

            self.__updatable = sum(addons.is_updatable(item) for item in items)

    def __set_pypi_internal_libraries(self, items):
        if not items is None:
            self.__pypi_internal_libraries = items

            class EntryPoint():
                def __init__(self, project_name, version):
                    self.project_name = project_name
                    self.version      = version

            entry_points = []
            #for internal_library in self.__pypi_internal_libraries:
            #    try:
            #        entry_points.append(EntryPoint(internal_library.name, pkg_resources.get_distribution(internal_library.name).version))
            #    except pkg_resources.DistributionNotFound:
            #        pass
            for internal_library in self.__pypi_internal_libraries:
                try:
                    version = importlib_metadata.version(internal_library.name)
                    entry_points.append(EntryPoint(internal_library.name, version))
                except importlib_metadata.PackageNotFoundError:
                    pass

            items = addons.installable_items(self.__pypi_internal_libraries, entry_points)

            self.__internal_library_to_update = []
            self.__internal_library_to_install = []
            for item in items:
                if internal_libraries.is_updatable(item):     self.__internal_library_to_update.append(item)
                elif internal_libraries.is_installable(item): self.__internal_library_to_install.append(item)

            self.__internal_library_updatable   = len(self.__internal_library_to_update)
            self.__internal_library_installable = len(self.__internal_library_to_install)

    def automatic_save_scheme(self):
        """Save the current scheme. If the scheme does not have an associated
        path then prompt the user to select a scheme file. Return
        QDialog.Accepted if the scheme was successfully saved and
        QDialog.Rejected if the user canceled the file selection.

        """
        document    = self.current_document()
        curr_scheme = document.scheme()
        path        = document.path()

        save_to_filename = (path + "~") if path else ("automatic_save_" + str(id(self)) + ".ows~")

        if self.save_scheme_to(curr_scheme, save_to_filename): return QDialog.Accepted
        else:                                                  return QDialog.Rejected

    def save_scheme_to(self, scheme, filename):  # type: (Scheme, str) -> bool
        class ConfirmDialog(QMessageBox):
            def __init__(self, parent, message, title):
                super(ConfirmDialog, self).__init__(parent)
                self.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
                self.setIcon(QMessageBox.Question)
                self.setText(message)
                self.setWindowTitle(title)

            @classmethod
            def confirmed(cls, parent=None, message="Confirm Action?", title="Confirm Action"):
                return ConfirmDialog(parent, message, title).exec() == QMessageBox.Ok

        save_it = True
        if scheme.is_older_oasys:
            save_it = ConfirmDialog.confirmed(self,
                                              message="This workspace was created with an older version of OASYS.\n"
                                                      "Saving it will convert it to OASYS2. Confirm?",
                                              title="Confirm saving older OASYS workspace")

        if save_it:
            result = super(OASYSMainWindow, self).save_scheme_to(scheme, filename)
            if result and scheme.is_older_oasys: scheme.is_older_oasys = False
            return result
        else:
            return False

    def open_and_freeze_scheme(self): raise NotImplementedError("This mode is not supported by OASYS 2")

    def open_example_scheme(self, path):  # type: (str) -> None
        document = self.current_document()
        if document.isModifiedStrict():
            if self.ask_save_changes() == QDialog.Rejected:
                return QDialog.Rejected

        # open a workflow without filename/directory tracking.
        new_scheme = self.new_scheme_from(path)
        if new_scheme is not None: self.set_scheme(new_scheme)


    def _new_scheme(self):
        document = self.current_document()
        if document.isModifiedStrict():
            # Ask for save changes
            if self.ask_save_changes() == QDialog.Rejected:
                return QDialog.Rejected

        new_scheme = widgetsscheme.OASYSWidgetsScheme(parent=self)

        status = self.show_scheme_properties_for(new_scheme, self.tr("New Workflow"))

        if status == QDialog.Rejected: return QDialog.Rejected
        elif not os.path.isdir(new_scheme.working_directory):
            message_information(
                "Workflow Working Directory does not exist\n\n"
                "project creation aborted",
                parent=self)

            return QDialog.Rejected

        self._set_new_scheme(new_scheme)
        self._log.info("Changing current work dir to '%s'", new_scheme.working_directory)
        os.chdir(new_scheme.working_directory)

        return QDialog.Accepted

    def _new_scheme_from(self, filename):
        """
        Reimplemented from `CanvasMainWindow.new_scheme_from`.
        Create and return a new :class:`WidgetsScheme` from `filename`.
        Return `None` if an error occurs or the user aborts the process.
        """
        log = logging.getLogger(__name__)

        default_workdir = widgetsscheme.check_working_directory(QSettings().value("output/default-working-directory", os.path.expanduser("~/Oasys2"), type=str))

        if "http" in filename: is_remote = True
        else: is_remote = False

        try:
            try:
                if is_remote: contents = urlopen(filename)
                else:         contents = io.BytesIO(open(filename, "rb").read())
            except Exception as e:
                message_critical(
                     self.tr("Could not load an OASYS " + ("Remote " if is_remote else "") + "Workflow file"),
                     title=self.tr("Error"),
                     informative_text=self.tr("An I/O error occurred while loading '%s'.") % filename + ":\n\n" + str(e),
                     exc_info=False,
                     parent=self)
                return None

            doc  = ElementTree.parse(contents)
            root = doc.getroot()
            working_directory  = root.get("working_directory", default_workdir)
            title              = root.get("title", "untitled")
            description        = root.get("description", "")
            # First parse the contents into intermediate representation
            # to catch format errors early (will be re-parsed later).
            try:
                readwrite.parse_ows_etree_v_2_0(doc)
            except Exception:
                message_critical(
                     self.tr("Could not load an OASYS Workflow file"),
                     title=self.tr("Error"),
                     informative_text=self.tr("An unexpected error occurred "
                                              "while loading '%s'.") % filename,
                     exc_info=True,
                     parent=self)
                return None

            working_directory = widgetsscheme.check_working_directory(working_directory)

            if not working_directory or not os.path.isdir(working_directory): working_directory = default_workdir
        except Exception:
            return None

        # change working directory of units on open

        new_scheme = widgetsscheme.OASYSWidgetsScheme(parent=self)

        if not title is None: new_scheme.title = title
        new_scheme.working_directory = working_directory
        if not description is None: new_scheme.description = description

        status = self.show_scheme_properties_for(new_scheme, self.tr("Properties of " + new_scheme.title))

        if status == QDialog.Rejected or new_scheme.working_directory is None:
            log.info("Confirmation/Modification of workflow properties aborted by user")
            message_information(
                "Confirmation/Modification of workflow properties canceled by user\n\n"
                "project load aborted",
                parent=self)

            return None
        else:
            new_title       = new_scheme.title
            new_description = new_scheme.description

            message = None
            if title             != new_scheme.title:             message = "Workflow title"
            if working_directory != new_scheme.working_directory: message = "Workflow working directory" if message is None else (message + ", working directory")
            if description       != new_scheme.description:       message = "Workflow description" if message is None else (message + ", description")

            if not message is None:
                message += " changed by user"
                log.info(message)
                message_information(message, parent=self)

                self.current_document().setModified(True)

            if not os.path.isdir(new_scheme.working_directory): os.mkdir(new_scheme.working_directory)

            errors = []
            if is_remote: contents = urlopen(filename) # remote stream does not support seek operation
            else:         contents.seek(0)
            try:
                oasys_readwrite.scheme_load(new_scheme, contents, error_handler=errors.append)
                new_scheme.title       = new_title
                new_scheme.description = new_description
            except Exception:
                message_critical(
                     self.tr("Could not load an OASYS Workflow file"),
                     title=self.tr("Error"),
                     informative_text=self.tr("An unexpected error occurred "
                                              "while loading '%s'.") % filename,
                     exc_info=True,
                     parent=self)
                return None

            if errors:
                message_warning(
                    self.tr("Errors occurred while loading the workflow."),
                    title=self.tr("Problem"),
                    informative_text=self.tr(
                         "There were problems loading some "
                         "of the widgets/links in the "
                         "workflow."
                    ),
                    details="\n".join(map(repr, errors)),
                    parent=self
                )

            # now start the actual load with a valid working directory
            log.info("Changing current work dir to '%s'", new_scheme.working_directory)
            os.chdir(new_scheme.working_directory)

            return new_scheme

    def _set_new_scheme(self, new_scheme):
        dlg = ShowWaitDialog("Loading Workflow...", "Loading Workflow " + new_scheme.title, parent=self)
        dlg.show()

        raised_exception = None
        try:                           super().set_scheme(new_scheme, freeze_creation=True)
        except Exception as exception: raised_exception = exception

        dlg.hide()
        dlg.deleteLater()

        if not raised_exception is None: raise raised_exception

    def _open_scheme(self):
        """Open a new scheme. Return QDialog.Rejected if the user canceled
        the operation and QDialog.Accepted otherwise.

        """
        document = self.current_document()
        if document.isModifiedStrict():
            if self.ask_save_changes() == QDialog.Rejected:
                return QDialog.Rejected

        if self.last_scheme_directory is None:
            start_directory = QSettings().value("output/default-working-directory",
                                                QStandardPaths.standardLocations(QStandardPaths.StandardLocation.DocumentsLocation)[0], type=str)
        else:
            start_directory = self.last_scheme_directory

        filename = QFileDialog.getOpenFileName(
            self, self.tr("Open OASYS Workflow File"),
            start_directory, self.tr("OASYS Workflow (*.ows)"),
        )[0]

        if filename:
            return self._load_scheme(filename)
        else:
            return QDialog.Rejected

    def _open_remote_scheme(self):
        """Open a new scheme. Return QDialog.Rejected if the user canceled
        the operation and QDialog.Accepted otherwise.

        """
        document = self.current_document()
        if document.isModifiedStrict():
            if self.ask_save_changes() == QDialog.Rejected:
                return QDialog.Rejected

        dlg = QInputDialog(self)
        dlg.setInputMode(QInputDialog.TextInput)
        dlg.setWindowTitle(self.tr("Open Remote OASYS 2 Workflow File"))
        dlg.setLabelText("URL:")
        dlg.setTextValue(self.tr("http://"))
        dlg.resize(500, 50)
        ok = dlg.exec()
        url = dlg.textValue()

        if ok == 1 and url:
            return self._load_scheme(url)
        else:
            return QDialog.Rejected

    def _recent_scheme(self):
        # type: () -> int
        """
        Browse recent schemes.

        Return QDialog.Rejected if the user canceled the operation and
        QDialog.Accepted otherwise.
        """
        settings = QSettings()
        recent_items = QSettings_readArray(
            settings, "mainwindow/recent-items", {
                "title": (str, ""), "path": (str, "")
            }
        )  # type: List[Dict[str, str]]
        recent = [canvasmain.RecentItem(**item) for item in recent_items]
        recent = [item for item in recent if os.path.exists(item.path)]
        items = [canvasmain.previewmodel.PreviewItem(name=item.title, path=item.path)
                 for item in recent]

        dialog = canvasmain.previewdialog.PreviewDialog(self)
        model = canvasmain.previewmodel.PreviewModel(dialog, items=items)

        title = self.tr("Recent Workflows")
        dialog.setWindowTitle(title)
        template = ('<h3 style="font-size: 26px">\n'
                    #'<img height="26" src="canvas_icons:Recent.svg">\n'
                    '{0}\n'
                    '</h3>')
        dialog.setHeading(template.format(title))
        dialog.setModel(model)

        model.delayedScanUpdate()

        status = dialog.exec()

        index = dialog.currentIndex()

        dialog.deleteLater()
        model.deleteLater()

        if status == QDialog.Accepted:
            doc = self.current_document()
            if doc.isModifiedStrict():
                if self.ask_save_changes() == QDialog.Rejected:
                    return QDialog.Rejected

            return self._load_scheme(model.item(index).path())

        return status

    def _reload_last(self):
        document = self.current_document()
        if document.isModifiedStrict():
            if self.ask_save_changes() == QDialog.Rejected:
                return QDialog.Rejected

        settings = QSettings()
        recent = QSettings_readArray(settings, "mainwindow/recent-items", {"path": str})
        if recent:
            return self._load_scheme(recent[0]["path"])

        return QDialog.Accepted

    def _new_instance(self):
        run_command(["python", "-m", "oasys2.canvas"], raise_on_fail=False, wait_for_output=False)

    def _on_recent_scheme_action(self, action):
        document = self.current_document()
        if document.isModifiedStrict():
            if self.ask_save_changes() == QDialog.Rejected:
                return

        self._load_scheme(str(action.data()))

    def _load_scheme(self, filename):
        self.last_scheme_dir = os.path.dirname(filename)

        new_scheme = self._new_scheme_from(filename)

        if new_scheme is not None:
            self._set_new_scheme(new_scheme)

            scheme_doc_widget = self.current_document()
            scheme_doc_widget.setPath(filename)

            self.add_recent_scheme(new_scheme.title, filename)

            return QDialog.Accepted
        else:
            return QDialog.Rejected

    def welcome_dialog(self):
        """
        Show a modal welcome dialog for OASYS.

        Reimplemented from `CanvasMainWindow`.
        """

        dialog = welcomedialog.WelcomeDialog(self)

        if OasysConfig.Release == Releases.PRODUCTION:
            title = self.tr("Welcome to OASYS 2")
        else:
            title = self.tr(f"Welcome to OASYS 2: {OasysConfig.Release} Release")


        dialog.setWindowTitle(title)
        dialog.setModal(True)

        def new_scheme():
            if self._new_scheme() == QDialog.Accepted:
                dialog.accept()

        def open_scheme():
            if self._open_scheme() == QDialog.Accepted:
                dialog.accept()

        def open_scheme_remote():
            if self._open_remote_scheme() == QDialog.Accepted:
                dialog.accept()

        def open_recent():
            if self._recent_scheme() == QDialog.Accepted:
                dialog.accept()

        def get_started():
            import webbrowser
            webbrowser.open("https://github.com/oasys-kit/oasys_school_desy")

        def documentation():
            import webbrowser
            webbrowser.open("https://www.aps.anl.gov/Science/Scientific-Software/OASYS")

        new_action = \
            QAction(self.tr("New"), dialog,
                    toolTip=self.tr("Open a new workflow."),
                    triggered=new_scheme,
                    shortcut=QKeySequence.New,
                    icon=canvasmain.load_styled_svg_icon("New.svg")
                    )

        open_action = \
            QAction(self.tr("Open"), dialog,
                    objectName="welcome-action-open",
                    toolTip=self.tr("Open a workflow."),
                    triggered=open_scheme,
                    shortcut=QKeySequence.Open,
                    icon=canvasmain.load_styled_svg_icon("Open.svg")
                    )

        open_remote_action = \
            QAction(self.tr("Open Remote"), dialog,
                    objectName="welcome-action-open-remote",
                    toolTip=self.tr("Open a remote workflow."),
                    triggered=open_scheme_remote,
                    shortcut=QKeySequence("Ctrl+Shift+U"),
                    icon=canvasmain.load_styled_svg_icon("Documentation.svg")
                    )

        recent_action = \
            QAction(self.tr("Recent"), dialog,
                    objectName="welcome-recent-action",
                    toolTip=self.tr("Browse and open a recent workflow."),
                    triggered=open_recent,
                    shortcut=QKeySequence("Ctrl+Shift+R"),
                    icon=canvasmain.load_styled_svg_icon("Recent.svg")
                    )

        get_started_action = \
            QAction(self.tr("OASYS School"), self,
                    objectName="get-started-action",
                    toolTip=self.tr("OASYS School"),
                    triggered=get_started,
                    icon=canvasmain.load_styled_svg_icon("Tutorials.svg")
                    )

        icon = resource_path("../icons/Oasys.svg")

        documentation_action = \
            QAction(self.tr("OASYS Site"), self,
                    objectName="documentation-action",
                    toolTip=self.tr("View reference website."),
                    triggered=documentation,
                    icon=QIcon(icon)
                    )

        icon = resource_path("../icons/Install.svg")

        addons_action = \
            QAction(self.tr("Add-ons"), dialog,
                    objectName="welcome-addons-action",
                    toolTip=self.tr("Install add-ons"),
                    triggered=self.open_addons,
                    icon=QIcon(icon),
                    )

        # -------------------------------------------------------------
        # AUTOMATIC UPDATES
        # -------------------------------------------------------------

        if self.__internal_library_updatable or self.__internal_library_installable or self.__updatable:
            message = ""

            if self.__internal_library_updatable or self.__internal_library_installable:
                message += "OASYS needs to update/install its internal libraries"

            if self.__updatable:
                addons_action.setText("Update Now")
                addons_action.setToolTip("Update or install new add-ons")
                addons_action.setIcon(QIcon(resource_path("icons/Update.svg")))

                if self.__internal_library_updatable or self.__internal_library_installable:
                    message += " and "
                    one = "one"
                else:
                    one = "One"

                message += "{} add-on{} {} a newer version.".format(one if self.__updatable == 1 else self.__updatable,
                                                                    "s" if self.__updatable > 1 else "",
                                                                    "has" if self.__updatable == 1 else "have")

            message += "\n\nWould you like to update now (recommended)?"

            mbox = QMessageBox(dialog, icon=QMessageBox.Information, text=message, standardButtons=QMessageBox.Ok | QMessageBox.No)
            mbox.setWindowFlags(Qt.Sheet | Qt.MSWindowsFixedSizeDialogHint)
            # Window-modal (not setModal(True)/ApplicationModal): mbox is shown here via
            # show() while `dialog` itself is later driven by its own exec() call below.
            # Two ApplicationModal widgets both held open at once (mbox shown, then dialog
            # entering its own modal loop) deadlock Qt's modal widget stack - dialog.exec()
            # never returns and nothing repaints. WindowModal confines mbox's modality to
            # its parent `dialog` and is compatible with `dialog` separately going modal.
            mbox.setWindowModality(Qt.WindowModal)
            dialog.show()
            mbox.show()

            def do_update():
                is_app_to_be_closed = False
                if self.__internal_library_updatable or self.__internal_library_installable:
                    is_app_to_be_closed = self.open_internal_libraries(is_app_to_be_closed=not self.__updatable) > 0
                if self.__updatable:
                    self.open_addons(is_app_to_be_closed=is_app_to_be_closed)

            def do_nothing(): pass

            mbox.finished.connect(lambda r: do_update() if r == QMessageBox.Ok else do_nothing())

        # -------------------------------------------------------------

        bottom_row = [get_started_action, documentation_action, addons_action]

        self.new_action.triggered.connect(dialog.accept)
        top_row = [new_action, open_action, open_remote_action, recent_action]

        dialog.addRow(top_row, background="light-grass")
        dialog.addRow(bottom_row, background="light-orange")

        # Find and hide the welcome dialogs bottom bar. It contains the
        # Show at startup" check box and we ALWAYS want the Welcome Dialog
        # to show.
        bottombar = dialog.findChild(QWidget, name='bottom-bar')
        if bottombar is not None:
            bottombar.hide()

        status = dialog.exec()

        dialog.deleteLater()

        return status

    def scheme_properties_dialog(self, existing_scheme=False):
        """Return an empty `SchemeInfo` dialog instance.
        """
        dialog = OASYSSchemeInfoDialog(self, existing_scheme)

        dialog.setWindowTitle(self.tr("Workflow Info"))
        dialog.setFixedSize(725, 450)
        return dialog

    def show_scheme_properties(self):
        """Show current scheme properties.
        """
        current_doc = self.current_document()
        scheme = current_doc.scheme()
        dialog = self.scheme_properties_dialog(existing_scheme=True)
        dialog.setAutoCommit(False)
        dialog.setScheme(scheme)
        status = dialog.exec()

        if status == QDialog.Accepted:
            stack = current_doc.undoStack()
            scheme = current_doc.scheme()
            stack.beginMacro(self.tr("Change Info"))
            current_doc.setTitle(dialog.title())
            current_doc.setDescription(dialog.description())
            scheme.working_directory = dialog.workingDirectory()
            os.chdir(scheme.working_directory)

            stack.endMacro()

        return status

    def show_scheme_properties_for(self, scheme, window_title=None):
        """
        Reimplemented from `CanvasMainWindow.show_properties_for`

        Show scheme properties for `scheme` with `window_title (if None
        a default 'Scheme Info' title will be used.
        """
        dialog = self.scheme_properties_dialog(existing_scheme=False)
        if window_title is not None: dialog.setWindowTitle(window_title)
        dialog.setScheme(scheme)

        status = dialog.exec()

        if status == QDialog.Accepted:
            scheme.working_directory = widgetsscheme.check_working_directory(dialog.workingDirectory())
            os.chdir(scheme.working_directory)

        dialog.deleteLater()

        return status

    def open_canvas_settings(self):
        dlg = OASYSUserSettings(self)
        dlg.setWindowTitle(self.tr("Preferences"))
        if dlg.exec() == 0:
            self._CanvasMainWindow__update_from_settings()

    def set_menu_registry(self, menu_registry):
        self.menu_registry = menu_registry

        for menu_instance in self.menu_registry.menus():
            try:
                menu_instance.setCanvasMainWindow(self)

                custom_menu = QMenu(menu_instance.name, self)
                sub_menus = menu_instance.getSubMenuNamesList()

                is_open_container = False
                container_menu = None
                action_index = 0

                for index in range(0, len(sub_menus)):
                    if is_open_container:
                        if menu_instance.isSeparator(sub_menus[index]):
                            if container_menu is None: raise Exception("Container Menu has not been defined")

                            container_menu.addSeparator()
                        elif menu_instance.isOpenContainer(sub_menus[index]):
                            raise Exception("Container has already been opened: Open Container Operation is inconsistent")
                        elif menu_instance.isCloseContainer(sub_menus[index]):
                            is_open_container = False
                            container_menu = None
                        else:
                            if container_menu is None:
                                container_menu = QMenu(sub_menus[index], self)

                                custom_menu.addMenu(container_menu)
                            else:
                                action_index = action_index + 1
                                custom_action = \
                                    QAction(sub_menus[index], self,
                                            objectName=sub_menus[index].lower() + "-action",
                                            toolTip=self.tr(sub_menus[index]),
                                            )
                                custom_action.triggered.connect(getattr(menu_instance, 'executeAction_' + str(action_index)))
                                container_menu.addAction(custom_action)
                    else:
                        if menu_instance.isSeparator(sub_menus[index]):
                            custom_menu.addSeparator()
                        elif menu_instance.isOpenContainer(sub_menus[index]):
                            is_open_container = True
                        elif menu_instance.isCloseContainer(sub_menus[index]):
                            raise Exception("Container has not been opened: Close Container Operation is inconsistent")
                        else:
                            action_index = action_index + 1
                            custom_action = \
                                QAction(sub_menus[index], self,
                                        objectName=sub_menus[index].lower() + "-action",
                                        toolTip=self.tr(sub_menus[index]),
                                        )
                            custom_action.triggered.connect(getattr(menu_instance, 'executeAction_' + str(action_index)))
                            custom_menu.addAction(custom_action)

                self.menuBar().addMenu(custom_menu)

            except Exception as exception:
                print("Error in creating Customized Menu: " + str(menu_instance))
                print(str(exception.args[0]))
                continue

    def open_internal_libraries(self, is_app_to_be_closed=False):
        if not have_install_permissions():
            QMessageBox(QMessageBox.Warning,
                        "Add-ons: insufficient permissions",
                        "Insufficient permissions to install add-ons. Try starting OASYS "
                        "as a system administrator or install OASYS in user folders.",
                        parent=self).exec()
        dlg = InternalLibrariesManagerDialog(self, windowTitle=self.tr("Internal Libraries"))
        dlg.set_is_app_to_be_closed(is_app_to_be_closed)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        status = dlg.exec()

        return status

    def open_addons(self, is_app_to_be_closed=False):
        if not have_install_permissions():
            QMessageBox(QMessageBox.Warning,
                        "Add-ons: insufficient permissions",
                        "Insufficient permissions to install add-ons. Try starting OASYS "
                        "as a system administrator or install OASYS in user folders.",
                        parent=self).exec()
        dlg = AddonManagerDialog(self, windowTitle=self.tr("Add-ons"))
        dlg.set_is_app_to_be_closed(is_app_to_be_closed)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        status = dlg.exec()

        return status

    def closeSecondaryEvent(self, event):
        """Close the main window.
        """
        document = self.current_document()
        if document.isModifiedStrict():
            if self.ask_save_changes() == QDialog.Rejected:
                # Reject the event
                event.ignore()
                return

        old_scheme = document.scheme()

        # Set an empty scheme to clear the document
        document.setScheme(config.workflow_constructor(parent=self))

        QApplication.sendEvent(old_scheme, QEvent(QEvent.Close))

        old_scheme.deleteLater()

        config.save_config()

        geometry = self.saveGeometry()
        state = self.saveState(version=self.SETTINGS_VERSION)
        settings = QSettings()
        settings.beginGroup("mainwindow")
        settings.setValue("geometry", geometry)
        settings.setValue("state", state)
        settings.setValue("canvasdock/expanded",
                          self.dock_widget.expanded())
        settings.setValue("scheme-margins-enabled",
                          self.scheme_margins_enabled)

        settings.setValue("last-scheme-dir", self.last_scheme_directory)
        settings.setValue("widgettoolbox/state",
                          self.widgets_tool_box.saveState())

        settings.setValue("quick-help/visible",
                          self.canvas_tool_dock.quickHelpVisible())

        settings.endGroup()

        event.accept()

    def closeEvent(self, event):
        if self.is_main:
            super().closeEvent(event)
            if event.isAccepted():
                if self.__pypi_addons_f is not None:
                    self.__pypi_addons_f.cancel()
                self.__executor.shutdown(wait=True)
        else:
            self.closeSecondaryEvent(event)
            if event.isAccepted():
                if self.__pypi_addons_f is not None:
                    self.__pypi_addons_f.cancel()


