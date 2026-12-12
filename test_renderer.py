import sys
import time
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from renderer import STYLE, Window

app = QApplication([])
app.setStyleSheet(STYLE)

def wait(pred, timeout=5000):
    end = time.monotonic() + timeout / 1000
    while time.monotonic() < end:
        app.processEvents()
        if pred():
            return
        QTest.qWait(15)
    raise AssertionError("Timed out waiting for native widget")

def close(w):
    w.close()
    if w.parser.state() != w.parser.ProcessState.NotRunning:
        w.parser.kill()
        w.parser.waitForFinished(1000)

w = Window()
w.show()
lines = Path(sys.argv[1] if len(sys.argv)>1 else "example.openui").read_text().splitlines()
remaining = iter(lines)
for line in remaining:
    before = w.frames
    w.feed(line+"\n")
    wait(lambda: w.frames > before)
    if w.title.text():
        break
assert w.title.text() and not w.completed and not w.cards
for line in remaining:
    before = w.frames
    w.feed(line+"\n")
    wait(lambda: w.frames > before)
    if w.cards:
        break
assert w.cards and not w.completed
for line in remaining:
    w.feed(line+"\n")
w.feed("", True)
wait(lambda: w.completed)
assert not w.failed
sources = [x for x in w.cards.values() if x.kind=="SourceExcerpt"]
assert sources
for source in sources:
    assert not source.detail.isVisible()
    QTest.mouseClick(source.title, Qt.MouseButton.LeftButton)
    assert source.detail.isVisible()
assert any("Only the selected ZIP entries are shared." in x.detail.text() for x in sources)
if len(sys.argv)>2:
    w.grab().save(sys.argv[2])
close(w)

invalid = Window()
invalid.show()
invalid.feed('root = Brief("head", "summary", [notDefined], [])', True)
wait(lambda: invalid.failed)
assert not invalid.completed
close(invalid)
print("PASS: native root and child before EOF, verified source, clickable cards, incomplete stream rejected")
