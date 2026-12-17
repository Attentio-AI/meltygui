"""Dear ImGui demo, Example: Documents: a tabbed document editor with a File menu, unsaved markers, renaming and a
save-before-closing dialog.

Ported from https://github.com/ocornut/imgui at 75cba17, imgui_demo.cpp (ExampleAppDocuments and
ShowExampleAppDocuments, whole), translated line by line from C++.
Copyright (c) 2014-2026 Omar Cornut. MIT licence: the text is in the LICENSE beside this file.
"""
import meltygui_imgui as imgui      # the original reaches it as ImGui::

TITLE = "Example: Documents"
SIZE = (680, 260)
STATE = {
    "open": ["Lettuce", "Eggplant", "Carrot"],  # documents open as tabs (by their first names)
    "dirty": ["Eggplant"],                      # documents with unsaved changes: a dot on their tab
    "closing": [],                              # documents queued to close: the Save? dialog for unsaved ones
    "renaming": "",                             # the document whose Rename popup is up
    "names": ["Lettuce", "Eggplant", "Carrot", "Tomato", "A Rather Long Title", "Some Document"],   # their titles
    "lettuce_color": [0.4, 0.8, 0.4],           # the Lettuce document's colour
    "show": True,                               # the window itself (its close button)
}

# ---- stand-ins
# The demo needs nothing from outside but C's pointer-to-bool and FLT_MIN.

FLT_MIN = 1.175494351e-38


class Ref:                      # bool* p_open
    def __init__(self, value):
        self.value = value

# ---- original

# -----------------------------------------------------------------------------
# [SECTION] Example App: Documents Handling / ShowExampleAppDocuments()
# -----------------------------------------------------------------------------

# Simplified structure to mimic a Document model
class MyDocument:
    def __init__(self, uid, name, open=True, color=(1.0, 1.0, 1.0, 1.0)):
        self.UID = uid                  # Unique ID (necessary as we can change title)
        self.Name = ("%s" % name)[:31]  # Document title
        self.Open = self.OpenPrev = open    # Set when open (we keep an array of all available documents to simplify demo code!)
        self.Dirty = False              # Set when the document has been modified
        self.Color = list(color)        # An arbitrary variable associated to the document

    def DoOpen(self):       self.Open = True
    def DoForceClose(self): self.Open = False; self.Dirty = False
    def DoSave(self):       self.Dirty = False


