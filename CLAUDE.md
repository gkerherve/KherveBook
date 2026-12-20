# KherveBook — notes for Claude

KherveBook is a Jupyter-inspired computational notebook built on
PyQt5 + matplotlib. One document mixes runnable Python code cells,
Markdown text cells and LaTeX equation cells — like Jupyter, but a
native desktop app in the Kherve family (KherveFitting, KherveSheet,
KhervePDF, KherveDOC, KhervePlot, KherveDraw).

## Build / run

- Python 3.12 / 3.13 with PyQt5 + matplotlib + numpy.
- Run via `python KherveBook.py` or `python -m khervebook`.
- **Full LaTeX** in latex cells needs the `tectonic` binary (PATH or
  ~/bin) + PyMuPDF; without them, documents fall back to a
  lightweight text renderer (`latextext.py`) and equations to
  matplotlib mathtext. Compile = `latexcompile.py` (background
  QThread; workers held in a module set, never parented to a cell).
- Crash log: `%TEMP%/khervebook_crash.log`.
- **Packaging** (Windows): PyInstaller **one-folder** build via
  `packaging/KherveBook.spec` → `pyinstaller packaging/KherveBook.spec
  --noconfirm`, producing `dist/KherveBook/KherveBook.exe` beside its
  runtime folder. The exe icon is `packaging/khervebook.ico`. Then `python packaging/build_installer.py` wraps
  that folder into two `dist/` artifacts: a per-user NSIS installer
  `KherveBook-Setup-<ver>.exe` (needs `makensis`; from
  `packaging/installer.nsi`) and a copy-and-run `KherveBook-<ver>-
  portable.zip`. `dist/`, `build/` are gitignored.
