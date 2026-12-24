#!/usr/bin/env python3
"""Runs every command of the CustomOS apps. Needs a display (xvfb-run python3 tests/test-apps.py)."""
import importlib.machinery, importlib.util, os, pathlib, shutil, sys, tempfile, traceback
src = sys.argv[1] if len(sys.argv) > 1 else str(pathlib.Path(__file__).parent.parent / 'desktop/apps/customos-app')
loader = importlib.machinery.SourceFileLoader('app', src)
app = importlib.util.module_from_spec(importlib.util.spec_from_loader('app', loader))
loader.exec_module(app)
from gi.repository import GdkPixbuf, GLib, Gtk

failed, passed = [], 0
sys.excepthook = lambda *e: failed.append('callback: ' + ''.join(traceback.format_exception(*e))[-300:])

def pump(seconds=0.2):
    end = GLib.get_monotonic_time() + seconds * 1e6
    while GLib.get_monotonic_time() < end:
        Gtk.main_iteration_do(False)

def check(name, ok):
    global passed
    if ok:
        passed += 1
    else:
        failed.append(name)

def run(window, label):
    try:
        window.actions[label]()
        pump(0.05)
        check(label, True)
    except Exception:
        failed.append(f'{label}: {traceback.format_exc()[-300:]}')

def select(files, name):
    files.select(False)
    for i, row in enumerate(files.store):
        if row[1] == name:
            path = Gtk.TreePath(i)
            (files.view.get_selection() if files.list_mode else files.view).select_path(path)

tmp = tempfile.mkdtemp()
os.chdir(tmp)
p = lambda *a: os.path.join(tmp, *a)
open(p('a.txt'), 'w').write('one two one\n')
open(p('.secret'), 'w').close()
os.mkdir(p('dir'))
Gtk.Window.destroy_orig = Gtk.Window.destroy

# ---- Files
f = app.Files(tmp); f.show_all(); pump()
answers = []
f.ask = lambda *a: answers.pop(0)
f.inform = lambda *a: None
names = lambda: [r[1] for r in f.store]
check('hidden off', '.secret' not in names())
check('files have keyboard focus', f.get_focus() is f.view)
run(f, 'Show hidden files'); check('hidden on', '.secret' in names()); run(f, 'Show hidden files')
answers[:] = ['made']; run(f, 'New folder'); check('mkdir', os.path.isdir(p('made')))
answers[:] = ['new.txt']; run(f, 'New file'); check('touch', os.path.isfile(p('new.txt')))
answers[:] = ['a.txt']; run(f, 'New file'); check('no overwrite', open(p('a.txt')).read().startswith('one'))
answers[:] = ['../evil']; run(f, 'New file'); check('bad name', not os.path.exists(p('..', 'evil')))
select(f, 'a.txt'); run(f, 'Copy'); f.go(p('made')); run(f, 'Paste'); check('copy', os.path.isfile(p('made', 'a.txt')))
run(f, 'Paste'); check('copy twice', os.path.isfile(p('made', 'a (2).txt')))
run(f, 'Back'); check('back', f.path == tmp); run(f, 'Forward'); check('forward', f.path == p('made')); run(f, 'Up'); check('up', f.path == tmp)
select(f, 'new.txt'); run(f, 'Cut'); f.go(p('made')); run(f, 'Paste'); check('move', os.path.isfile(p('made', 'new.txt')) and not os.path.exists(p('new.txt')))
f.go(tmp); select(f, 'dir'); run(f, 'Copy'); f.go(p('dir')); run(f, 'Paste'); check('no self-nesting', not os.listdir(p('dir')))
check('error stays visible', f.status.get_text().startswith('Failed'))
f.go(tmp); select(f, 'a.txt'); run(f, 'Duplicate'); check('duplicate', os.path.isfile(p('a (2).txt')))
select(f, 'a (2).txt'); answers[:] = ['b.txt']; run(f, 'Rename'); check('rename', os.path.isfile(p('b.txt')))
select(f, 'b.txt'); answers[:] = ['a.txt']; run(f, 'Rename'); check('rename no clobber', os.path.isfile(p('b.txt')))
select(f, 'b.txt'); run(f, 'Copy path'); check('copy path', f.clipboard().wait_for_text() == p('b.txt'))
run(f, 'Properties')
select(f, 'b.txt'); answers[:] = [True]; run(f, 'Delete permanently'); check('delete', not os.path.exists(p('b.txt')))
select(f, 'made'); answers[:] = [None]; run(f, 'Move to trash'); check('trash cancel', os.path.exists(p('made')))
run(f, 'Grid or list'); check('list view', isinstance(f.view, Gtk.TreeView))
select(f, 'a.txt'); check('list selection', f.selected() == [p('a.txt')])
for label in ('Select all', 'Select none', 'Sort by name', 'Sort by size', 'Sort by date', 'Sort by type', 'Refresh', 'Home'):
    run(f, label)