class ExampleAppDocuments:
    def __init__(self):
        self.Documents = []
        self.CloseQueue = []
        self.RenamingDoc = None
        self.RenamingStarted = False
        self.Documents.append(MyDocument(0, "Lettuce",             True,  (0.4, 0.8, 0.4, 1.0)))
        self.Documents.append(MyDocument(1, "Eggplant",            True,  (0.8, 0.5, 1.0, 1.0)))
        self.Documents.append(MyDocument(2, "Carrot",              True,  (1.0, 0.8, 0.5, 1.0)))
        self.Documents.append(MyDocument(3, "Tomato",              False, (1.0, 0.3, 0.4, 1.0)))
        self.Documents.append(MyDocument(4, "A Rather Long Title", False, (0.4, 0.8, 0.8, 1.0)))
        self.Documents.append(MyDocument(5, "Some Document",       False, (0.8, 0.8, 1.0, 1.0)))

    # As we allow to change document name, we append a never-changing document ID so tabs are stable
    def GetTabName(self, doc, out_buf, out_buf_size):
        out_buf[0] = ("%s###doc%d" % (doc.Name, doc.UID))[:out_buf_size - 1]

    # Display placeholder contents for the Document
    def DisplayDocContents(self, doc):
        imgui.push_id(str(id(doc)))
        imgui.text("Document \"%s\"" % doc.Name)
        imgui.push_style_color(imgui.COLOR_TEXT, *doc.Color)
        imgui.text_wrapped("Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.")
        imgui.pop_style_color()

        SetNextItemShortcut(ImGuiMod_Ctrl | ImGuiKey_R, ImGuiInputFlags_Tooltip)
        if imgui.button("Rename.."):
            self.RenamingDoc = doc
            self.RenamingStarted = True
        imgui.same_line()

        SetNextItemShortcut(ImGuiMod_Ctrl | ImGuiKey_M, ImGuiInputFlags_Tooltip)
        if imgui.button("Modify"):
            doc.Dirty = True

        imgui.same_line()
        SetNextItemShortcut(ImGuiMod_Ctrl | ImGuiKey_S, ImGuiInputFlags_Tooltip)
        if imgui.button("Save"):
            doc.DoSave()

        imgui.same_line()
        SetNextItemShortcut(ImGuiMod_Ctrl | ImGuiKey_W, ImGuiInputFlags_Tooltip)
        if imgui.button("Close"):
            self.CloseQueue.append(doc)
        _, doc.Color[0:3] = imgui.color_edit3("color", *doc.Color[0:3])  # Useful to test drag and drop and hold-dragged-to-open-tab behavior.
        imgui.pop_id()

    # Display context menu for the Document
    def DisplayDocContextMenu(self, doc):
        if not imgui.begin_popup_context_item():
            return

        buf = "Save %s" % doc.Name
        if imgui.menu_item(buf, "Ctrl+S", False, doc.Open)[0]:
            doc.DoSave()
        if imgui.menu_item("Rename...", "Ctrl+R", False, doc.Open)[0]:
            self.RenamingDoc = doc
        if imgui.menu_item("Close", "Ctrl+W", False, doc.Open)[0]:
            self.CloseQueue.append(doc)
        imgui.end_popup()

    # [Optional] Notify the system of Tabs/Windows closure that happened outside the regular tab interface.
    # If a tab has been closed programmatically (aka closed from another source such as the Checkbox() in the demo,
    # as opposed to clicking on the regular tab closing button) and stops being submitted, it will take a frame for
    # the tab bar to notice its absence. During this frame there will be a gap in the tab bar, and if the tab that has
    # disappeared was the selected one, the tab bar will report no selected tab during the frame. This will effectively
    # give the impression of a flicker for one frame.
    # We call SetTabItemClosed() to manually notify the Tab Bar or Docking system of removed tabs to avoid this glitch.
    # Note that this is completely optional, and only affects tab bars with the ImGuiTabBarFlags_Reorderable flag.
    def NotifyOfDocumentsClosedElsewhere(self):
        for doc in self.Documents:
            if not doc.Open and doc.OpenPrev:
                imgui.set_tab_item_closed(doc.Name)
            doc.OpenPrev = doc.Open


app = ExampleAppDocuments()     # static ExampleAppDocuments app;

# Options
opt_reorderable = True          # static bool opt_reorderable
opt_fitting_flags = imgui.TAB_BAR_FITTING_POLICY_DEFAULT    # static ImGuiTabBarFlags opt_fitting_flags