- **App icon** (Kherve family style, like kSheet / kSlide / kCAD: a
  steel-grey solid — an open notebook with blue code line, bar chart
  and bookmark — on kBook's slate-grey tile, "kBook" in bold white):
  `khervebook/app_icon.png`, drawn from a real Manifold solid by
  `packaging/draw_icon.py` (needs manifold3d — KherveCAD's .venv has
  it). `python packaging/make_icon.py` then writes `khervebook.ico`,
  `khervebook.icns` and `packaging/icons/khervebook_<16…1024>.png`
  from it. `icons.app_icon()` (window, Dock / taskbar via
  `app.setWindowIcon`, About box) scales the same picture; the old
  vector wordmark (`_paint_kbook_vector`) is only the fallback.
- **Mac launcher**: `packaging/make_mac_launcher.sh` builds `kBook.app`
  (this checkout's source + `.venv`, `python -m khervebook --recent`,
  log in `~/Library/Logs/KherveBook.log`) into `~/Applications` and the
  Desktop `APPS` folder beside kSheet / kSlide / kTeX. `--recent` opens
  the newest existing file of the Open Recent list (`app.startup_file`);
  a `.kbook` path argument wins over it.
- **Version string** is derived at runtime in `_version.py` from
  `git rev-list --count HEAD` and `git rev-parse --short HEAD`,
  cached with `lru_cache`. Falls back to `_FALLBACK = "0.1.0"`
  outside a git checkout. Title bar reads `KherveBook v0.1.N+sha`.
  The version bumps automatically on every commit — never edit a
  version constant by hand.

## File size policy

Every module in `khervebook/` should stay near **1500 lines**. If a
change would push a file meaningfully past that, split the new code
into a new module and import.

## Project layout

- `KherveBook.py` — entry script.
- `khervebook/` — package; `python -m khervebook` is the alternative entry.
  - `__init__.py`    — `APP_NAME`, version import.
  - `__main__.py`    — module entry point.
  - `_version.py`    — git-based version string.
  - `app.py`         — `main()`, crash log, Fusion style + theme.
                       Installs a `sys.excepthook`: PyQt5 calls `qFatal()`
                       (abort) when an exception escapes a slot, which
                       kills the app with *nothing* in the crash log —
                       faulthandler only records native faults. The hook
                       takes precedence, so the traceback is logged and
                       shown and the notebook survives.
  - `style.py`       — QSS theme: flat light, white cell cards, blue
                       selected-cell bar (KherveFitting-Qt family look).
  - `icons.py`       — qtawesome MDI icon wrapper (32px toolbar icons,
                       same size as KherveSheet).
  - `mainwindow.py`  — `MainWindow` shell: menus, Jupyter-style toolbar,
                       cell-type combo, .kbook I/O.
  - `celltoolbar.py` — second toolbar row that swaps with the focused
                       cell type (markdown/note/code/latex/sheet/svg/file
                       tools). The Note cell's full rich-text + pen toolbar
                       lives here (not in the cell), driving the focused
                       NoteCell's methods.
  - `filedialog.py`  — the app's only file pickers. Windows' native
                       dialog runs every installed shell extension inside
                       our process, so a OneDrive/MEGAsync folder can kill
                       KherveBook mid-dialog with COM `RPC_E_WRONG_THREAD`
                       (0x8001010e); on Windows these use Qt's own dialog
                       instead. `files/native_dialogs` in QSettings brings
                       the native one back. **Never call
                       `QFileDialog.get*` directly** — a test enforces it.
  - `explorer.py`    — dockable file tree (Ctrl+B) rooted at a chosen
                       folder; drag source for cell drops.
  - `ai_providers.py`— AI provider registry (Claude/ChatGPT/Mistral/
                       Ollama/Local) + urllib chat calls.
  - `ai_chat.py`     — AI Assistant dock (bottom-left): chat, settings,
                       fenced-block replies. The system prompt feeds the
                       model the full content of every cell (svg bodies
                       hidden); replies add new cells or replace an
                       existing one (```python cell=N) — any type except
                       svg — applied as one undoable macro.
  - `ai_memory.py`   — the chat's conversation memory: a ~400k-character
                       window (`ai/memory_chars`, ≈100k tokens) trimmed
                       newest-first, and JSON persistence under the
                       user's app-data folder so a conversation survives
                       a restart. Unbounded history is not "more memory"
                       — the provider eventually refuses the request —
                       and old base64 screenshots are dropped before any
                       text, since one outweighs the whole discussion.
  - `examples.py`    — Examples menu registry (name, category, builder),
                       like KherveSheet's.
  - `sheet_examples.py` — ~50 spreadsheet examples ported from
                       KherveSheet, each restyled as markdown + a live
                       sheet cell (+ a chart where numeric); Excel
                       formulas translated to Python by `_xl2py`.
                       Merged into `examples.py`'s `EXAMPLES`.
  - `importers.py`   — .ksheet (HDF5), .kdocz/.kdoc.json, .ktex,
                       .xlsx/.xlsm and image/PDF importers. Excel
                       workbooks (openpyxl) become one multi-sheet sheet
                       cell — values as-is, formulas as their cached
                       value or a Python translation. PNG/JPG and each
                       PDF page become a self-contained SVG cell (bytes
                       embedded base64), fit-to-width and travel in .kbook.
  - `knote.py`       — KherveNote `.knote` import (zip: `note.json` +
                       `assets/`; KherveNote is PySide6, read directly):
                       title cell, a Markdown cell per section (marks →
                       **/*/<u>, key points / questions as quotes, nested
                       numbered lists), an SVG cell per picture, one File
                       cell for attached documents, and the Speech as a
                       collapsed "What was said" cell stamped with the time
                       of day (`meta.started` + `t`). Drop or File ▸
                       Import KherveNote; imported items may carry
                       `title`/`collapsed`.
  - `ipynb.py`       — Jupyter/Colab .ipynb import & export (lossless
                       round-trip via cell metadata).
  - `notebook.py`    — `NotebookWidget`: scrollable cell column, shared
                       kernel, cell clipboard/convert, context menu,
                       JSON (de)serialisation.
  - `cells.py`       — `CellWidget` base (gutter run button) +
                       `CodeCell` (line-number gutter), `MarkdownCell`,
                       `LatexCell`; the editor has a find bar (Ctrl+F)
                       and, for prose cells, a right-click Synonyms menu;
                       code cells add a right-click Highlight Theme menu.
                       `CellWidget.focus_editor()` focuses a cell's primary
                       editor (note/file override it — their editor isn't
                       the base plain-text one).
  - `notecell.py`    — `NoteCell`: a WYSIWYG "Word"-style rich-text page
                       (a QTextEdit you format live — bold/italic/headings/
                       lists/colour/font, tools in the CellToolBar) with a
                       transparent **pen/ink overlay** for freehand
                       annotation. `source` is JSON
                       `{"kbook_note":1,"html":…,"ink":{ref_w,strokes}}` so
                       text + ink round-trip together.
  - `filepreview.py` — best-effort previews for structured attachment
                       formats shown in a File cell: `.xlsx` (openpyxl),
                       `.ksheet` (HDF5 workbook) and `.kfit` (KherveFitting
                       HDF5 + zlib-JSON). `describe()` returns
                       `{"header","parts":[{"name","text"}]}` — one part per
                       sheet / core level — so the cell offers a selector to
                       read each. The kfit core-level list comes from the
                       project JSON (authoritative; the HDF5 `core_levels`
                       group may hold only the shown one). Optional-
                       dependency-safe; returns None to fall back to the
                       "binary, kept as-is" note.
  - `filecell.py`    — `FileCell`: holds **one or more** attached files
                       (each an `_Attachment`), showing a preview per file
                       (text snippet / image thumbnail / structured-format
                       summary via `filepreview`; other binaries kept but
                       not previewed). **Attachments are real files beside
                       the notebook, not bytes inside it**: saving writes
                       each one into the sidecar `<stem>_files/` folder
                       (so the per-document Git repo versions them) and
                       the `.kbook` keeps only a relative path. Base64 in
                       the JSON is the fallback only while the notebook
                       has no path yet (never saved, or a copied cell);
                       old embedded documents still load and move out on
                       the next save. Code cells reach an attachment by
                       name via the kernel helper `kf("data.csv")`,
                       returning an absolute path (a not-yet-saved file is
                       extracted to a temp file on demand); `kf()` with no
                       arg returns the notebook's folder.
                       `NotebookWidget.set_document_path`/`prepare_save`
                       plumb the folder in; `materialize()` externalises
                       the attachments on save, passing a shared `claimed`
                       set so two cells holding a same-named file don't
                       overwrite each other (`data.csv`, `data-2.csv`).
  - `kfitcell.py`    — `KFitCell`: holds one KherveFitting `.kfit` and shows
                       it as a **Plot** (KherveFitting's own look: black
                       scatter, grey dashed background, shaded peaks,
                       blue envelope, green residuals lifted above the
                       data) or a **Data** table, switched by tabs, with a
                       drop-down over the project's sheets and an "Open in
                       KherveFitting" button (AppBridge, reload on save).
                       Storage is the File cell's (`_Attachment`): the
                       project is written to the sidecar folder on save.
                       **Refresh** re-reads the file from where it was
                       loaded (`origin` is persisted), for a re-fit done
                       elsewhere. Only `.kfit` drops are accepted — the
                       base cell would otherwise let the notebook convert
                       this cell away and lose the project. `project()`
                       exposes the parsed `KFitProject` to `kfit()` and
                       the AI summary.
  - `ktexcell.py`    — `KTexCell` ("ktex"): a KherveTeX document shown as
                       its typeset pages (grey desk, drop-shadowed pages,
                       Page n / N navigation, title bar with the document
                       title). Holds one `.ktexz` (or `.tex`) stored like a
                       File attachment — straight into `<stem>_files/` when
                       the notebook has a path, a private temp copy (and
                       base64 in the JSON) until then. Pages come from
                       KherveTeX's cached `<stem>.pdf` when it is current,
                       else tectonic compiles `<stem>.tex` (or a LaTeX
                       translation of the model), on a QThread held in a
                       module set. "Edit in KherveTeX" launches it detached
                       on the file; a QFileSystemWatcher on the document,
                       its .tex/.pdf and folder (re-armed after every event,
                       since editors save by replacing) refreshes the pages.
                       `.ktexz` drops land here (not as a latex cell).
  - `slidecell.py`   — `SlideCell` ("slide"): a KherveSlide `.kslide` deck
                       shown as its slides — a `KTexCell` subclass that only
                       swaps the class hooks (APP, accepts, title,
                       `pdf_source`/`pdf_for`, `app_command`). KherveSlide
                       (PySide6, never imported) writes `<stem>.tex`
                       (Beamer) beside the deck on every save; slides come
                       from a current `<stem>.pdf`, else tectonic on that
                       .tex; with neither, the cell asks for one save in
                       KherveSlide. KTexCell keeps its KherveTeX names
                       (`edit_in_khervetex`) as aliases of the generic ones.
  - `cadcell.py`     — `CadCell` ("cad"): a KherveCAD `.kcad` design shown
                       as OpenSCAD stills (isometric / front / top, paged as
                       "View n / 3") — another `KTexCell` subclass. KherveCAD
                       is PyQt5, so its `document`/`model`/`engine` are
                       imported (`siblings.import_package`) to rebuild the
                       .scad **on the UI thread** (its model is a QObject);
                       only OpenSCAD runs in the worker (`pages_job` returns
                       that callable). KherveCAD ignores a file argument, so
                       "Open in KherveCAD" says to use File ▸ Open there.
  - `ktexdoc.py`     — the Qt-free half: minimal `.ktexz` writer (kdocz zip:
                       manifest.json + document.json with KherveTeX's
                       default meta), `title_of`, `pdf_source`, tectonic
                       `compile_tex`, PyMuPDF `render_pages`, and
                       `find_khervetex` (QSettings `apps/khervetex` from
                       "Locate KherveTeX…" → /Applications or
                       ~/Applications KherveTeX.app → %ProgramFiles% /
                       %LOCALAPPDATA%\Programs KherveTeX.exe → a source
                       checkout's kherveDOC.py with its .venv python, else
                       any Python with PySide6). **Never import
                       `khervedoc`**: KherveTeX is PySide6, which cannot
                       share a process with PyQt5.
  - `molcell.py`     — `MolCell` ("mol"): KherveMol's own `Viewer3D` and
                       `Editor2D` embedded (3D / 2D toggle; the viewer's
                       building rows hidden behind a Tools button), a
                       name / SMILES / formula entry (`entries.build`,
                       `compounds.by_formula`), and "Open in KherveMol"
                       (AppBridge on a `.kmol`, reload on save). The
                       molecule lives **inside** the .kbook as KherveMol's
                       `.kmol` JSON. Without KherveMol the cell says so and
                       keeps the stored JSON verbatim.
  - `samples.py`     — the notebook's **sample register** (ported in
                       spirit from kELN in KherveOS): `Sample` (id `S-0001`
                       = prefix + zero-padded counter, never reused; name,
                       composition, batch, location, made, status in use/
                       consumed/discarded, `parents` for lineage, notes) and
                       `SampleRegistry` (ancestors/descendants/roots, cycle
                       guard, `usage(cells)` = cells whose text names the
                       ID, `link_mentions` = `@S-0001` → `ksample:` link in
                       Markdown, skipping code). Qt-free.
  - `samplecell.py`  — `SamplesCell` ("samples", Cell ▸ Add Samples Cell,
                       Ctrl+Shift+K): the register **as a cell** — a table
                       (ID, name, composition, batch, location, made,
                       status via a combo delegate, made from, notes, and a
                       computed "Used in"). `NotebookWidget.samples` is the
                       union of all Samples cells (first ID wins; new IDs
                       continue from the notebook's highest), so @mentions,
                       `ksample()` and IDs in Lab tables resolve across
                       them. Usage ignores Samples cells' own JSON. Edits
                       emit `source_edited` (undo). A top-level `"samples"`
                       object in a .kbook / .ipynb metadata (the first,
                       panel-based form) loads as a Samples cell at the top.
  - `calmodel.py`    — the Qt-free calendar: views (`month` = six weeks
                       from the week holding the 1st, `week`, `5day`,
                       `3day` — the short ones run from the shown date),
                       `days_for`/`step`/`title_for`, entry normalising
                       and sorting (all-day first, then by time),
                       `to_markdown` agenda (ipynb export) and
                       `summary_text` (AI).
  - `calcell.py`     — `CalendarCell` ("calendar", Cell ▸ Add Calendar
                       Cell, Ctrl+Shift+Y): a day box per date listing its
                       entries as coloured chips (`_ChipDelegate`);
                       double-click a day to add, an entry to edit/delete
                       (`_EntryDialog`), drag an entry to another day to
                       move it. Entry edits emit `source_edited` (undo);
                       paging / view changes are saved but are not undo
                       steps (`_last` is reset without a signal).
  - `labcell.py`     — `LabCell` ("lab"): a structured lab record after
                       kELN's blocks — **measurements** (table, mean ± sd
                       per all-numeric column, spreadsheet paste),
                       **protocol steps** (ticking stamps `lab_user()` +
                       time), **instrument run** (recent instruments in
                       QSettings), **reaction** (MW from formula shown grey
                       and not stored, mmol from mass / volume×density,
                       equivalents vs the limiting reactant, yield) and
                       **safety** (GHS, PPE, risk). Table edits have no
                       editor undo, so the cell emits `source_edited` and
                       the notebook pushes a `SourceEditCmd`. Code reads it
                       with `klab()` / `klab(2)` / `klab("title")`.
  - `labmath.py`     — the Qt-free half: kinds, `normalise`, defaults,
                       `molar_mass`, `stats`, `reaction_compute`,
                       `to_markdown` (used by .ipynb export and the AI).
  - `templates.py`   — File ▸ New from Template: built-in lab notebooks
                       (XPS session, TGA, XRD, calibration log, synthesis,
                       solution prep, thin film, maintenance, risk
                       assessment, literature note) as cell lists of
                       headings + Lab records + `klab()` code, dated today;
                       plus "Save as Template…" into the per-user
                       AppData `templates/` folder ("My Templates"),
                       sample register dropped.
  - `refs.py`        — Qt-free references: entries in **KherveRef's own
                       shape** (`key`, `type`, `authors` [{family,given}],
                       `date`, `journal`, `doi`…), two styles (numbered
                       ACS-like, author–year APA-like), BibTeX parse/write,
                       DOI lookup (doi.org CSL-JSON → Crossref, urllib on a
                       caller's thread), KherveRef library reading
                       (`<lib>/.kherveref/references/*.json`, list from
                       `<AppData>/KherveRef/libraries.json`) and
                       `link_citations`: `[@key]`/`[@a; @b]` in Markdown →
                       `kref:` links. **Never import `kherveref`** — it is
                       PySide6.
  - `refcell.py`     — `RefCell` ("ref"): the notebook's bibliography;
                       entries copied in (self-contained), from a DOI
                       (QThread in a module set), a KherveRef library
                       (`LibraryPicker`), or a dropped `.bib`/`.kref`.
                       Numbering is notebook-wide (`citation_index()`, first
                       ref cell's style wins); each entry shows how often
                       it is cited. "Open in KherveRef" launches the app on
                       the linked library (`siblings.find_app`). The
                       attribute is `cite_style`, never `style` — that
                       would shadow `QWidget.style()` and abort Qt.
                       Code: `kref()` (DataFrame) / `kref("key")`.
  - `siblings.py`    — finds sibling Kherve apps (`find_app` +
                       `launch_detached` for the separate-process ones): `import_package` puts an
                       embedded package's checkout on sys.path (env var,
                       e.g. `KHERVEMOL_PATH` → PyInstaller bundle →
                       `../<Repo>` → ~/Documents/PycharmProjects/<Repo>),
                       appended so it never shadows our own modules; plus
                       venv / PySide6-capable Python lookups. The spec
                       bundles `khervemol` from the same place.
  - `kfitio.py`      — reads `.kfit` (HDF5 + zlib-JSON project, with the
                       bulky arrays as HDF5 datasets) into `KFitProject` /
                       `KFitSheet`. Every technique uses the same three
                       keys (`B.E.`, `Raw Data`, `Background`), so the
                       technique — and hence the axis labels and whether x
                       runs high→low — is read from the *sheet name*, via
                       a table ported from KherveFitting's
                       `Plot_Operations`.
  - `instruments/`   — **every spectrum file KherveFittingPro imports**
                       (its `libraries/FileMenu/*_Import.py`, ported wx-free
                       and checked value-for-value against KherveFittingPro
                       on the same files). Each reader module declares
                       `FORMATS = [Format(technique, label, exts, read,
                       group, sniff, multi, needs)]` and returns
                       `{sheet: core level}` — KherveFitting's own dicts
                       (`kfitwrite.core_level` = its `build_core_level_Data`,
                       with the deliberate Raw/Corrected Data swap).
                       `kfitwrite.to_bytes` writes the `.kfit` exactly as
                       `write_kfitting` does; the result goes into a KFit
                       cell (`KFitCell.import_data`, Refresh re-reads the
                       instrument file, `imported` persisted). `detect()`
                       claims a dropped file by unique extension, or by
                       `sniff` for shared ones (.txt/.csv/.dat/.xlsx/.nxs)
                       — generic text formats are menu-only so a plain CSV
                       stays a sheet. File ▸ Import Instrument Data mirrors
                       KherveFitting's Import menu (technique ▸ vendor).
                       Register a new module in `_MODULES`. Modules: thermo
                       (+thermo_avantage), scienta, xps_text (MRS, VG, ASC,
                       CSV), igor, kratos, phi, diamond, vamas (own ISO
                       14976 parser), sdp, xrd, thermal (TGA, DSC .tri,
                       DIL), bet, eis, squid, optical (UV-Vis, PL, ellips.),
                       msgc, ftir (+JCAMP, Nicolet), raman; helpers
                       kfgeneric, xlsxflow (KherveFitting's xlsx round-trip
                       rounding). Maps / images / ARPES cubes / AFM / SEM /
                       TEM / EELS / EDX / PHI .sxi are not ported yet.
  - `kfitmodels.py`  — peak lineshapes (GL/SGL, Voigt, Pseudo-Voigt, LA,
                       LA*G, LF, DS, DS*G, ExpGauss, A*GL/A*SGL, SB),
                       ported from KherveFitting's `Peak_Functions` and
                       wired the way its `update_overall_fit_and_residuals`
                       does, since a `.kfit` stores peak *parameters*, never
                       the curves. `peak_curve()` returns None for a model
                       it cannot draw (DL, TLA) so the cell says so rather
                       than showing a wrong fit.
  - `hltheme.py`     — named highlight themes for Python cells (Monokai,
                       Dracula, Solarized, …) + the QSettings-persisted
                       choice; "Auto" follows the app light/dark theme.
  - `thesaurus.py`   — synonyms via the free Datamuse API (offline-safe).
  - `sheetcell.py`   — `SheetCell`: embedded workbook (many sheets +
                       plots, one view at a time via a left drop-down);
                       `=` formulas in Python with A1 refs/ranges over
                       the kernel namespace, recomputed live as you type.
                       Right-click → Create Plot charts the selected
                       range as a persisted static plot view.
  - `svgcell.py`     — `SvgCell`: renders and draws on an SVG via
                       QSvgRenderer (KhervePaint saves .svg). Shows a canvas
                       by default (a blank one for a new/empty cell); the
                       drawing tools (select/pen/line/rect/ellipse/text,
                       colour, width, undo, grid+snap+unit, canvas W/H,
                       shape, Library, edit source, render, Open in
                       KhervePaint) live in the CellToolBar and drive
                       `set_tool`/`pick_color`/… . `open_in_paint` hands the
                       drawing to the sibling `khervepaint` app and reloads
                       on save (polls the shared file so KhervePaint edits
                       reflect back). `insert_object` drops a KhervePaint
                       library object into the drawing.
  - `paintlibrary.py`— reads the sibling KhervePaint app's reusable-object
                       library (its per-user `objects` folder) live, so
                       objects saved in KhervePaint appear in KherveBook's
                       SVG "Library" menu. No cross-project import.
  - `appbridge.py`   — `AppBridge`: opens a cell's content in a sibling
                       Kherve app (KhervePaint/KhervePY/KherveSheet/
                       KherveFitting) on a temp file and reloads the cell
                       when that app saves, by polling the file's mtime.
                       Each cell supplies a writer + a reload callback
                       (SvgCell/CodeCell/SheetCell/KFitCell `open_in_*`).
                       `script=` launches an app that has no `-m` package
                       entry (KherveFitting is one wxPython script).
  - `ksheetio.py`    — minimal read/write of KherveSheet's `.ksheet` (HDF5)
                       core grid, for the sheet-cell round-trip through
                       KherveSheet (matches its `_save_to_ksheet` schema).
  - `jscell.py`      — `JsCell`: a JavaScript/HTML cell rendered in a
                       QtWebEngine view (D3/Plotly/canvas); falls back to
                       a hint if PyQtWebEngine is absent.
  - `plotcanvas.py`  — `PlotCanvas`: a live matplotlib figure embedded as
                       a Qt canvas + the zoom/pan/save navigation toolbar,
                       used when "Interactive Plots" is on.
  - `kernel.py`      — in-process Python kernel: shared namespace
                       (np/plt/pd/scipy/dask preloaded; da/dd aliases),
                       timeout guard, stdout/stderr capture,
                       trailing-expression echo, figure/image capture
                       (PNG, or live Figures when `interactive_figures`).
                       `ks("A1")` reads a sheet grid; `ks("A1", value)`
                       writes back into the live sheet. `kfit("C1s")`
                       returns a `KFitSheet` of a KFit cell's project
                       (`.x`/`.y`/`.peaks`/`.curves()`/`.frame()`); a 2nd
                       argument picks the cell by position, file name or
                       title. Resolved by `NotebookWidget._resolve_kfit`
                       through `kernel.kfit_lookup`, like `kf()`.
  - `welcome.py`     — pre-run example notebook shown on startup.
  - `undo_commands.py` — QUndoCommand classes for cell structure
                       (add/remove/move/convert); they keep the live
                       widget so an undone delete restores its output.
  - `git_backend.py` — per-notebook Git (pygit2): the .kbook's folder is
                       its own repo (fresh repos start on `dev`; a save
                       inside an existing repo commits there, never
                       nests). Auto-commit on save (`file_stem` stages
                       only that notebook's files), fast-forward-only
                       pull, and push (libgit2 SSH/HTTPS, falling back to
                       the system `git` CLI for Windows Credential
                       Manager). Also branch/history/diff/restore helpers.
                       No-ops gracefully when pygit2 is absent.
  - `remote_dialog.py` — Git → Connect to GitHub/GitLab: add/edit/remove
                       remotes in plain language.
  - `history_dialog.py` — Git → Version history: painted DAG commit
                       graph, per-commit diff, branch switch/create/delete,
                       and "restore this version".
  - `updater.py`     — self-update from GitHub Releases
                       (`gkerherve/KherveBook`, the same source the
                       khervetools.com site reads). Silent startup check
                       (3 s after launch, off the GUI thread) + Help >
                       Check for Updates; a What's New dialog renders the
                       release notes, then the NSIS installer is
                       downloaded and run with `/S` from a throwaway
                       PowerShell helper that waits for this process to
                       exit and reopens the app. Only an *installed* copy
                       self-updates (the running exe's folder must match
                       `HKCU\Software\KherveBook\InstallDir`); portable
                       and source copies get the download link instead.
                       Set `KHERVEBOOK_UPDATE_TEST_EXE` to an installed
                       KherveBook.exe to exercise the real update from a
                       source checkout.
  - `userguide.py`   — the Help > User Guide window (scrollable HTML).
- `tests/` — pytest suite (offscreen Qt; run `python -m pytest tests/`).
- `requirements.txt`, `LICENSE` (GPL-3.0).

## Document format

`.kbook` is JSON: `{"format": "kbook", "version": 6, "cells":
[{"type": "code"|"markdown"|"note"|"latex"|"sheet"|"svg"|"js"|"file"
|"kfit"|"ktex"|"mol"|"lab"|"ref"|"slide"|"cad"|"samples"|"calendar", "source": "...", optional "title", "collapsed", "column",
"width", "height"}]}`. A `kfit` cell's `source` is JSON
`{"kbook_kfit":1,"file":{name,size,embed|path},"sheet":…,"view":
"plot"|"data"}` — same storage as a file attachment. A `note`
cell's `source` is JSON
`{"kbook_note":1,"html":…,"ink":…}`; a `ref` cell's is `{"kbook_refs":1,"style":"numbered"|"author-year",
"library":<KherveRef folder or "">,"entries":[KherveRef entries]}`;
a `lab` cell's `source` is
`{"kbook_lab":1,"kind":"measurements"|"steps"|"run"|"reaction"|"safety",
"data":{…}}` (shapes in `labmath.default_data`); a `ktex` cell's is
`{"kbook_ktex":1,"file":{name,size,embed|path},"origin","page"}` (`slide` and
`cad` cells are the same with `"kbook_slide"` / `"kbook_cad"`); a
`mol` cell's is `{"kbook_mol":1,"kmol":<KherveMol .kmol JSON>,"view":
"3d"|"2d","query"}` (format version 7); a `file` cell's `source` is JSON
`{"kbook_files":1,"files":[{"name","size","embed"(base64)|"path"(sidecar
rel)},…]}` (the legacy single-file `{"kbook_file":1,…}` still loads) —
a saved notebook always writes `path`: attachments live in the
`<stem>_files/` folder, never in the JSON. `embed` is only the
never-saved fallback, and still reads for old documents. The
optional per-cell keys: `title` (heading shown at the top),
`collapsed` (minimised to its title/summary), `column` (sits beside
the previous cell in the same row), `width`/`height` (px, from the
drag-resize grips; a sheet's `height` sizes its grid). A sheet cell's `source` is itself JSON: `{"sheets":
[{"name", "rows", "cols", "data": {"A1": "raw text or =formula"}}],
"active": "<sheet name>"}` (the legacy single-grid `{"rows","cols",
"data"}` still loads). When a cell gains new persisted properties,
bump `FORMAT_VERSION` in `notebook.py` and keep `load_json` backward
compatible. A `calendar` cell's `source` is `{"kbook_calendar":1,"view":"month"|"week"|
"5day"|"3day","date","week_start":0..6,"entries":[{date, time ("HH:MM" or
""), title, notes, color}]}` (format version 9).
A `samples` cell's `source` is `{"kbook_samples":1,"prefix","digits",
"items":[{id, name, composition, batch, location, made, status,
parents[], notes}]}` (format version 8, with the `lab`, `ref`, `slide`
and `cad` cells; a legacy top-level `"samples"` object still loads, as
a Samples cell).
Jupyter/Colab `.ipynb` import/export is in `ipynb.py`
(File menu); latex/sheet cells carry their type+source in cell
metadata for a lossless round-trip.

## UI conventions

- **Cell-based document**: vertical column of cells, Shift+Enter runs the
  current cell and advances (creating a trailing code cell if needed).
- **Gutter labels**: `In [n]:` for code (Jupyter style), `md` / `tex` for text.
- Markdown/LaTeX cells render on run; double-click the rendered view to edit.
- Kernel menu: Restart clears the shared namespace and the `In [n]` counters.
- **Window style**: Fusion as default.

## Reuse from KherveSheet

KherveSheet (`../KherveSheet/khervesheet/`) already has a richer
Python execution engine (`python_engine.py`) and LaTeX equation
rendering (`equation.py`). Port from there rather than reinventing —
but copy and adapt, never import across project boundaries.

## Roadmap

- Make cell title/column/collapse/resize undoable too (extend the stack).
- Inline `$...$` math inside Markdown cells.
- AI tool-calling (let the assistant run/edit cells directly).

Done: timeout-guarded kernel, code syntax highlighting, `.ipynb`
import/export, full LaTeX via tectonic, themes, sheet cells, undo/redo
for cell structure, xlsx/image/PDF import, User Guide, per-notebook Git
history + push/pull to GitHub (`git_backend.py` + Git menu).

## Undo / redo policy

**Every user-visible change should become undoable** as the app
matures. Cell text edits get QPlainTextEdit's local undo; cell
add/remove/move/type-change/cut/paste are on the notebook's shared
`QUndoStack` via `undo_commands.py`. `Ctrl+Z`/`Ctrl+Shift+Z` undo text
in the focused editor first, then fall back to cell structure. The
commands keep the live widget (not a serialised copy), so an undone
delete or convert brings the cell back with its output. Internal
mutators `_attach_cell`/`_detach_cell`/`_swap_cell` do the mechanics;
`add_cell` stays the non-undoable primitive for load/examples. New
undoable actions should add a command, not mutate `self.cells`
directly.

## Persistence policy

**All cell properties must round-trip through `.kbook`.** When adding
a property, update `to_dict()` in `cells.py` and `load_json` in
`notebook.py` together.

## Commit / push policy

**Every change must land as a commit on the `dev` branch and be pushed
immediately.** No batching. No exceptions. No `Co-Authored-By:` trailer.

Commit subjects under 70 chars; body explains *why*, not what.

**Commit message prefix** — every subject line must start with one of:

- `fix:` — bug fix
- `feat:` — new feature or option
- `refactor:` — code restructuring, no behavior change
- `style:` — formatting, UI tweaks
- `docs:` — documentation only
- `perf:` — performance improvement

## Licensing

GPL-3.0. New source files must carry the short GPL notice at the top.