run(f, 'Grid or list'); run(f, 'Bigger icons'); run(f, 'Smaller icons')
f.go(tmp); f.search.set_text('a.t'); pump(0.5); check('search', names() == ['a.txt'])

# ---- toolbar show/hide
for win in (f,):
    win.toolbar_item.set_active(False); check('toolbar hides', not win.bar.get_visible())
    win.toolbar_item.set_active(True); check('toolbar returns', win.bar.get_visible())
    win.group_items['Select'].set_active(False); check('group hides', not win.cards['Select'].get_visible())
    again = app.Files(tmp); check('choice remembered', not again.group_items['Select'].get_active())
    again.disconnect_by_func(Gtk.main_quit); again.destroy()
    win.group_items['Select'].set_active(True)

# ---- Editor
e = app.Editor(p('a.txt')); e.show_all(); pump()
e.ask = lambda *a: True
check('editor load', e.text() == 'one two one\n' and not e.buf.get_modified())
run(e, 'Undo'); check('undo keeps loaded file', e.text() == 'one two one\n')
e.show_find(); e.needle.set_text('one'); e.replacement.set_text('oneone'); e.replace_all(); check('replace', e.text() == 'oneone two oneone\n')
run(e, 'Undo'); check('undo replace', e.text() == 'one two one\n'); run(e, 'Redo')
run(e, 'Save'); check('save', open(p('a.txt')).read() == 'oneone two oneone\n')
e.find_next()
for label in ('Select all', 'Copy', 'Cut', 'Paste', 'Wrap lines', 'Line numbers', 'Line numbers', 'Zoom in', 'Zoom out', 'Full screen', 'Full screen'):
    run(e, label)
e.ask = lambda *a: '1'; run(e, 'Go to line')
e.ask = lambda *a: True; run(e, 'New'); check('new', e.text() == '' and e.path is None)
e.dialog = lambda *a: p('c.txt'); e.buf.set_text('hi'); run(e, 'Save as'); check('save as', open(p('c.txt')).read() == 'hi')
e.dialog = lambda *a: None; run(e, 'Open')
open(p('bin'), 'wb').write(b'\0\1\2'); e.load(p('bin')); check('binary refused', e.path == p('c.txt'))

# ---- Photos
for name, w in (('1.png', 40), ('2.png', 60)):
    pix = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, w, 20); pix.fill(0x8b7cffff); pix.savev(p(name), 'png', [], [])
v = app.Photos(p('1.png')); v.show_all(); pump()
v.ask = lambda *a: True
check('photo load', v.original and v.original.get_width() == 40)
run(v, 'Next'); check('next', v.original.get_width() == 60); run(v, 'Previous')
run(v, 'Rotate left'); check('rotate', v.original.get_height() == 40); run(v, 'Rotate right')
for label in ('Flip', 'Zoom in', 'Zoom out', 'Fit', 'Actual size', 'Copy image', 'Slideshow', 'Slideshow', 'Full screen', 'Full screen'):
    run(v, label)