def ShowExampleAppDocuments(p_open):
    window_contents_visible, p_open.value = imgui.begin("Example: Documents", p_open.value, imgui.WINDOW_MENU_BAR)
    if not window_contents_visible:
        imgui.end()
        return

    # Menu
    if imgui.begin_menu_bar():
        if imgui.begin_menu("File"):
            open_count = 0
            for doc in app.Documents:
                open_count += 1 if doc.Open else 0

            if imgui.begin_menu("Open", open_count < len(app.Documents)):
                for doc in app.Documents:
                    if not doc.Open and imgui.menu_item(doc.Name)[0]:
                        doc.DoOpen()
                imgui.end_menu()
            if imgui.menu_item("Close All Documents", None, False, open_count > 0)[0]:
                for doc in app.Documents:
                    app.CloseQueue.append(doc)
            if imgui.menu_item("Exit")[0] and p_open:
                p_open.value = False
            imgui.end_menu()
        imgui.end_menu_bar()

    # [Debug] List documents with one checkbox for each
    for doc_n in range(len(app.Documents)):
        doc = app.Documents[doc_n]
        if doc_n > 0:
            imgui.same_line()
        imgui.push_id(str(id(doc)))
        changed, doc.Open = imgui.checkbox(doc.Name, doc.Open)
        if changed:
            if not doc.Open:
                doc.DoForceClose()
        imgui.pop_id()

    imgui.separator()

    # About the ImGuiWindowFlags_UnsavedDocument / ImGuiTabItemFlags_UnsavedDocument flags.
    # They have multiple effects:
    # - Display a dot next to the title.
    # - Tab is selected when clicking the X close button.
    # - Closure is not assumed (will wait for user to stop submitting the tab).
    #   Otherwise closure is assumed when pressing the X, so if you keep submitting the tab may reappear at end of tab bar.
    #   We need to assume closure by default otherwise waiting for "lack of submission" on the next frame would leave an empty
    #   hole for one-frame, both in the tab-bar and in tab-contents when closing a tab/window.
    #   The rarely used SetTabItemClosed() function is a way to notify of programmatic closure to avoid the one-frame hole.

    # Submit Tab Bar and Tabs
    tab_bar_flags = (opt_fitting_flags) | (imgui.TAB_BAR_REORDERABLE if opt_reorderable else 0)
    tab_bar_flags |= ImGuiTabBarFlags_DrawSelectedOverline
    if imgui.begin_tab_bar("##tabs", tab_bar_flags):
        if opt_reorderable:
            app.NotifyOfDocumentsClosedElsewhere()

        # [DEBUG] Stress tests
        # if ((ImGui::GetFrameCount() % 30) == 0) docs[1].Open ^= 1;            // [DEBUG] Automatically show/hide a tab. Test various interactions e.g. dragging with this on.
        # if (ImGui::GetIO().KeyCtrl) ImGui::SetTabItemSelected(docs[1].Name);  // [DEBUG] Test SetTabItemSelected(), probably not very useful as-is anyway..

        # Submit Tabs
        for doc in app.Documents:
            if not doc.Open:
                continue

            # As we allow to change document name, we append a never-changing document id so tabs are stable
            doc_name_buf = [""]
            app.GetTabName(doc, doc_name_buf, 64)
            tab_flags = (imgui.TAB_ITEM_UNSAVED_DOCUMENT if doc.Dirty else 0)
            tab = imgui.begin_tab_item(doc_name_buf[0], doc.Open, tab_flags)
            visible, doc.Open = tab.selected, tab.opened

            # Cancel attempt to close when unsaved add to save queue so we can display a popup.
            if not doc.Open and doc.Dirty:
                doc.Open = True
                app.CloseQueue.append(doc)

            app.DisplayDocContextMenu(doc)
            if visible:
                app.DisplayDocContents(doc)
                imgui.end_tab_item()

        imgui.end_tab_bar()

    # Display renaming UI
    if app.RenamingDoc is not None:
        if app.RenamingStarted:
            imgui.open_popup("Rename")
        if imgui.begin_popup("Rename"):
            imgui.set_next_item_width(imgui.get_font_size() * 30)
            changed, app.RenamingDoc.Name = imgui.input_text("###Name", app.RenamingDoc.Name, 32, imgui.INPUT_TEXT_ENTER_RETURNS_TRUE)
            if changed:
                imgui.close_current_popup()
                app.RenamingDoc = None
            if app.RenamingStarted:
                imgui.set_keyboard_focus_here(-1)
            imgui.end_popup()
        else:
            app.RenamingDoc = None
        app.RenamingStarted = False

    # Display closing confirmation UI
    if app.CloseQueue:
        close_queue_unsaved_documents = 0
        for n in range(len(app.CloseQueue)):
            if app.CloseQueue[n].Dirty:
                close_queue_unsaved_documents += 1

        if close_queue_unsaved_documents == 0:
            # Close documents when all are unsaved
            for n in range(len(app.CloseQueue)):
                app.CloseQueue[n].DoForceClose()
            app.CloseQueue.clear()
        else:
            if not imgui.is_popup_open("Save?"):
                imgui.open_popup("Save?")
            if imgui.begin_popup_modal("Save?", None, imgui.WINDOW_ALWAYS_AUTO_RESIZE).opened:
                imgui.text("Save change to the following items?")
                item_height = imgui.get_text_line_height_with_spacing()
                if imgui.begin_child("frame", -FLT_MIN, 6.25 * item_height, True):
                    for doc in app.CloseQueue:
                        if doc.Dirty:
                            imgui.text("%s" % doc.Name)
                imgui.end_child()

                button_size = (imgui.get_font_size() * 7.0, 0.0)
                if imgui.button("Yes", *button_size):
                    for doc in app.CloseQueue:
                        if doc.Dirty:
                            doc.DoSave()
                        doc.DoForceClose()
                    app.CloseQueue.clear()
                    imgui.close_current_popup()
                imgui.same_line()
                if imgui.button("No", *button_size):
                    for doc in app.CloseQueue:
                        doc.DoForceClose()
                    app.CloseQueue.clear()
                    imgui.close_current_popup()
                imgui.same_line()
                if imgui.button("Cancel", *button_size):
                    app.CloseQueue.clear()
                    imgui.close_current_popup()
                imgui.end_popup()

    imgui.end()

