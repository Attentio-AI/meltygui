"""Asymptote manual page, section 6.12 Arrays: heading, paragraphs, code lines and a list of members."""
import meltygui_imgui as imgui

TITLE = "Arrays"
SIZE = (1094, 798)

# Spacing of the page, in pixels. The outer window pads 8; PAGE_INSET adds the 2 that make the margin 10.
PAGE_INSET = 2
HEADING_EXTRA = 22      # extra space under the heading, on top of STATE["gap"]
CODE_EXTRA = 13         # extra space under a code line

PARAGRAPHS = {
    "arrays": "Appending [] to a built-in or user-defined type yields an array. The array element i of an array A can be "
              "accessed as A[i]. By default, attempts to access or assign to an array element using a negative index "
              "generates an error. Reading an array element with an index beyond the length of the array also generates "
              "an error; however, assignment to an element beyond the length of the array causes the array to be resized "
              "to accommodate the new element. One can also index an array A with an integer array B: the array A[B] is "
              "formed by indexing array A with successive elements of array B. A convenient Java-style shorthand exists "
              "for iterating over all elements of an array; see array iteration.",
    "assign": "Array assignment in Asymptote does a shallow copy: only the pointer is copied (if one copy if modified, "
              "the other will be too). The copy function listed below provides a deep copy of an array.",
    "length": "The member A.length evaluates to the length of the array. Setting A.cyclic=true signifies that array indices "
              "should be reduced modulo the current array length. Reading from or writing to a nonempty cyclic array never "
              "leads to out-of-bounds errors or array resizing.",
    "keys": "The member A.keys evaluates to an array of integers containing the indices of initialized entries in the "
            "array in ascending order. Hence, for an array of length n with all entries initialized, A.keys evaluates to "
            "{0,1,...,n-1}. A new keys array is produced each time A.keys is evaluated.",
    "functions": "The functions A.push and A.append",
}

STATE = {
    "gap": 5.0,         # ITEM_SPACING y: the pitch of one line, 13 px of text plus this
    "para_gap": 16.0,   # extra space after a paragraph, a code line or the list
    "indent": 40.0,     # STYLE_INDENT_SPACING of the members list
    "members": [
        "int length,", "bool cyclic,", "int[] keys,", "T push(T x),", "void append(T[] a),", "T pop(),",
        "void insert(int i ... T[] x),", "void delete(int i, int j=i),", "void delete(), and",
        "bool initialized(int n).",
    ],
}


def block(text, extra=0.0, wrapped=False):
    """One item, with the space under it: the line pitch plus `extra`."""
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0.0, STATE["gap"] + extra))
    if wrapped:
        imgui.text_wrapped(text)
    else:
        imgui.text(text)
    imgui.pop_style_var()


def paragraph(text, extra):
    """Wrapped text stacks its lines at the font height: add the line gap for each line beyond the first."""
    lines = round(imgui.calc_text_size(text, False, imgui.get_content_region_available().x).y / imgui.get_text_line_height())
    block(text, extra + (lines - 1) * STATE["gap"], True)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAGE_INSET, PAGE_INSET))
    with imgui.begin_child("page", 0, 0, False):
        block("6.12 Arrays", HEADING_EXTRA)
        paragraph(PARAGRAPHS["arrays"], STATE["para_gap"])
        block("The declaration", STATE["para_gap"])
        block("real[] A;", CODE_EXTRA)
        block("initializes A to be an empty (zero-length) array. Empty arrays should be distinguished from null arrays. "
              "If we say", CODE_EXTRA)
        block("real[] A=null;", CODE_EXTRA)
        block("then A cannot be dereferenced at all (null arrays have no length and cannot be read from or assigned to).",
              STATE["para_gap"])
        block("Arrays can be explicitly initialized like this:", STATE["para_gap"])
        block("real[] A={0,1,2};", CODE_EXTRA)
        paragraph(PARAGRAPHS["assign"], STATE["para_gap"])
        block("Every array A of type T[] has the virtual members", STATE["para_gap"])
        imgui.push_style_var(imgui.STYLE_INDENT_SPACING, STATE["indent"])
        imgui.indent()
        last = len(STATE["members"]) - 1
        for i, member in enumerate(STATE["members"]):
            block(member, STATE["para_gap"] if i == last else 0.0)
        imgui.unindent()
        imgui.pop_style_var()
        paragraph(PARAGRAPHS["length"], STATE["para_gap"])
        paragraph(PARAGRAPHS["keys"], STATE["para_gap"])
        paragraph(PARAGRAPHS["functions"], STATE["para_gap"])
    imgui.pop_style_var()