v.dialog = lambda *a: p('copy.jpg'); run(v, 'Save a copy'); check('save copy', os.path.getsize(p('copy.jpg')) > 0)
v.dialog = lambda *a: None; run(v, 'Open')
if shutil.which('customos-wallpaper'):
    run(v, 'Set as wallpaper'); check('wallpaper', not v.status.get_text().startswith('Failed'))
open(p('3.png'), 'w').write('broken'); v.load_folder(p('3.png')); v.step(0); check('broken image', v.original is None)

for w in (f, e, v):
    check(w.app_name + ' toolbar fits', w.bar.get_preferred_width()[0] <= 960)

# ---- Terminal
t = app.Terminal(tmp); t.show_all(); pump(1)
check('terminal has no toolbar', not t.bar.get_children())
run(t, 'New tab'); check('two tabs', t.tabs.get_n_pages() == 2)
for label in ('Copy', 'Paste', 'Select all', 'Clear', 'Zoom in', 'Zoom out', 'Normal size', 'Full screen', 'Full screen', 'Close tab'):
    run(t, label)
check('one tab', t.tabs.get_n_pages() == 1)
t.current().feed_child(b'echo ok > typed.txt\n'); pump(1.5); check('shell runs commands', os.path.exists(p('typed.txt')))

# ---- Browser (local files only, no network)
app.Browser.SANDBOX = os.environ.get('NO_SANDBOX') != '1'
app.Browser.DATA = p('browser.json')
open(p('one.html'), 'w').write('<title>One</title>hello hello <a href="two.html">two</a>')
open(p('two.html'), 'w').write('<title>Two</title>second')
b = app.Browser('file://' + p('one.html')); b.show_all(); pump(4)
b.ask = lambda *a: True
check('page loads', b.view().get_title() == 'One')
check('address shows url', b.address.get_text().endswith('one.html'))
for text, start in (('example.com', 'https://example.com'), ('localhost:8000', 'https://localhost'), ('two words', 'https://duckduckgo.com/?q=two%20words'), ('javascript:alert(1)', 'https://duckduckgo.com')):
    check('address ' + text, b.target(text).startswith(start))
b.navigate('file://' + p('two.html')); pump(2); check('navigate', b.view().get_title() == 'Two')
run(b, 'Back'); pump(2); check('web back', b.view().get_title() == 'One')
run(b, 'Forward'); pump(2); check('web forward', b.view().get_title() == 'Two')
check('history saved', len(b.data['history']) == 2)
run(b, 'Bookmark this page'); run(b, 'Bookmark this page'); check('bookmark once', len(b.data['bookmarks']) == 1)
run(b, 'New tab'); pump(1); check('new tab', b.tabs.get_n_pages() == 2)
run(b, 'Next tab'); run(b, 'Previous tab'); run(b, 'Close tab'); check('close tab', b.tabs.get_n_pages() == 1)
for label in ('Reload', 'Stop', 'Zoom in', 'Zoom out', 'Normal size', 'Full screen', 'Full screen', 'Find in page', 'Copy link',
              'Bookmarks', 'History', 'Address bar', 'Search with Google', 'Home'):
    run(b, label)
check('engine', b.target('x y').startswith('https://www.google.com'))
run(b, 'JavaScript on or off'); check('js off', not b.settings.get_enable_javascript()); run(b, 'JavaScript on or off')
b.view().load_uri('file://' + p('one.html')); pump(2); run(b, 'Page source'); pump(2); check('source tab', b.tabs.get_n_pages() == 2)
run(b, 'Close tab'); run(b, 'Reopen closed tab'); pump(1)
run(b, 'Clear browsing data'); check('cleared', b.data['history'] == [] and b.data['bookmarks'])
q = app.Browser('file://' + p('one.html'), private=True); q.show_all(); pump(3)
check('private keeps no history', q.data['history'] == [] and q.view().get_title() == 'One')
q.disconnect_by_func(Gtk.main_quit); q.destroy()
check('Web toolbar fits', b.bar.get_preferred_width()[0] <= 1100)

shutil.rmtree(tmp)
print(f'passed={passed} failed={len(failed)}')
print('\n'.join(failed))
os._exit(bool(failed))