# ---- bridge

# Dear ImGui 1.91+ keyboard shortcuts, which this binding (1.82) has not got: the calls stay, and do nothing.
ImGuiMod_Ctrl = 1 << 12
ImGuiKey_R, ImGuiKey_M, ImGuiKey_S, ImGuiKey_W = 0x52, 0x4D, 0x53, 0x57
ImGuiInputFlags_Tooltip = 1 << 18
ImGuiTabBarFlags_DrawSelectedOverline = 0       # 1.91+: the line above the selected tab


def SetNextItemShortcut(key_chord, flags=0):
    pass


KEYS = ["Lettuce", "Eggplant", "Carrot", "Tomato", "A Rather Long Title", "Some Document"]
show_app_documents = Ref(True)
applied = {}


def _names(key):
    value = STATE[key]
    return [v for v in value if v in KEYS] if isinstance(value, (list, tuple)) else []


def draw():
    names = STATE["names"] if isinstance(STATE["names"], (list, tuple)) else []
    opened, dirty, closing = _names("open"), _names("dirty"), _names("closing")
    for n, doc in enumerate(app.Documents):
        doc.Name = (str(names[n]) if n < len(names) and str(names[n]) else KEYS[n])[:31]
        doc.Open = KEYS[n] in opened
        doc.Dirty = KEYS[n] in dirty
    color = STATE["lettuce_color"]
    if isinstance(color, (list, tuple)) and len(color) >= 3:
        app.Documents[0].Color[0:3] = [max(0.0, min(1.0, float(c))) for c in color[:3]]
    app.CloseQueue = [app.Documents[KEYS.index(k)] for k in closing]
    renaming = STATE["renaming"] if STATE["renaming"] in KEYS else ""
    app.RenamingDoc = app.Documents[KEYS.index(renaming)] if renaming else None
    app.RenamingStarted = bool(renaming) and applied.get("renaming") != renaming
    applied["renaming"] = renaming
    show_app_documents.value = bool(STATE["show"])

    before = ([d.Open for d in app.Documents], [d.Dirty for d in app.Documents], [d.Name for d in app.Documents],
              list(app.Documents[0].Color), list(app.CloseQueue), app.RenamingDoc, show_app_documents.value)
    if show_app_documents.value:
        imgui.set_next_window_position(0, 0, imgui.ALWAYS)
        imgui.set_next_window_size(SIZE[0], SIZE[1], imgui.ALWAYS)
        ShowExampleAppDocuments(show_app_documents)

    # copy back only what the frame changed
    if [d.Open for d in app.Documents] != before[0]:
        STATE["open"] = [KEYS[n] for n, d in enumerate(app.Documents) if d.Open]
    if [d.Dirty for d in app.Documents] != before[1]:
        STATE["dirty"] = [KEYS[n] for n, d in enumerate(app.Documents) if d.Dirty]
    if [d.Name for d in app.Documents] != before[2]:
        STATE["names"] = [d.Name for d in app.Documents]
    if list(app.Documents[0].Color) != before[3]:
        STATE["lettuce_color"] = list(app.Documents[0].Color[0:3])
    if list(app.CloseQueue) != before[4]:
        STATE["closing"] = [KEYS[d.UID] for d in app.CloseQueue]
    if app.RenamingDoc is not before[5]:
        STATE["renaming"] = KEYS[app.RenamingDoc.UID] if app.RenamingDoc else ""
    if show_app_documents.value != before[6]:
        STATE["show"] = show_app_documents.value
